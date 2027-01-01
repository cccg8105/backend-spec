import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from backend_spec import __version__
from backend_spec.commands.sync_index_cmd import (
    collect_active_requirements,
    render_pending_items_block,
)
from backend_spec.validator.schema_validator import (
    count_rolling_history_rows,
    extract_requirement_data,
    extract_use_case_data,
    load_json_schema,
    parse_yaml_frontmatter,
    validate_against_schema,
)

SOURCE_EXTENSIONS = {
    ".py", ".ts", ".tsx", ".js", ".jsx", ".go", ".rs", ".java", ".kt", ".cs", ".rb", ".php"
}
NON_SOURCE_PREFIXES = (
    "docs/",
    ".spec/",
    "tests/",
    "test/",
    ".agents/",
    ".gemini/",
    ".cursor/",
    ".claude/",
    ".windsurf/",
    ".grok/",
    ".github/",
    "migrations/",
)
EXPECTED_TECHNICAL_DOCS = (
    "database-model.md",
    "component-design.md",
    "api-contracts.md",
    "tech-stack.md",
    "deployment-strategy.md",
)
SEMVER_TARGET_RE = re.compile(r"^v?\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?$")
VALID_HOOK_MODES = ("deny", "ask", "off")


def _check_markdown_links(md_file: Path, errors: List[str]):
    content = md_file.read_text(encoding="utf-8")
    # Ignorar bloques de código cercados para no evaluar ejemplos
    stripped = re.sub(r"```.*?```", "", content, flags=re.DOTALL)
    for label, raw_target in re.findall(r"\[([^\]]+)\]\(([^)]+)\)", stripped):
        target = raw_target.strip().split()[0]
        if (
            not target
            or target.startswith(("http://", "https://", "mailto:", "#", "file:", "conversation:", "sidecar:"))
        ):
            continue
        clean_rel = target.split("#")[0]
        if not clean_rel:
            continue
        resolved = (md_file.parent / clean_rel).resolve()
        if not resolved.exists():
            errors.append(
                f"Enlace roto en '{md_file.name}': [{label}]({raw_target}) -> no existe '{clean_rel}'"
            )


def _is_source_code_path(rel_posix: str) -> bool:
    if rel_posix.startswith(NON_SOURCE_PREFIXES):
        return False
    p = Path(rel_posix)
    if len(p.parts) == 1:
        # Archivos sueltos de configuración en la raíz (ej. setup.py, vite.config.ts)
        return False
    return p.suffix.lower() in SOURCE_EXTENSIONS


def _read_pre_tool_use_mode(project_root: Path) -> str:
    cfg_file = project_root / ".spec" / "config.yaml"
    if not cfg_file.is_file():
        return "deny"
    try:
        raw = cfg_file.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return "deny"

    block_match = re.search(
        r"^hooks:\s*(?:#[^\r\n]*)?\r?\n((?:[ \t]+[^\r\n]*\r?\n?)*)",
        raw,
        re.MULTILINE,
    )
    if not block_match:
        return "deny"

    mode_match = re.search(
        r"^[ \t]+pre_tool_use_mode:\s*([^\r\n#]+)",
        block_match.group(1),
        re.MULTILINE,
    )
    if not mode_match:
        return "deny"

    mode = mode_match.group(1).strip().strip("\"'").lower()
    return mode if mode in VALID_HOOK_MODES else "deny"


def _normalize_guard_path(project_root: Path, raw_path: str) -> Optional[str]:
    cleaned = (raw_path or "").strip()
    if not cleaned:
        return None
    root_resolved = project_root.resolve()
    candidate = Path(cleaned)
    try:
        if candidate.is_absolute():
            rel = candidate.resolve().relative_to(root_resolved)
        else:
            rel_str = cleaned.replace("\\", "/")
            rel = (root_resolved / rel_str).resolve().relative_to(root_resolved)
    except ValueError:
        return None
    rel_posix = rel.as_posix()
    while rel_posix.startswith("./"):
        rel_posix = rel_posix[2:]
    if not rel_posix or rel_posix == ".":
        return None
    return rel_posix


def _is_valid_semver_target(value: str) -> bool:
    cleaned = (value or "").strip().strip("` ").strip()
    if not cleaned:
        return False
    return bool(SEMVER_TARGET_RE.match(cleaned))


def _parse_active_requirements(pending_file: Path) -> List[Dict[str, Any]]:
    return collect_active_requirements(pending_file.parent)


