import re
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple

from backend_spec.validator.schema_validator import (
    extract_requirement_data,
    extract_use_case_data,
)

IMPACT_RANK = {"PATCH": 1, "MINOR": 2, "MAJOR": 3}
PRIO_ORDER = {"P1": 1, "P2": 2, "P3": 3}


def strip_sync_items_and_fenced(text: str) -> str:
    """Elimina bloques cercados y la seccion generada SYNC:ITEMS para no re-parsearlos."""
    cleaned = re.sub(r"```.*?```", "", text, flags=re.DOTALL)
    cleaned = re.sub(
        r"<!--\s*SYNC:ITEMS:START\s*-->.*?<!--\s*SYNC:ITEMS:END\s*-->",
        "",
        cleaned,
        flags=re.DOTALL,
    )
    return cleaned


def collect_active_requirements(backlog_dir: Path) -> List[Dict[str, Any]]:
    """Recolecta requerimientos activos tanto inline en pending.md como en docs/backlog/items/*.md."""
    backlog_dir = Path(backlog_dir)
    collected: List[Dict[str, Any]] = []
    req_pattern = re.compile(
        r"(###\s*\[REQ-[^\]]+\].*?)(?=###\s*\[REQ-|\n##\s+Milestone|\Z)",
        re.DOTALL,
    )

    pending_file = backlog_dir / "pending.md"
    if pending_file.is_file():
        pending_text = strip_sync_items_and_fenced(
            pending_file.read_text(encoding="utf-8")
        )
        for raw_block in req_pattern.findall(pending_text):
            req_data = extract_requirement_data(raw_block)
            if not req_data.get("id"):
                continue
            req_data["_source"] = "inline"
            req_data["_file"] = pending_file
            req_data["_rel_path"] = "pending.md"
            req_data["_raw_block"] = raw_block.strip()
            collected.append(req_data)

    items_dir = backlog_dir / "items"
    if items_dir.is_dir():
        for item_file in sorted(items_dir.glob("*.md")):
            if item_file.name.startswith("_") or item_file.name == "index.md":
                continue
            item_text = re.sub(
                r"```.*?```",
                "",
                item_file.read_text(encoding="utf-8"),
                flags=re.DOTALL,
            )
            for raw_block in req_pattern.findall(item_text):
                req_data = extract_requirement_data(raw_block)
                if not req_data.get("id"):
                    continue
                req_data["_source"] = "per_file"
                req_data["_file"] = item_file
                req_data["_rel_path"] = f"items/{item_file.name}"
                req_data["_raw_block"] = raw_block.strip()
                collected.append(req_data)

    return collected


def _requirement_status_label(req_data: Dict[str, Any]) -> str:
    criteria = req_data.get("acceptance_criteria") or []
    if criteria and all(c.get("completed") for c in criteria):
        return "Completado"
    if any(c.get("completed") for c in criteria):
        return "En Progreso"
    return "Pendiente"


def _normalize_milestone_label(raw_ver: str) -> str:
    cleaned = (raw_ver or "").strip()
    if not cleaned or cleaned.upper() == "N/A":
        return "N/A"
    return cleaned if cleaned.startswith(("v", "V")) else f"v{cleaned}"


