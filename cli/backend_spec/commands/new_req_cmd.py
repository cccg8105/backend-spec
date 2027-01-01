import datetime
import re
from pathlib import Path
from typing import Dict, Optional, Tuple

from backend_spec.commands.sync_index_cmd import (
    run_sync_index,
    strip_sync_items_and_fenced,
)
from backend_spec.validator.schema_validator import locate_framework_asset


def _slugify(text: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", text.strip().lower()).strip("-")
    return slug[:40] if slug else "feature"


def _read_config_settings(project_root: Path) -> Dict[str, str]:
    defaults = {
        "src_ext": ".ts",
        "src_dir": "src",
        "test_pattern": "tests/unit/{slug}.spec.ts",
        "current_milestone": "v0.2.0",
    }
    cfg = project_root / ".spec" / "config.yaml"
    if not cfg.exists():
        return defaults
    raw = cfg.read_text(encoding="utf-8")
    for k in tuple(defaults.keys()):
        m = re.search(rf'^{k}:\s*["\']?([^"\'\r\n]+)["\']?', raw, re.MULTILINE)
        if m:
            defaults[k] = m.group(1).strip()
    return defaults


def _read_backlog_mode(project_root: Path) -> str:
    cfg = project_root / ".spec" / "config.yaml"
    if not cfg.is_file():
        return "single-file"
    raw = cfg.read_text(encoding="utf-8", errors="ignore")
    block_match = re.search(
        r"^backlog:\s*(?:#[^\r\n]*)?\r?\n((?:[ \t]+[^\r\n]*\r?\n?)*)",
        raw,
        re.MULTILINE,
    )
    if not block_match:
        return "single-file"
    mode_match = re.search(
        r"^[ \t]+mode:\s*([^\r\n#]+)",
        block_match.group(1),
        re.MULTILINE,
    )
    if not mode_match:
        return "single-file"
    mode = mode_match.group(1).strip().strip("\"'").lower()
    return "multi-file" if mode in ("multi-file", "per-file") else "single-file"


def _find_audit_proposal(project_root: Path, audit_id: str) -> Optional[Dict[str, str]]:
    audit_file = project_root / "docs" / "backlog" / "audit-proposals.md"
    if not audit_file.exists():
        return None
    content = audit_file.read_text(encoding="utf-8")
    clean_id = audit_id.strip("[]")
    pattern = rf"###\s*\[{re.escape(clean_id)}\]\s*([^\n\r]+)(.*?)(?=###\s*\[|\Z)"
    match = re.search(pattern, content, re.DOTALL)
    if not match:
        return None

    title = match.group(1).strip()
    body = match.group(2)

    m_dom = re.search(r"-\s*\*\*Dominio:\*\*\s*`?([a-zA-Z0-9_-]+)`?", body)
    domain = m_dom.group(1).strip() if m_dom else "core"

    m_impact = re.search(r"-\s*\*\*Impacto Estimado:\*\*\s*`?(MAJOR|MINOR|PATCH)`?", body, re.IGNORECASE)
    impact = m_impact.group(1).strip().upper() if m_impact else "PATCH"

    m_sev = re.search(r"-\s*\*\*Severidad Sugerida:\*\*\s*`?(P1|P2|P3)`?", body, re.IGNORECASE)
    priority = m_sev.group(1).strip().upper() if m_sev else "P2"

    m_evid = re.search(r"-\s*\*\*Evidencia en Código:\*\*\s*`?([^`\n\r]+)`?", body)
    evidence = m_evid.group(1).strip() if m_evid else ""

    return {
        "id": clean_id,
        "title": title,
        "domain": domain,
        "impact": impact,
        "priority": priority,
        "evidence": evidence,
    }


def _mark_audit_proposal_promoted(project_root: Path, audit_id: str, req_id: str) -> bool:
    audit_file = project_root / "docs" / "backlog" / "audit-proposals.md"
    if not audit_file.exists():
        return False
    content = audit_file.read_text(encoding="utf-8")
    clean_id = audit_id.strip("[]")
    pattern = rf"(###\s*\[{re.escape(clean_id)}\][^\n\r]*\n.*?-\s*\*\*Estado:\*\*\s*)([^\n\r]+)"
    updated, count = re.subn(pattern, rf"\1Promovido a {req_id}", content, count=1, flags=re.DOTALL)
    if count > 0:
        audit_file.write_text(updated, encoding="utf-8")
        return True
    return False


def _insert_req_under_milestone(
    pending_content: str, req_block: str, target_version: str
) -> str:
    """Inserta req_block bajo la sección ## Milestone <ver_header>, creándola si no existe."""
    clean_ver = target_version.strip()
    ver_header = clean_ver if clean_ver.startswith("v") else f"v{clean_ver}"
    clean_block = req_block.strip()

    header_re = re.compile(
        rf"^##\s+Milestone\s+{re.escape(ver_header)}\b[^\r\n]*", re.MULTILINE
    )
    # Ignorar coincidencias de ## Milestone dentro de <!-- SYNC:ITEMS:START/END -->
    sync_span_match = re.search(
        r"<!--\s*SYNC:ITEMS:START\s*-->.*?<!--\s*SYNC:ITEMS:END\s*-->",
        pending_content,
        re.DOTALL,
    )
    header_match = None
    for m in header_re.finditer(pending_content):
        if sync_span_match and sync_span_match.start() <= m.start() < sync_span_match.end():
            continue
        header_match = m
        break

    if not header_match:
        base = pending_content.rstrip()
        if base:
            return f"{base}\n\n---\n\n## Milestone {ver_header}\n\n{clean_block}\n"
        return f"## Milestone {ver_header}\n\n{clean_block}\n"

    sec_start = header_match.end()
    next_ms = re.search(
        r"(?:\r?\n---\s*)*\r?\n##\s+Milestone\s+", pending_content[sec_start:]
    )
    sec_end = sec_start + next_ms.start() if next_ms else len(pending_content)

    section_body = pending_content[sec_start:sec_end]
    section_body = re.sub(
        r"^\*\(Sin requerimientos pendientes[^\r\n]*\)\*\s*$",
        "",
        section_body,
        flags=re.MULTILINE,
    ).strip()

    if section_body:
        new_section = f"\n\n{section_body}\n\n{clean_block}\n"
    else:
        new_section = f"\n\n{clean_block}\n"

    suffix = pending_content[sec_end:]
    return pending_content[:sec_start] + new_section + suffix


def _create_change_spec_file(
    project_root: Path,
    req_id: str,
    title: str,
    impact: str,
    uc_ref: str,
) -> Tuple[str, bool]:
    rel_path = f"docs/backlog/changes/{req_id}.md"
    dest = project_root / rel_path
    if dest.exists():
        return rel_path, False

    local_tmpl = project_root / ".spec" / "templates" / "_template_change_spec.md"
    template_text: Optional[str] = None
    if local_tmpl.is_file():
        template_text = local_tmpl.read_text(encoding="utf-8")
    else:
        fw_templates = locate_framework_asset("templates")
        if fw_templates:
            fw_tmpl = fw_templates / ".spec" / "templates" / "_template_change_spec.md"
            if fw_tmpl.is_file():
                template_text = fw_tmpl.read_text(encoding="utf-8")

    today = datetime.date.today().isoformat()
    if template_text is None:
        template_text = (
            f"---\n"
            f"id: CHG-{req_id}\n"
            f'requirement: "{req_id}"\n'
            f'impact_type: "{impact.upper()}"\n'
            f"status: Borrador\n"
            f"date: {today}\n"
            f"---\n\n"
            f"# Detalle de Cambio: {req_id} - {title}\n\n"
            f"## 1. Contexto y Objetivo / Diagnostico (/diagnose)\n\n"
            f"- **Contexto / Problema:** {title}\n\n"
            f"## 2. Impacto en Documentos Vivos (Delta)\n\n"
            f"| Documento Vivo | Tipo (`UC`/`Technical`) | Accion (`Enriquecer`/`Crear`/`Sin impacto`) | Detalle del Delta |\n"
            f"| :--- | :--- | :--- | :--- |\n"
            f"| `{uc_ref}` | `UC` | `Enriquecer` | Pendiente de detalle. |\n\n"
            f"## 3. Diseno Tactico y Plan Paso a Paso\n\n"
            f"1. Implementar cambios dentro de las fronteras declaradas.\n\n"
            f"## 4. Plan de Pruebas y Riesgos\n\n"
            f"- Ejecutar suite de pruebas completa y `backend-spec check`.\n"
        )
    else:
        rendered = template_text.replace("CHG-REQ-[DOMINIO]-[NUM]", f"CHG-{req_id}")
        rendered = rendered.replace("REQ-[DOMINIO]-[NUM]", req_id)
        rendered = rendered.replace("[MAJOR | MINOR | PATCH]", impact.upper())
        rendered = rendered.replace("YYYY-MM-DD", today)
        rendered = rendered.replace("[Titulo del Requerimiento]", title)
        if uc_ref and not uc_ref.upper().startswith("N/A"):
            rendered = rendered.replace(
                "docs/functional/use-cases/UC-[DOMINIO]-[NUM]-[slug].md", uc_ref
            )
        template_text = rendered

    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(template_text, encoding="utf-8")
    return rel_path, True


def run_new_req(
    project_root: Path,
    title: Optional[str] = None,
    domain: str = "core",
    priority: str = "P2",
    impact: str = "MINOR",
    target_version: Optional[str] = None,
    uc_ref: Optional[str] = None,
    fast_track: bool = False,
    from_audit: Optional[str] = None,
    with_change_spec: bool = False,
    per_file: Optional[bool] = None,
) -> Optional[str]:
    project_root = Path(project_root).resolve()
    pending_file = project_root / "docs" / "backlog" / "pending.md"
    changelog_file = project_root / "docs" / "backlog" / "changelog.md"

    if not pending_file.exists():
        print("[ERROR] docs/backlog/pending.md no encontrado. Ejecuta 'backend-spec init' primero.")
        return None

    if from_audit:
        audit_info = _find_audit_proposal(project_root, from_audit)
        if not audit_info:
            print(f"[ERROR] No se encontró la propuesta de auditoría '{from_audit}' en docs/backlog/audit-proposals.md.")
            return None
        title = title or audit_info["title"]
        domain = audit_info["domain"]
        impact = audit_info["impact"]
        priority = priority if priority != "P2" else audit_info["priority"]
        print(f"[INFO] Promoviendo propuesta de auditoría [{audit_info['id']}]: '{title}' (Impacto: {impact}, Prioridad: {priority})")
    elif not title:
        print("[ERROR] Debes proporcionar un título para el requerimiento o usar --from-audit <ID>.")
        return None

    pending_content = pending_file.read_text(encoding="utf-8")
    changelog_content = (
        changelog_file.read_text(encoding="utf-8") if changelog_file.exists() else ""
    )
    items_dir = project_root / "docs" / "backlog" / "items"
    items_history = ""
    if items_dir.is_dir():
        items_history = "\n".join(
            p.read_text(encoding="utf-8")
            for p in sorted(items_dir.glob("*.md"))
            if not p.name.startswith("_") and p.name != "index.md"
        )

    domain_upper = re.sub(r"[^A-Z0-9]", "", domain.upper()) or "CORE"
    combined_history = pending_content + "\n" + changelog_content + "\n" + items_history
    existing_ids = re.findall(rf"REQ-{domain_upper}-(\d+)", combined_history)
    next_num = max(int(i) for i in existing_ids) + 1 if existing_ids else 1
    req_id = f"REQ-{domain_upper}-{next_num:03d}"

    cfg = _read_config_settings(project_root)
    if not target_version:
        stripped_for_ms = strip_sync_items_and_fenced(pending_content)
        v_match = re.search(r"##\s+Milestone\s+([^\s\n]+)", stripped_for_ms)
        target_version = v_match.group(1).strip() if v_match else cfg["current_milestone"]

    use_per_file = (
        bool(per_file)
        if per_file is not None
        else (_read_backlog_mode(project_root) == "multi-file")
    )

    is_fast_track = fast_track or (impact.upper() == "PATCH")
    slug = _slugify(title)
    slug_snake = slug.replace("-", "_")
    slug_pascal = "".join(part.capitalize() for part in slug.split("-"))

    src_ext = cfg["src_ext"]
    src_dir = cfg["src_dir"]
    if src_ext == ".py":
        src_artifact = f"{src_dir}/application/{domain.lower()}_{slug_snake}{src_ext}"
    elif src_ext in (".java", ".kt", ".cs"):
        src_artifact = f"{src_dir}/{domain.lower()}/{slug_pascal}Service{src_ext}"
    elif src_ext in (".go", ".rs"):
        src_artifact = f"{src_dir}/{domain.lower()}/{slug_snake}{src_ext}"
    else:
        src_artifact = f"{src_dir}/application/use-cases/{slug}.use-case{src_ext}"

    test_artifact = (
        cfg["test_pattern"]
        .replace("{slug}", slug)
        .replace("{slug_snake}", slug_snake)
        .replace("{slug_pascal}", slug_pascal)
    )

    if from_audit and audit_info.get("evidence"):
        # Si la propuesta indicaba un archivo de evidencia real, preferirlo como artefacto a modificar
        clean_evid = audit_info["evidence"].split(":")[0].strip()
        if (project_root / clean_evid).exists():
            src_artifact = clean_evid

    if is_fast_track:
        resolved_uc_ref = uc_ref if uc_ref else "N/A (PATCH / Fast-Track)"
        req_type_label = "Hotfix / Fix (PATCH - Fast-Track)"
        action_src = "MODIFY" if (project_root / src_artifact).exists() else "NEW"
        change_spec_rel = ""
        cs_created = False
        change_spec_line = ""
        if with_change_spec:
            change_spec_rel, cs_created = _create_change_spec_file(
                project_root, req_id, title, impact, resolved_uc_ref
            )
            change_spec_line = f"\n- **Detalle de Cambio:** `{change_spec_rel}`"
        req_block = f"""
### [{req_id}] {title}
- **Prioridad:** {priority}
- **Tipo:** {req_type_label}
- **Versión Objetivo:** `{target_version}`
- **Referencia Funcional:** `{resolved_uc_ref}`
- **Referencia Técnica:** `docs/technical/component-design.md`{change_spec_line}

#### Fronteras y Artefactos:
- **Artefactos a Modificar / Crear:**
  - `{src_artifact}` [{action_src}]
  - `{test_artifact}` [NEW]
- **Restricciones:**
  - Carril Fast-Track (`PATCH`): prohibido alterar contratos públicos de API o esquemas de base de datos.

#### Criterios de Aceptación:
- [ ] Reproducir el defecto mediante test automatizado de regresión antes del fix.
- [ ] Aplicar corrección verificando que la suite de pruebas pase al 100%.
"""
    else:
        resolved_uc_ref = (
            uc_ref
            if uc_ref
            else f"docs/functional/use-cases/UC-{domain_upper}-{next_num:03d}-{slug}.md"
        )
        action_src = "MODIFY" if (project_root / src_artifact).exists() else "NEW"
        change_spec_rel = ""
        cs_created = False
        change_spec_line = ""
        if with_change_spec:
            change_spec_rel, cs_created = _create_change_spec_file(
                project_root, req_id, title, impact, resolved_uc_ref
            )
            change_spec_line = f"\n- **Detalle de Cambio:** `{change_spec_rel}`"
        req_block = f"""
### [{req_id}] {title}
- **Prioridad:** {priority}
- **Tipo:** Feature ({impact.upper()})
- **Versión Objetivo:** `{target_version}`
- **Referencia Funcional:** `{resolved_uc_ref}`
- **Referencia Técnica:** `docs/technical/component-design.md`, `docs/technical/api-contracts.md`{change_spec_line}

#### Fronteras y Artefactos:
- **Artefactos a Modificar / Crear:**
  - `{src_artifact}` [{action_src}]
  - `{test_artifact}` [NEW]
- **Restricciones:**
  - Respetar los contratos de arquitectura e idempotencia definidos en `docs/technical/`.

#### Criterios de Aceptación:
- [ ] Implementar la lógica del caso de uso conforme a sus reglas de negocio.
- [ ] Pruebas unitarias (*Spec-First*) pasando al 100%.
"""

    if use_per_file:
        items_dir.mkdir(parents=True, exist_ok=True)
        item_file = items_dir / f"{req_id}.md"
        item_file.write_text(req_block.strip() + "\n", encoding="utf-8")
    else:
        updated_content = _insert_req_under_milestone(
            pending_content, req_block, target_version
        )
        pending_file.write_text(updated_content, encoding="utf-8")

    if from_audit:
        _mark_audit_proposal_promoted(project_root, from_audit, req_id)
        print(f"[OK] Estado de propuesta en docs/backlog/audit-proposals.md actualizado a 'Promovido a {req_id}'")

    run_sync_index(project_root)

    print(f"[OK] Requerimiento creado exitosamente: {req_id}")
    if use_per_file:
        print(f"[INFO] Archivo creado: docs/backlog/items/{req_id}.md")
    else:
        print("[INFO] Archivo actualizado: docs/backlog/pending.md")
    if with_change_spec:
        if cs_created:
            print(f"[OK] Detalle de Cambio creado: {change_spec_rel}")
        else:
            print(f"[INFO] Detalle de Cambio existente conservado: {change_spec_rel}")
    if is_fast_track:
        if uc_ref:
            print(
                f"[INFO] Modo Fast-Track (PATCH) activado con Referencia Funcional explicita: '{resolved_uc_ref}'.\n"
            )
        else:
            print("[INFO] Modo Fast-Track (PATCH) activado: ceremonia ligera sin exigir nuevo caso de uso.\n")
    else:
        print(f"[INFO] Asegúrate de crear/actualizar '{resolved_uc_ref}' antes de ejecutar 'backend-spec check'.\n")
    return req_id