def evaluate_guard_path(
    project_root: Path,
    raw_path: str,
    hook_mode: Optional[str] = None,
) -> Dict[str, str]:
    """Evalua si un archivo puede editarse segun backlog activo y devuelve JSON camelCase."""
    project_root = Path(project_root).resolve()

    if hook_mode is not None:
        mode = hook_mode.strip().lower()
        if mode not in VALID_HOOK_MODES:
            mode = "deny"
    else:
        mode = _read_pre_tool_use_mode(project_root)

    if mode == "off":
        return {"decision": "allow"}

    rel_posix = _normalize_guard_path(project_root, raw_path)
    if not rel_posix:
        return {"decision": "allow"}

    if not _is_source_code_path(rel_posix):
        return {"decision": "allow"}

    backlog_dir = project_root / "docs" / "backlog"
    active_reqs: List[Dict[str, Any]] = []
    if backlog_dir.is_dir():
        active_reqs = collect_active_requirements(backlog_dir)

    if not active_reqs:
        return {
            "decision": mode,
            "reason": (
                f"Bloqueado por backend-spec: intentas editar '{rel_posix}' sin ningun "
                "requerimiento activo (REQ-*) en docs/backlog/pending.md. "
                "Registra primero un requerimiento Fast-Track con: "
                "backend-spec req:new \"<descripcion>\" --domain <DOM> --impact PATCH --version vX.Y.Z "
                "(o usa el flujo completo MAJOR/MINOR con caso de uso y --with-change-spec)."
            ),
        }

    matching_reqs: List[Dict[str, Any]] = []
    for req in active_reqs:
        artifacts = {
            re.sub(r"^(?:\./)+", "", art["path"].replace("\\", "/"))
            for art in req.get("boundaries", {}).get("artifacts", [])
        }
        if rel_posix in artifacts:
            matching_reqs.append(req)

    if not matching_reqs:
        active_ids = ", ".join(r.get("id") or "REQ-UNKNOWN" for r in active_reqs)
        return {
            "decision": mode,
            "reason": (
                f"Bloqueado por backend-spec: '{rel_posix}' no figura en 'Fronteras y Artefactos' "
                f"de ningun REQ-* activo ({active_ids}). "
                f"Agrega '{rel_posix}' a las fronteras de un REQ-* activo o crea uno nuevo con: "
                "backend-spec req:new \"<descripcion>\" --domain <DOM> --impact PATCH --version vX.Y.Z."
            ),
        }

    valid_version_reqs = [
        r for r in matching_reqs if _is_valid_semver_target(str(r.get("target_version") or ""))
    ]
    if not valid_version_reqs:
        details = ", ".join(
            f"{r.get('id') or 'REQ-UNKNOWN'} ('{str(r.get('target_version') or '').strip() or 'vacio'}')"
            for r in matching_reqs
        )
        return {
            "decision": mode,
            "reason": (
                f"Bloqueado por backend-spec: el requerimiento que cubre '{rel_posix}' no tiene "
                f"una 'Versión Objetivo' SemVer valida ({details}). "
                "Asigna una version SemVer valida (ej. v0.2.0) en docs/backlog/pending.md antes de editar codigo fuente."
            ),
        }

    return {"decision": "allow"}


def _verify_staged_commits(
    project_root: Path, declared_artifacts: Set[str], has_active_reqs: bool, errors: List[str]
):
    try:
        res = subprocess.run(
            ["git", "diff", "--cached", "--name-only"],
            cwd=str(project_root),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=10,
        )
    except Exception:
        return

    if res.returncode != 0:
        return

    staged_files = [
        line.strip().replace("\\", "/")
        for line in res.stdout.splitlines()
        if line.strip()
    ]
    if not staged_files:
        return

    staged_source = [f for f in staged_files if _is_source_code_path(f)]
    if not staged_source:
        return

    changelog_staged = "docs/backlog/changelog.md" in staged_files
    docs_staged = any(f.startswith("docs/") for f in staged_files)

    # Si se está cerrando un requerimiento en este mismo commit (changelog.md en stage), es válido
    if changelog_staged:
        return

    if not has_active_reqs:
        errors.append(
            "Commit fantasma bloqueado: se intentan confirmar cambios en código fuente "
            f"({', '.join(staged_source[:5])}) sin ningún requerimiento activo en "
            "docs/backlog/pending.md ni cierre en changelog.md."
        )
        return

    # Verificar que los archivos de código modificados estén declarados dentro de las fronteras activas
    undeclared = [f for f in staged_source if f not in declared_artifacts]
    if undeclared and not docs_staged:
        errors.append(
            "Violación de fronteras (Commit fantasma parcial): los archivos en stage "
            f"({', '.join(undeclared[:5])}) no figuran en las 'Fronteras y Artefactos' de ningún "
            "REQ-* activo en docs/backlog/pending.md."
        )