def render_pending_items_block(backlog_dir: Path) -> str:
    """Renderiza el bloque consolidado SYNC:ITEMS agrupado por Milestone SemVer ascendente."""
    reqs = collect_active_requirements(backlog_dir)
    if not reqs:
        return "_Sin requerimientos pendientes en el milestone actual._"

    grouped: Dict[str, List[Dict[str, Any]]] = {}
    for req in reqs:
        ms_label = _normalize_milestone_label(str(req.get("target_version") or ""))
        grouped.setdefault(ms_label, []).append(req)

    sorted_milestones = sorted(grouped.keys(), key=_semver_sort_key)
    sections: List[str] = []

    for ms in sorted_milestones:
        ms_reqs = grouped[ms]
        max_rank = 0
        max_impact = "PATCH"
        for req in ms_reqs:
            imp = str(req.get("impact_type") or "MINOR").upper()
            rank = IMPACT_RANK.get(imp, 2)
            if rank > max_rank:
                max_rank = rank
                max_impact = imp if imp in IMPACT_RANK else "MINOR"

        ms_reqs_sorted = sorted(
            ms_reqs,
            key=lambda r: (
                PRIO_ORDER.get(str(r.get("priority") or "P2"), 99),
                str(r.get("id") or ""),
            ),
        )
        lines = [f"## Milestone {ms} (Impacto máximo: {max_impact})", ""]
        for req in ms_reqs_sorted:
            req_id = req["id"]
            title = req["title"]
            priority = req.get("priority") or "P2"
            impact = req.get("impact_type") or "MINOR"
            status = _requirement_status_label(req)
            if req.get("_source") == "per_file":
                rel_link = req["_rel_path"]
                lines.append(
                    f"- [`{req_id}`]({rel_link}) — **{title}** (`{priority}`, `{impact}`, {status})"
                )
            else:
                lines.append(
                    f"- `{req_id}` — **{title}** (`{priority}`, `{impact}`, {status}, inline en `pending.md`)"
                )
        sections.append("\n".join(lines))

    return "\n\n".join(sections)


def _replace_sync_section(
    doc_text: str, marker: str, fallback_heading_regex: str, new_block: str
) -> str:
    start_tag = f"<!-- SYNC:{marker}:START -->"
    end_tag = f"<!-- SYNC:{marker}:END -->"

    if start_tag in doc_text and end_tag in doc_text:
        pattern = re.compile(
            rf"{re.escape(start_tag)}.*?{re.escape(end_tag)}", re.DOTALL
        )
        replacement = f"{start_tag}\n{new_block.strip()}\n{end_tag}"
        return pattern.sub(lambda _: replacement, doc_text, count=1)

    heading_match = re.search(fallback_heading_regex, doc_text)
    if heading_match:
        insert_start = heading_match.end()
        next_sec = re.search(r"\n---\s*\n|\n##\s+", doc_text[insert_start:])
        if next_sec:
            end_pos = insert_start + next_sec.start()
            return (
                doc_text[:insert_start]
                + f"\n\n{start_tag}\n{new_block.strip()}\n{end_tag}\n"
                + doc_text[end_pos:]
            )
        return (
            doc_text[:insert_start].rstrip()
            + f"\n\n{start_tag}\n{new_block.strip()}\n{end_tag}\n"
        )

    return doc_text.rstrip() + f"\n\n{start_tag}\n{new_block.strip()}\n{end_tag}\n"


def _discover_use_case_files(func_dir: Path) -> List[Path]:
    files: List[Path] = []
    flat_dir = func_dir / "use-cases"
    if flat_dir.exists():
        for md in sorted(flat_dir.glob("*.md")):
            if not md.name.startswith("_") and md.name != "index.md":
                files.append(md)

    for sub in sorted(func_dir.iterdir()):
        if sub.is_dir() and sub.name != "use-cases":
            for md in sorted(sub.rglob("*.md")):
                if not md.name.startswith("_") and md.name != "index.md":
                    files.append(md)
    return files


def _read_detected_domains(project_root: Path) -> List[str]:
    report_file = project_root / ".spec" / "bootstrap-report.md"
    config_file = project_root / ".spec" / "config.yaml"
    domains: Set[str] = set()

    if report_file.exists():
        try:
            text = report_file.read_text(encoding="utf-8")
            m = re.search(r"-\s*\*\*Dominios Sugeridos:\*\*\s*(.+)", text)
            if m:
                raw_domains = re.findall(r"`([a-zA-Z0-9_-]+)`", m.group(1))
                domains.update(raw_domains)
        except Exception:
            pass

    if not domains and config_file.exists():
        try:
            cfg_text = config_file.read_text(encoding="utf-8")
            m_doms = re.findall(r"-\s*([a-zA-Z0-9_-]+)", cfg_text)
            domains.update(m_doms)
        except Exception:
            pass

    return sorted(domains)


def _semver_sort_key(version_str: str) -> Tuple[int, Tuple[int, ...], int, str]:
    clean = (version_str or "").strip().lstrip("vV")
    match = re.match(r"^(\d+(?:\.\d+)*)(.*)$", clean)
    if not match:
        return (1, (999999, 999999, 999999), 1, clean)
    nums = tuple(int(part) for part in match.group(1).split("."))
    while len(nums) < 3:
        nums = nums + (0,)
    suffix = match.group(2).strip()
    is_release = 1 if not suffix else 0
    return (0, nums, is_release, suffix)


def run_sync_index(project_root: Path) -> Tuple[int, int]:
    """
    Sincroniza en disco docs/backlog/index.md y docs/functional/index.md.
    Retorna (cantidad_reqs_sincronizados, cantidad_casos_uso_sincronizados).
    """
    project_root = Path(project_root).resolve()
    docs_dir = project_root / "docs"

    if not docs_dir.exists():
        print("[ERROR] docs/ no encontrado.")
        return 0, 0

    print("\n[INFO] Sincronizando catálogos index.md en disco...")
    synced_reqs = 0
    synced_ucs = 0

    # 1. Sincronizar docs/backlog/pending.md (SYNC:ITEMS) y docs/backlog/index.md (SYNC:BACKLOG_TABLE)
    backlog_dir = docs_dir / "backlog"
    pending_file = backlog_dir / "pending.md"
    backlog_index = backlog_dir / "index.md"
    active_reqs = collect_active_requirements(backlog_dir) if backlog_dir.is_dir() else []

    if pending_file.exists():
        pending_content = pending_file.read_text(encoding="utf-8")
        has_sync_items = (
            "<!-- SYNC:ITEMS:START -->" in pending_content
            and "<!-- SYNC:ITEMS:END -->" in pending_content
        )
        has_per_file = any(r.get("_source") == "per_file" for r in active_reqs)
        if has_sync_items or has_per_file:
            items_block = render_pending_items_block(backlog_dir)
            updated_pending = _replace_sync_section(
                pending_content,
                "ITEMS",
                r"^#\s+Backlog[^\n]*",
                items_block,
            )
            if updated_pending != pending_content:
                pending_file.write_text(updated_pending, encoding="utf-8")
                print("[OK] Sincronizado bloque SYNC:ITEMS en docs/backlog/pending.md")

    if backlog_index.exists():
        entries = []
        for req_data in active_reqs:
            req_id = req_data["id"]
            if not req_id:
                continue
            status = _requirement_status_label(req_data)
            target_ver = (req_data.get("target_version") or "").strip() or "N/A"
            priority = req_data["priority"] or "P2"
            func_ref = req_data["references"]["functional"] or "N/A"
            tech_refs = ", ".join(f"`{t}`" for t in req_data["references"]["technical"]) or "N/A"
            func_disp = f"`{func_ref}`" if not func_ref.startswith("`") else func_ref
            row = (
                f"| `{req_id}` | {req_data['title']} | `{target_ver}` | `{req_data['impact_type'] or 'MINOR'}` | "
                f"`{priority}` | {status} | {func_disp} | {tech_refs} |"
            )
            sort_key = (_semver_sort_key(target_ver), PRIO_ORDER.get(priority, 99), req_id)
            entries.append((sort_key, row))

        entries.sort(key=lambda item: item[0])
        rows: List[str] = [row for _, row in entries]

        synced_reqs = len(rows)
        if rows:
            table_md = (
                "| ID Requerimiento | Título | Version | Impacto | Prioridad | Estado | Ref. Funcional | Ref. Técnica |\n"
                "| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |\n"
                + "\n".join(rows)
            )
        else:
            table_md = "_Sin requerimientos pendientes en el milestone actual._"

        idx_text = backlog_index.read_text(encoding="utf-8")
        updated_idx = _replace_sync_section(
            idx_text,
            "BACKLOG_TABLE",
            r"##\s+Resumen del Milestone Activo[^\n]*",
            table_md,
        )
        backlog_index.write_text(updated_idx, encoding="utf-8")
        print(f"[OK] Sincronizados {synced_reqs} requerimientos en docs/backlog/index.md")

    # 2. Sincronizar docs/functional/index.md desde docs/functional/**/use-cases/*.md
    func_dir = docs_dir / "functional"
    func_index = func_dir / "index.md"
    if func_dir.exists() and func_index.exists():
        uc_files = _discover_use_case_files(func_dir)
        uc_rows: List[str] = []
        covered_domains: Set[str] = set()

        for uc_path in uc_files:
            uc_text = uc_path.read_text(encoding="utf-8")
            uc_data, _ = extract_use_case_data(uc_text)
            rel_link = uc_path.relative_to(func_dir).as_posix()
            uc_id = uc_data["id"] or uc_path.stem
            title = uc_data["title"] or uc_path.stem
            domain = uc_data["domain"] or "core"
            covered_domains.add(domain.lower())
            status = uc_data["status"] or "Activo"
            has_ocl = "Sí" if any("ocl_contract" in r for r in uc_data["business_rules"]) else "No"
            uc_rows.append(
                f"| `{uc_id}` | `{domain}` | {title} | [{uc_path.name}](./{rel_link}) | {status} | {has_ocl} |"
            )

        synced_ucs = len(uc_rows)
        if uc_rows:
            uc_table = (
                "| ID | Dominio | Caso de Uso | Archivo | Estado | OCL |\n"
                "| :--- | :--- | :--- | :--- | :--- | :--- |\n"
                + "\n".join(uc_rows)
            )
        else:
            uc_table = (
                "_Aún no hay casos de uso registrados. Se agregarán automáticamente al formalizar "
                "requerimientos `MAJOR` o `MINOR`._"
            )

        f_idx_text = func_index.read_text(encoding="utf-8")
        updated_f_idx = _replace_sync_section(
            f_idx_text,
            "FUNCTIONAL_CATALOG",
            r"##\s+(?:Catálogo de Casos de Uso|Dominios de Negocio y Casos de Uso)[^\n]*",
            uc_table,
        )

        # 3. Sincronizar Módulos Legados Detectados (Modo Progresivo / Strangler)
        all_detected_domains = _read_detected_domains(project_root)
        pending_domains = [d for d in all_detected_domains if d.lower() not in covered_domains]

        if pending_domains:
            pending_rows = [
                f"| `{dom}` | Detectado en código | Pendiente de formalización As-Is | Documentar `UC-{dom.upper()}-*` y test de caracterización al planificar cambios en este módulo. |"
                for dom in pending_domains
            ]
            pending_table = (
                "| Dominio Detectado | Origen | Estado | Directiva de Expansión (Just-In-Time) |\n"
                "| :--- | :--- | :--- | :--- |\n"
                + "\n".join(pending_rows)
            )
        else:
            pending_table = "_Sin dominios legados pendientes de levantamiento (cobertura funcional al día)._"

        if "SYNC:PENDING_DOMAINS:START" in updated_f_idx:
            updated_f_idx = _replace_sync_section(
                updated_f_idx,
                "PENDING_DOMAINS",
                r"##\s+Módulos Legados Detectados[^\n]*",
                pending_table,
            )

        func_index.write_text(updated_f_idx, encoding="utf-8")
        print(f"[OK] Sincronizados {synced_ucs} casos de uso en docs/functional/index.md")
        if pending_domains:
            print(f"[INFO] {len(pending_domains)} dominios legados pendientes de levantamiento registrados en docs/functional/index.md")

    print("[OK] Sincronización finalizada.\n")
    return synced_reqs, synced_ucs