def audit_github_dependabot_alerts(
    project_root: Path,
) -> Tuple[List[str], List[str], List[str]]:
    """Consulta alertas abiertas de Dependabot usando GitHub CLI (gh)."""
    sec_errors: List[str] = []
    sec_warnings: List[str] = []
    sec_infos: List[str] = []

    gh_bin = shutil.which("gh")
    if not gh_bin:
        sec_warnings.append(
            "GitHub CLI (gh) no detectado en PATH. Instala el prerrequisito 'gh' "
            "(ej. 'winget install --id GitHub.cli' o https://cli.github.com/) y ejecuta "
            "'gh auth login' para consultar alertas de Dependabot."
        )
        return sec_errors, sec_warnings, sec_infos

    try:
        proc = subprocess.run(
            [
                gh_bin,
                "api",
                "repos/{owner}/{repo}/dependabot/alerts?state=open&per_page=100",
            ],
            cwd=str(project_root),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
    except OSError as exc:
        sec_warnings.append(
            f"No se pudo ejecutar GitHub CLI (gh) para consultar Dependabot: {exc}."
        )
        return sec_errors, sec_warnings, sec_infos

    if proc.returncode != 0:
        raw_err = (proc.stderr or proc.stdout or "").strip()
        detail = raw_err.splitlines()[0] if raw_err else f"exit code {proc.returncode}"
        sec_warnings.append(
            f"No se pudo consultar Dependabot via GitHub CLI (gh): {detail}. "
            "Verifica 'gh auth status' (scope 'security_events') y que el repositorio "
            "tenga un remoto en GitHub."
        )
        return sec_errors, sec_warnings, sec_infos

    try:
        alerts = json.loads(proc.stdout or "[]")
    except json.JSONDecodeError as exc:
        sec_warnings.append(
            f"Respuesta JSON invalida al consultar Dependabot via gh: {exc}."
        )
        return sec_errors, sec_warnings, sec_infos

    if not isinstance(alerts, list):
        sec_warnings.append(
            "Formato inesperado en respuesta de alertas de Dependabot via gh."
        )
        return sec_errors, sec_warnings, sec_infos

    if len(alerts) == 0:
        sec_infos.append("[OK] Dependabot (gh): 0 alertas de seguridad abiertas en GitHub.")
        return sec_errors, sec_warnings, sec_infos

    for alert in alerts:
        if not isinstance(alert, dict):
            continue
        num = alert.get("number", "?")
        advisory = alert.get("security_advisory") or {}
        vuln = alert.get("security_vulnerability") or {}
        dep = alert.get("dependency") or {}
        pkg = ((dep.get("package") or {}).get("name")) or "paquete-desconocido"
        sev = str(advisory.get("severity") or vuln.get("severity") or "unknown").lower()
        ghsa = advisory.get("ghsa_id") or advisory.get("cve_id") or "GHSA-N/A"
        patched = ((vuln.get("first_patched_version") or {}).get("identifier")) or "sin parche directo"
        msg = (
            f"Dependabot #{num} [{sev.upper()}] paquete '{pkg}' ({ghsa}) -> "
            f"actualizar a: {patched} (registra REQ-SEC-*)"
        )
        if sev in ("critical", "high"):
            sec_errors.append(msg)
        else:
            sec_warnings.append(msg)

    return sec_errors, sec_warnings, sec_infos


def _collect_backlog_uc_references(docs_dir: Path) -> Tuple[Set[str], Set[str]]:
    """Recolecta rutas posix e IDs UC-* declarados en pending.md, items/*.md y changelog.md."""
    covered_paths: Set[str] = set()
    covered_ids: Set[str] = set()
    backlog_files = [
        docs_dir / "backlog" / "pending.md",
        docs_dir / "backlog" / "changelog.md",
    ]
    items_dir = docs_dir / "backlog" / "items"
    if items_dir.is_dir():
        for item_file in sorted(items_dir.glob("*.md")):
            if not item_file.name.startswith("_") and item_file.name != "index.md":
                backlog_files.append(item_file)
    for bf in backlog_files:
        if not bf.exists():
            continue
        raw = bf.read_text(encoding="utf-8")
        stripped = re.sub(r"```.*?```", "", raw, flags=re.DOTALL)
        for match in re.finditer(r"-\s*\*\*Referencia Funcional:\*\*\s*(.+)", stripped):
            raw_ref = match.group(1).strip()
            clean_ref = raw_ref.strip("` ").replace("\\", "/").lstrip("./")
            if not clean_ref or clean_ref.upper().startswith("N/A"):
                continue
            covered_paths.add(clean_ref)
            for uc_id in re.findall(r"\b(UC-[A-Z0-9]+-[0-9]+)\b", clean_ref):
                covered_ids.add(uc_id)
    return covered_paths, covered_ids


def run_check(
    project_root: Path,
    check_staged: bool = False,
    check_security: bool = False,
    strict_backlog: bool = False,
) -> bool:
    project_root = Path(project_root).resolve()
    docs_dir = project_root / "docs"

    print(f"\n[INFO] Ejecutando verificación de integridad backend-spec v{__version__} en: {docs_dir}")
    errors: List[str] = []
    warnings: List[str] = []

    if not docs_dir.exists():
        print("[ERROR] Directorio docs/ no encontrado. Ejecuta 'backend-spec init'.")
        return False

    uc_schema = load_json_schema("use-case.schema.json")
    req_schema = load_json_schema("requirement.schema.json")

    # 1. Verificar índices funcionales y casos de uso contra JSON Schema
    func_dir = docs_dir / "functional"
    func_index = func_dir / "index.md"
    use_cases_dir = func_dir / "use-cases"

    if not func_index.exists():
        errors.append("Falta el archivo obligatorio docs/functional/index.md")
    else:
        _check_markdown_links(func_index, errors)
        index_content = func_index.read_text(encoding="utf-8")

        uc_candidates: List[Path] = []
        if use_cases_dir.exists():
            for uc_file in sorted(use_cases_dir.glob("*.md")):
                if not uc_file.name.startswith("_"):
                    uc_candidates.append(uc_file)
                    if uc_file.name not in index_content:
                        warnings.append(
                            f"El caso de uso '{uc_file.name}' no está catalogado en docs/functional/index.md (ejecuta 'spec sync')"
                        )

        for domain_dir in sorted(func_dir.iterdir()):
            if domain_dir.is_dir() and domain_dir.name != "use-cases":
                domain_index = domain_dir / "index.md"
                if not domain_index.exists():
                    warnings.append(
                        f"Sub-dominio '{domain_dir.name}' no tiene sub-índice docs/functional/{domain_dir.name}/index.md"
                    )
                else:
                    _check_markdown_links(domain_index, errors)
                    dom_content = domain_index.read_text(encoding="utf-8")
                    for uc in sorted(domain_dir.rglob("*.md")):
                        if uc.name != "index.md" and not uc.name.startswith("_"):
                            uc_candidates.append(uc)
                            if uc.name not in dom_content:
                                warnings.append(
                                    f"El caso de uso '{uc.name}' no está catalogado en el sub-índice de {domain_dir.name}"
                                )

        covered_uc_paths, covered_uc_ids = _collect_backlog_uc_references(docs_dir)
        for uc_path in uc_candidates:
            _check_markdown_links(uc_path, errors)
            uc_text = uc_path.read_text(encoding="utf-8")
            uc_data, has_fm = extract_use_case_data(uc_text)
            if not has_fm:
                warnings.append(
                    f"Caso de uso '{uc_path.name}': se recomienda añadir cabecera YAML Frontmatter"
                )
            if uc_schema:
                schema_errs = validate_against_schema(uc_data, uc_schema, path=uc_path.name)
                errors.extend(schema_errs)

            uc_status = str(uc_data.get("status") or "").strip()
            if uc_status != "As-Is (Brownfield)":
                rel_uc_posix = uc_path.relative_to(project_root).as_posix()
                uc_id = str(uc_data.get("id") or "").strip()
                is_covered = (rel_uc_posix in covered_uc_paths) or (
                    bool(uc_id) and uc_id in covered_uc_ids
                )
                if not is_covered:
                    msg = (
                        f"Caso de uso '{rel_uc_posix}' ({uc_id or uc_path.stem}) no está "
                        "vinculado a ningún REQ-* en docs/backlog/pending.md ni changelog.md"
                    )
                    if strict_backlog:
                        errors.append(msg)
                    else:
                        warnings.append(msg)

    # 2. Verificar índices y existencia física de los 5 documentos técnicos
    tech_dir = docs_dir / "technical"
    tech_index = tech_dir / "index.md"
    if not tech_index.exists():
        errors.append("Falta el archivo obligatorio docs/technical/index.md")
    else:
        _check_markdown_links(tech_index, errors)
        tech_index_content = tech_index.read_text(encoding="utf-8")
        for tf in EXPECTED_TECHNICAL_DOCS:
            tf_path = tech_dir / tf
            if not tf_path.exists():
                errors.append(f"Falta el documento técnico obligatorio en disco: docs/technical/{tf}")
            else:
                _check_markdown_links(tf_path, errors)
                fm, _, has_fm = parse_yaml_frontmatter(tf_path.read_text(encoding="utf-8"))
                if not has_fm or not fm.get("artifact_type"):
                    warnings.append(
                        f"Documento técnico '{tf}' no incluye 'artifact_type' en su YAML Frontmatter"
                    )
            if tf not in tech_index_content:
                warnings.append(
                    f"El documento técnico '{tf}' no está referenciado en docs/technical/index.md"
                )

    # 3. Verificar backlog, pending.md, referencias físicas y fronteras
    backlog_index = docs_dir / "backlog" / "index.md"
    if backlog_index.exists():
        _check_markdown_links(backlog_index, errors)

    pending_file = docs_dir / "backlog" / "pending.md"
    declared_artifacts: Set[str] = set()
    has_active_reqs = False

    if not pending_file.exists():
        errors.append("Falta el archivo obligatorio docs/backlog/pending.md")
    else:
        _check_markdown_links(pending_file, errors)
        backlog_dir = pending_file.parent
        items_dir = backlog_dir / "items"
        if items_dir.is_dir():
            for item_file in sorted(items_dir.glob("*.md")):
                if not item_file.name.startswith("_") and item_file.name != "index.md":
                    _check_markdown_links(item_file, errors)

        pending_raw = pending_file.read_text(encoding="utf-8")
        sync_match = re.search(
            r"<!--\s*SYNC:ITEMS:START\s*-->(.*?)<!--\s*SYNC:ITEMS:END\s*-->",
            pending_raw,
            re.DOTALL,
        )
        if sync_match:
            expected_items_block = render_pending_items_block(backlog_dir).strip()
            actual_items_block = sync_match.group(1).strip()
            if actual_items_block != expected_items_block:
                drift_msg = (
                    "El bloque <!-- SYNC:ITEMS:START/END --> en docs/backlog/pending.md "
                    "esta desincronizado (ejecuta 'backend-spec sync')."
                )
                if strict_backlog:
                    errors.append(drift_msg)
                else:
                    warnings.append(drift_msg)
        elif items_dir.is_dir() and any(
            not p.name.startswith("_") and p.name != "index.md"
            for p in items_dir.glob("*.md")
        ):
            drift_msg = (
                "Existen requerimientos en docs/backlog/items/*.md pero docs/backlog/pending.md "
                "no contiene marcadores <!-- SYNC:ITEMS:START/END --> (ejecuta 'backend-spec sync')."
            )
            if strict_backlog:
                errors.append(drift_msg)
            else:
                warnings.append(drift_msg)

        parsed_reqs = _parse_active_requirements(pending_file)
        print(f"[OK] Requerimientos activos analizados en backlog: {len(parsed_reqs)}")
        has_active_reqs = len(parsed_reqs) > 0

        for req_data in parsed_reqs:
            req_id = req_data["id"] or "REQ-UNKNOWN"

            if req_schema:
                req_errs = validate_against_schema(req_data, req_schema, path=req_id)
                errors.extend(req_errs)

            if not req_data["boundaries"]["artifacts"]:
                errors.append(
                    f"{req_id}: Debe declarar al menos un archivo en 'Artefactos a Modificar / Crear'"
                )
            if not req_data["acceptance_criteria"]:
                errors.append(
                    f"{req_id}: Debe incluir al menos una casilla '- [ ]' en 'Criterios de Aceptación'"
                )

            # Validar existencia física de Referencia Funcional (salvo PATCH Fast-Track con N/A)
            func_ref = req_data["references"]["functional"]
            is_patch = req_data["impact_type"] == "PATCH"
            if func_ref:
                if func_ref.upper().startswith("N/A"):
                    if not is_patch:
                        errors.append(
                            f"{req_id}: Solo los requerimientos de impacto PATCH (Fast-Track) pueden omitir Referencia Funcional ('N/A')"
                        )
                else:
                    if not (project_root / func_ref).exists():
                        errors.append(
                            f"{req_id}: La Referencia Funcional '{func_ref}' no existe en el repositorio"
                        )

            # Validar existencia física de Referencias Técnicas
            for t_ref in req_data["references"]["technical"]:
                if not t_ref.upper().startswith("N/A") and not (project_root / t_ref).exists():
                    errors.append(
                        f"{req_id}: La Referencia Técnica '{t_ref}' no existe en el repositorio"
                    )

            # Validar Detalle de Cambio (Decision 3 - Opcion B Estricta)
            change_spec_ref = req_data["references"].get("change_spec", "")
            if not is_patch and req_data["impact_type"] in ("MAJOR", "MINOR") and not change_spec_ref:
                errors.append(
                    f"{req_id}: Los requerimientos {req_data['impact_type']} requieren '- **Detalle de Cambio:**' "
                    "(crealo con '--with-change-spec')"
                )
            if change_spec_ref:
                norm_cs = change_spec_ref.replace("\\", "/").lstrip("./")
                cs_path = project_root / norm_cs
                if not cs_path.is_file():
                    errors.append(
                        f"{req_id}: El Detalle de Cambio '{norm_cs}' no existe en el repositorio"
                    )
                else:
                    _check_markdown_links(cs_path, errors)

            # Validar existencia física de archivos marcados [MODIFY] o [DELETE]
            for art in req_data["boundaries"]["artifacts"]:
                norm_path = art["path"].replace("\\", "/").lstrip("./")
                declared_artifacts.add(norm_path)
                if art["action"] in ("MODIFY", "DELETE") and not (project_root / norm_path).exists():
                    errors.append(
                        f"{req_id}: El archivo '{norm_path}' está marcado como [{art['action']}], pero no existe en disco"
                    )

    # 4. Verificar sintaxis básica de diagramas Mermaid y límite Rolling Window (máx 3 filas)
    valid_mermaid_types = (
        "flowchart",
        "sequenceDiagram",
        "classDiagram",
        "erDiagram",
        "stateDiagram",
        "graph",
    )
    for md_file in sorted(docs_dir.rglob("*.md")):
        md_text = md_file.read_text(encoding="utf-8")
        mermaid_blocks = re.findall(r"```mermaid\s+(.*?)\s+```", md_text, re.DOTALL)
        for b in mermaid_blocks:
            first_line = b.strip().splitlines()[0].strip() if b.strip() else ""
            if not any(first_line.startswith(vt) for vt in valid_mermaid_types):
                warnings.append(
                    f"Diagrama Mermaid sin encabezado estándar en {md_file.name}: '{first_line}'"
                )

        rev_rows = count_rolling_history_rows(md_text)
        if rev_rows > 3:
            warnings.append(
                f"Historial de Revisiones en '{md_file.relative_to(docs_dir).as_posix()}' tiene {rev_rows} filas (máximo Rolling Window: 3)"
            )

    # 5. Verificación Git Pre-commit contra commits fantasma (--staged)
    if check_staged:
        _verify_staged_commits(project_root, declared_artifacts, has_active_reqs, errors)

    # 6. Auditoría opcional de alertas Dependabot en GitHub (--security)
    if check_security:
        sec_errors, sec_warnings, sec_infos = audit_github_dependabot_alerts(project_root)
        for info_msg in sec_infos:
            print(info_msg)
        warnings.extend(sec_warnings)
        errors.extend(sec_errors)

    # 7. Reporte final
    print("-" * 60)
    if warnings:
        print(f"[WARN] Advertencias encontradas ({len(warnings)}):")
        for w in warnings:
            print(f"   - {w}")
    else:
        print("[OK] Cero advertencias de catálogo o Rolling Window.")

    if errors:
        print(f"\n[ERROR] Errores de integridad detectados ({len(errors)}):")
        for e in errors:
            print(f"   - {e}")
        return False

    print("\n[OK] Todos los artefactos, enlaces y esquemas superaron la verificación con éxito.\n")
    return True
