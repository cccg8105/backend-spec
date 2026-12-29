import datetime
import json
import os
import re
import shutil
import stat
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from backend_spec import __version__
from backend_spec.commands.bootstrap_cmd import _scan_manifest_tech, _update_tech_stack_sync
from backend_spec.commands.check_cmd import run_check
from backend_spec.commands.sync_index_cmd import run_sync_index
from backend_spec.detector.ecosystem_detector import detect_ecosystem, ECOSYSTEM_SIGNATURES
from backend_spec.detector.version_extractor import compute_next_milestone, extract_version
from backend_spec.validator.schema_validator import locate_framework_asset

HARNESS_NAMES: Tuple[str, ...] = ("antigravity", "cursor", "claude", "windsurf", "grok")

HARNESS_DETECTION_PATHS = {
    "antigravity": [
        Path(".agents/rules/backend-spec.md"),
        Path(".agents/skills/backend-spec"),
        Path(".gemini/rules/backend-spec.md"),
        Path(".gemini/skills/backend-spec"),
    ],
    "cursor": [Path(".cursor/rules/backend-spec.mdc"), Path(".cursor/commands")],
    "claude": [Path("CLAUDE.md"), Path(".claude/commands")],
    "windsurf": [Path(".windsurfrules"), Path(".windsurf/workflows")],
    "grok": [Path(".grok/hooks/backend-spec-backlog-guard.json")],
}

HARNESS_SKILLS: Dict[str, Tuple[str, ...]] = {
    "antigravity": ("backend-spec", "backend-spec-bootstrap", "backend-deploy"),
    "cursor": ("backend-spec", "backend-spec-bootstrap", "backend-deploy", "spec-grill"),
    "claude": ("backend-spec", "backend-spec-bootstrap", "backend-deploy", "spec-grill"),
    "windsurf": ("backend-spec", "backend-spec-bootstrap", "backend-deploy", "spec-grill"),
}


def _detect_installed_harnesses(target_dir: Path) -> List[str]:
    detected = []
    for h_name, paths in HARNESS_DETECTION_PATHS.items():
        if any((target_dir / p).exists() for p in paths):
            detected.append(h_name)
    return detected


def _update_managed_markdown(dest_path: Path, template_path: Path, dry_run: bool = False) -> str:
    template_content = template_path.read_text(encoding="utf-8")
    tmpl_match = re.search(
        r"<!-- BACKEND-SPEC:START -->(.*?)<!-- BACKEND-SPEC:END -->",
        template_content,
        re.DOTALL,
    )
    new_managed_block = tmpl_match.group(1).strip() if tmpl_match else template_content.strip()
    full_managed_section = f"<!-- BACKEND-SPEC:START -->\n{new_managed_block}\n<!-- BACKEND-SPEC:END -->"

    if not dest_path.exists():
        if not dry_run:
            dest_path.parent.mkdir(parents=True, exist_ok=True)
            dest_path.write_text(template_content, encoding="utf-8")
        return "CREATED"

    dest_content = dest_path.read_text(encoding="utf-8")
    dest_match = re.search(
        r"<!-- BACKEND-SPEC:START -->.*?<!-- BACKEND-SPEC:END -->",
        dest_content,
        re.DOTALL,
    )
    if dest_match:
        updated_content = (
            dest_content[: dest_match.start()]
            + full_managed_section
            + dest_content[dest_match.end() :]
        )
        if not dry_run:
            dest_path.write_text(updated_content, encoding="utf-8")
        return "UPDATED_BLOCK"

    # Archivo pre-existente sin marcadores
    legacy_indicators = [
        "# Instrucciones del Proyecto: backend-spec",
        "# Regla de Trabajo: backend-spec",
        "# backend-spec Rules for Windsurf",
    ]
    is_pure_legacy = any(ind in dest_content for ind in legacy_indicators)
    fm_match = re.match(r"\A---\s*\r?\n(.*?)\r?\n---\s*(?:\r?\n|$)", dest_content, re.DOTALL)

    if is_pure_legacy:
        if not dry_run:
            dest_path.write_text(template_content, encoding="utf-8")
        return "MIGRATED_TO_MANAGED"
    else:
        # El usuario tenía reglas o contenido propio en este archivo
        if fm_match:
            fm = dest_content[: fm_match.end()]
            rest = dest_content[fm_match.end() :].strip()
            updated_content = f"{fm}\n{full_managed_section}\n\n<!-- Custom Project Rules -->\n{rest}\n"
        else:
            updated_content = f"{full_managed_section}\n\n<!-- Custom Project Rules -->\n{dest_content.strip()}\n"
        if not dry_run:
            dest_path.write_text(updated_content, encoding="utf-8")
        return "MERGED_PRESERVING_USER_CONTENT"


def _merge_graphifyignore(dest_path: Path, template_path: Path, dry_run: bool = False) -> int:
    if not dest_path.exists():
        if not dry_run:
            dest_path.write_text(template_path.read_text(encoding="utf-8"), encoding="utf-8")
        return -1

    existing_lines = dest_path.read_text(encoding="utf-8").splitlines()
    existing_stripped = {
        l.strip() for l in existing_lines if l.strip() and not l.strip().startswith("#")
    }

    tmpl_lines = template_path.read_text(encoding="utf-8").splitlines()
    added_lines = []
    for l in tmpl_lines:
        s = l.strip()
        if s and not s.startswith("#") and s not in existing_stripped:
            added_lines.append(l)
            existing_stripped.add(s)

    if added_lines and not dry_run:
        new_content = (
            dest_path.read_text(encoding="utf-8").rstrip()
            + "\n\n# backend-spec additions\n"
            + "\n".join(added_lines)
            + "\n"
        )
        dest_path.write_text(new_content, encoding="utf-8")
    return len(added_lines)


def _update_pre_commit_hook(target_dir: Path, hook_src: Path, dry_run: bool = False) -> str:
    git_dir = target_dir / ".git"
    if not git_dir.exists() or not git_dir.is_dir():
        return "NO_GIT"

    hooks_dir = git_dir / "hooks"
    hook_dest = hooks_dir / "pre-commit"

    hook_src_content = hook_src.read_text(encoding="utf-8")
    tmpl_match = re.search(
        r"# BACKEND-SPEC:START(.*?)# BACKEND-SPEC:END", hook_src_content, re.DOTALL
    )
    managed_block = (
        tmpl_match.group(1).strip() if tmpl_match else hook_src_content.strip()
    )
    full_managed_section = f"# BACKEND-SPEC:START\n{managed_block}\n# BACKEND-SPEC:END"

    if not hook_dest.exists():
        if not dry_run:
            hooks_dir.mkdir(parents=True, exist_ok=True)
            hook_dest.write_text(hook_src_content, encoding="utf-8")
            try:
                hook_dest.chmod(hook_dest.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
            except Exception:
                pass
        return "CREATED"

    current_dest = hook_dest.read_text(encoding="utf-8", errors="ignore")
    if "# BACKEND-SPEC:START" in current_dest and "# BACKEND-SPEC:END" in current_dest:
        dest_match = re.search(
            r"# BACKEND-SPEC:START.*?# BACKEND-SPEC:END", current_dest, re.DOTALL
        )
        updated = (
            current_dest[: dest_match.start()]
            + full_managed_section
            + current_dest[dest_match.end() :]
        )
        if not dry_run:
            hook_dest.write_text(updated, encoding="utf-8")
        return "UPDATED_BLOCK"

    if "backend-spec" in current_dest:
        # Era un hook v0.x de backend-spec completo
        if not dry_run:
            hook_dest.write_text(hook_src_content, encoding="utf-8")
        return "REPLACED_LEGACY"

    # Es un hook ajeno (husky, linters del usuario, etc.) -> inyectar managed block sin borrarlo
    exit_match = re.search(r"(?m)^\s*exit\s+0\s*$", current_dest)
    if exit_match:
        updated = (
            current_dest[: exit_match.start()]
            + f"\n{full_managed_section}\n\n"
            + current_dest[exit_match.start() :]
        )
    else:
        updated = current_dest.rstrip() + f"\n\n{full_managed_section}\n"

    if not dry_run:
        hook_dest.write_text(updated, encoding="utf-8")
        try:
            hook_dest.chmod(hook_dest.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        except Exception:
            pass
    return "INJECTED_INTO_EXISTING"


def _update_github_ci_workflow(
    target_dir: Path,
    templates_root: Path,
    ci: Optional[str] = None,
    force: bool = False,
    dry_run: bool = False,
) -> str:
    """Instala o actualiza el workflow gestionado .github/workflows/backend-spec-check.yml."""
    if ci == "none":
        return "SKIPPED"

    src_wf = templates_root / ".github" / "workflows" / "backend-spec-check.yml"
    if not src_wf.exists():
        return "MISSING_TEMPLATE"

    rendered = src_wf.read_text(encoding="utf-8").replace("{{FRAMEWORK_VERSION}}", __version__)
    dest_wf = target_dir / ".github" / "workflows" / "backend-spec-check.yml"

    if not dest_wf.exists():
        if ci != "github":
            return "NOT_INSTALLED"
        if not dry_run:
            dest_wf.parent.mkdir(parents=True, exist_ok=True)
            dest_wf.write_text(rendered, encoding="utf-8")
        return "CREATED"

    existing = dest_wf.read_text(encoding="utf-8", errors="ignore")
    if "# BACKEND-SPEC-CI-MANAGED" in existing or force:
        if not dry_run:
            dest_wf.write_text(rendered, encoding="utf-8")
        return "UPDATED"

    return "SKIPPED_CUSTOM"


def _copy_hook_scripts(
    src_dir: Path,
    dest_dir: Path,
    filenames: Tuple[str, ...],
    dry_run: bool = False,
) -> str:
    """Copia scripts de hooks (PreToolUse y Stop) respetando dry_run."""
    statuses: List[str] = []
    for name in filenames:
        src_script = src_dir / name
        dest_script = dest_dir / name
        if not src_script.exists():
            statuses.append("MISSING_TEMPLATE")
            continue
        statuses.append("UPDATED" if dest_script.exists() else "CREATED")
        if not dry_run:
            dest_script.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src_script, dest_script)

    if "CREATED" in statuses:
        return "CREATED"
    if "UPDATED" in statuses:
        return "UPDATED"
    return "MISSING_TEMPLATE"


def _merge_hook_entries(
    existing_list: List[Any],
    managed_entry: Dict[str, Any],
    is_managed_fn,
) -> Tuple[List[Any], bool]:
    new_list: List[Any] = []
    replaced = False
    has_foreign = False
    for entry in existing_list:
        if is_managed_fn(entry):
            if not replaced:
                new_list.append(managed_entry)
                replaced = True
        else:
            has_foreign = True
            new_list.append(entry)
    if not replaced:
        new_list.append(managed_entry)
    return new_list, has_foreign


def _install_antigravity_hooks(
    target_dir: Path,
    templates_root: Path,
    harnesses_root: Path,
    dry_run: bool = False,
) -> Tuple[str, str]:
    """Instala spec_backlog_guard.py + spec_stop_check.py y fusiona backend-spec-backlog-guard en .agents/hooks.json."""
    hook_key = "backend-spec-backlog-guard"

    # 1. Copiar scripts de hooks (PreToolUse y Stop)
    script_status = _copy_hook_scripts(
        templates_root / ".agents" / "hooks",
        target_dir / ".agents" / "hooks",
        ("spec_backlog_guard.py", "spec_stop_check.py"),
        dry_run=dry_run,
    )

    # 2. Fusionar .agents/hooks.json preservando hooks ajenos y enabled del usuario
    src_hooks = harnesses_root / "antigravity" / "hooks.json"
    dest_hooks = target_dir / ".agents" / "hooks.json"
    if not src_hooks.exists():
        return script_status, "MISSING_TEMPLATE"

    src_data = json.loads(src_hooks.read_text(encoding="utf-8"))
    managed_entry = dict(src_data[hook_key])

    if not dest_hooks.exists():
        if not dry_run:
            dest_hooks.parent.mkdir(parents=True, exist_ok=True)
            dest_hooks.write_text(
                json.dumps(src_data, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
        return script_status, "CREATED"

    try:
        existing_data = json.loads(dest_hooks.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return script_status, "SKIPPED_INVALID_JSON"

    if not isinstance(existing_data, dict):
        return script_status, "SKIPPED_INVALID_JSON"

    has_foreign_keys = any(k != hook_key for k in existing_data.keys())
    merged_entry = dict(managed_entry)
    existing_entry = existing_data.get(hook_key)
    if isinstance(existing_entry, dict) and isinstance(existing_entry.get("enabled"), bool):
        merged_entry["enabled"] = existing_entry["enabled"]

    updated_data = dict(existing_data)
    updated_data[hook_key] = merged_entry

    if not dry_run:
        dest_hooks.write_text(
            json.dumps(updated_data, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    json_status = "MERGED_PRESERVING_USER_HOOKS" if has_foreign_keys else "UPDATED_KEY"
    return script_status, json_status


def _install_shared_guard_script(
    target_dir: Path,
    templates_root: Path,
    dry_run: bool = False,
) -> str:
    """Copia los scripts compartidos (spec_backlog_guard.py y spec_stop_check.py) en .spec/hooks/."""
    return _copy_hook_scripts(
        templates_root / ".spec" / "hooks",
        target_dir / ".spec" / "hooks",
        ("spec_backlog_guard.py", "spec_stop_check.py"),
        dry_run=dry_run,
    )


def _is_managed_claude_entry(entry: Any, script_name: str) -> bool:
    if not isinstance(entry, dict):
        return False
    inner_hooks = entry.get("hooks")
    if not isinstance(inner_hooks, list):
        return False
    for item in inner_hooks:
        if isinstance(item, dict) and script_name in str(item.get("command", "")):
            return True
    return False


def _is_managed_claude_pre_tool_use_entry(entry: Any) -> bool:
    return _is_managed_claude_entry(entry, "spec_backlog_guard.py")


def _is_managed_claude_stop_entry(entry: Any) -> bool:
    return _is_managed_claude_entry(entry, "spec_stop_check.py")


def _install_claude_hooks(
    target_dir: Path,
    templates_root: Path,
    harnesses_root: Path,
    dry_run: bool = False,
) -> Tuple[str, str]:
    """Instala los hooks compartidos y fusiona PreToolUse y Stop en .claude/settings.json."""
    script_status = _install_shared_guard_script(target_dir, templates_root, dry_run=dry_run)

    src_hooks = harnesses_root / "claude" / "settings.hooks.json"
    dest_settings = target_dir / ".claude" / "settings.json"
    if not src_hooks.exists():
        return script_status, "MISSING_TEMPLATE"

    src_data = json.loads(src_hooks.read_text(encoding="utf-8"))
    managed_ptu = dict(src_data["hooks"]["PreToolUse"][0])
    managed_stop = dict(src_data["hooks"]["Stop"][0])

    if not dest_settings.exists():
        if not dry_run:
            dest_settings.parent.mkdir(parents=True, exist_ok=True)
            dest_settings.write_text(
                json.dumps(src_data, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
        return script_status, "CREATED"

    try:
        existing_data = json.loads(dest_settings.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return script_status, "SKIPPED_INVALID_JSON"

    if not isinstance(existing_data, dict):
        return script_status, "SKIPPED_INVALID_JSON"

    existing_hooks = existing_data.get("hooks")
    if existing_hooks is None:
        hooks_dict: Dict[str, Any] = {}
    elif isinstance(existing_hooks, dict):
        hooks_dict = dict(existing_hooks)
    else:
        return script_status, "SKIPPED_INVALID_JSON"

    existing_ptu = hooks_dict.get("PreToolUse")
    if existing_ptu is None:
        ptu_list: List[Any] = []
    elif isinstance(existing_ptu, list):
        ptu_list = list(existing_ptu)
    else:
        return script_status, "SKIPPED_INVALID_JSON"

    existing_stop = hooks_dict.get("Stop")
    if existing_stop is None:
        stop_list: List[Any] = []
    elif isinstance(existing_stop, list):
        stop_list = list(existing_stop)
    else:
        return script_status, "SKIPPED_INVALID_JSON"

    new_ptu, ptu_foreign = _merge_hook_entries(
        ptu_list, managed_ptu, _is_managed_claude_pre_tool_use_entry
    )
    new_stop, stop_foreign = _merge_hook_entries(
        stop_list, managed_stop, _is_managed_claude_stop_entry
    )
    has_foreign = (
        any(k != "hooks" for k in existing_data.keys())
        or any(k not in ("PreToolUse", "Stop") for k in hooks_dict.keys())
        or ptu_foreign
        or stop_foreign
    )

    hooks_dict["PreToolUse"] = new_ptu
    hooks_dict["Stop"] = new_stop
    updated_data = dict(existing_data)
    updated_data["hooks"] = hooks_dict

    if not dry_run:
        dest_settings.parent.mkdir(parents=True, exist_ok=True)
        dest_settings.write_text(
            json.dumps(updated_data, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    return script_status, "MERGED_PRESERVING_USER_HOOKS" if has_foreign else "UPDATED_KEY"


def _is_managed_cursor_pre_tool_use_entry(entry: Any) -> bool:
    if not isinstance(entry, dict):
        return False
    return "spec_backlog_guard.py" in str(entry.get("command", ""))


def _is_managed_cursor_stop_entry(entry: Any) -> bool:
    if not isinstance(entry, dict):
        return False
    return "spec_stop_check.py" in str(entry.get("command", ""))


def _install_cursor_hooks(
    target_dir: Path,
    templates_root: Path,
    harnesses_root: Path,
    dry_run: bool = False,
) -> Tuple[str, str]:
    """Instala los hooks compartidos y fusiona preToolUse y stop en .cursor/hooks.json."""
    script_status = _install_shared_guard_script(target_dir, templates_root, dry_run=dry_run)

    src_hooks = harnesses_root / "cursor" / "hooks.json"
    dest_hooks = target_dir / ".cursor" / "hooks.json"
    if not src_hooks.exists():
        return script_status, "MISSING_TEMPLATE"

    src_data = json.loads(src_hooks.read_text(encoding="utf-8"))
    managed_ptu = dict(src_data["hooks"]["preToolUse"][0])
    managed_stop = dict(src_data["hooks"]["stop"][0])

    if not dest_hooks.exists():
        if not dry_run:
            dest_hooks.parent.mkdir(parents=True, exist_ok=True)
            dest_hooks.write_text(
                json.dumps(src_data, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
        return script_status, "CREATED"

    try:
        existing_data = json.loads(dest_hooks.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return script_status, "SKIPPED_INVALID_JSON"

    if not isinstance(existing_data, dict):
        return script_status, "SKIPPED_INVALID_JSON"

    existing_hooks = existing_data.get("hooks")
    if existing_hooks is None:
        hooks_dict: Dict[str, Any] = {}
    elif isinstance(existing_hooks, dict):
        hooks_dict = dict(existing_hooks)
    else:
        return script_status, "SKIPPED_INVALID_JSON"

    existing_ptu = hooks_dict.get("preToolUse")
    if existing_ptu is None:
        ptu_list: List[Any] = []
    elif isinstance(existing_ptu, list):
        ptu_list = list(existing_ptu)
    else:
        return script_status, "SKIPPED_INVALID_JSON"

    existing_stop = hooks_dict.get("stop")
    if existing_stop is None:
        stop_list: List[Any] = []
    elif isinstance(existing_stop, list):
        stop_list = list(existing_stop)
    else:
        return script_status, "SKIPPED_INVALID_JSON"

    new_ptu, ptu_foreign = _merge_hook_entries(
        ptu_list, managed_ptu, _is_managed_cursor_pre_tool_use_entry
    )
    new_stop, stop_foreign = _merge_hook_entries(
        stop_list, managed_stop, _is_managed_cursor_stop_entry
    )
    has_foreign = (
        any(k not in ("version", "hooks") for k in existing_data.keys())
        or any(k not in ("preToolUse", "stop") for k in hooks_dict.keys())
        or ptu_foreign
        or stop_foreign
    )

    hooks_dict["preToolUse"] = new_ptu
    hooks_dict["stop"] = new_stop
    updated_data = dict(existing_data)
    updated_data.setdefault("version", 1)
    updated_data["hooks"] = hooks_dict

    if not dry_run:
        dest_hooks.parent.mkdir(parents=True, exist_ok=True)
        dest_hooks.write_text(
            json.dumps(updated_data, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    return script_status, "MERGED_PRESERVING_USER_HOOKS" if has_foreign else "UPDATED_KEY"


def _install_grok_hooks(
    target_dir: Path,
    templates_root: Path,
    harnesses_root: Path,
    dry_run: bool = False,
) -> Tuple[str, str]:
    """Instala el guardia compartido y el archivo dedicado .grok/hooks/backend-spec-backlog-guard.json."""
    script_status = _install_shared_guard_script(target_dir, templates_root, dry_run=dry_run)

    src_hooks = harnesses_root / "grok" / "hooks.json"
    dest_hooks = target_dir / ".grok" / "hooks" / "backend-spec-backlog-guard.json"
    if not src_hooks.exists():
        return script_status, "MISSING_TEMPLATE"

    src_data = json.loads(src_hooks.read_text(encoding="utf-8"))
    json_status = "UPDATED" if dest_hooks.exists() else "CREATED"

    if not dry_run:
        dest_hooks.parent.mkdir(parents=True, exist_ok=True)
        dest_hooks.write_text(
            json.dumps(src_data, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    return script_status, json_status


def _install_harness_skills(
    target_dir: Path,
    templates_root: Path,
    harnesses_root: Path,
    harness: str,
    dry_run: bool = False,
) -> List[str]:
    installed_items: List[str] = []
    skills_src = templates_root / ".spec" / "skills"
    if not skills_src.exists():
        return installed_items

    # 1. Resolver triggers y estrategias
    triggers = {
        "antigravity": "/grill-me",
        "claude": "/spec-grill",
        "cursor": "/spec-grill",
        "windsurf": "/spec-grill",
    }
    interview_trigger = triggers.get(harness, "/spec-grill")

    question_strategies = {
        "claude": "   - **Herramienta Interactiva (`AskUserQuestion`):** Presenta de 2 a 4 decisiones independientes por ronda con sus opciones ordenadas, colocando primero `(Recommended)` y resumiendo brevemente los trade-offs.",
        "cursor": "   - **Herramienta Interactiva (`AskQuestion`):** Presenta de 2 a 4 decisiones por tarjeta interactiva, anteponiendo la opción `(Recommended)` con una línea de justificación.",
        "windsurf": "   - **Pausa Estructurada en Chat (`A/B/C`):** Presenta de 2 a 4 preguntas con opciones `A) (Recomendado) ... / B) ... / C) ...` y **detén la ejecución** hasta que el usuario responda explícitamente antes de editar archivos.",
    }

    def _render_skill_text(raw_text: str) -> str:
        res = raw_text.replace("{{HARNESS_INTERVIEW_TRIGGER}}", interview_trigger)
        strat = question_strategies.get(harness, "   - Realiza preguntas concisas de opción múltiple con opción recomendada.")
        res = res.replace("{{HARNESS_QUESTION_STRATEGY}}", strat)
        return res

    dest_map = {
        "antigravity": (target_dir / ".agents" / "skills", ".agents/skills"),
        "cursor": (target_dir / ".cursor" / "skills", ".cursor/skills"),
        "claude": (target_dir / ".claude" / "skills", ".claude/skills"),
        "windsurf": (target_dir / ".windsurf" / "skills", ".windsurf/skills"),
    }

    if harness not in dest_map or harness not in HARNESS_SKILLS:
        return installed_items

    skills_dest, rel_prefix = dest_map[harness]
    for sk in HARNESS_SKILLS[harness]:
        src_file = skills_src / sk / "SKILL.md"
        if src_file.exists():
            dest_file = skills_dest / sk / "SKILL.md"
            if not dry_run:
                dest_file.parent.mkdir(parents=True, exist_ok=True)
                dest_file.write_text(_render_skill_text(src_file.read_text(encoding="utf-8")), encoding="utf-8")
            installed_items.append(f"{rel_prefix}/{sk}/SKILL.md")

    return installed_items


def _migrate_legacy_antigravity_paths(
    target_dir: Path, managed_skills: Tuple[str, ...], dry_run: bool = False
) -> List[str]:
    """Elimina artefactos gestionados legados en .gemini/ tras migrar a .agents/, preservando archivos ajenos."""
    logs: List[str] = []
    prefix = "[DRY-RUN] " if dry_run else ""
    gemini_dir = target_dir / ".gemini"
    legacy_rules_dir = gemini_dir / "rules"
    legacy_rule = legacy_rules_dir / "backend-spec.md"
    new_rule = target_dir / ".agents" / "rules" / "backend-spec.md"
    legacy_skills_dir = gemini_dir / "skills"
    legacy_hooks_dir = gemini_dir / "hooks"
    managed_hook_scripts = ("spec_backlog_guard.py", "spec_stop_check.py")
    legacy_hooks_json = gemini_dir / "hooks.json"
    managed_hook_key = "backend-spec-backlog-guard"

    def _is_managed_only_hooks_json(path: Path) -> bool:
        if not path.is_file():
            return False
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return False
        return isinstance(data, dict) and list(data.keys()) == [managed_hook_key]

    if legacy_rule.is_file():
        if not new_rule.exists() and not dry_run:
            new_rule.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(legacy_rule, new_rule)
            logs.append(
                "[OK] Migrado adaptador Antigravity legado: "
                ".gemini/rules/backend-spec.md -> .agents/rules/backend-spec.md"
            )
        if dry_run:
            logs.append(
                f"[OK] {prefix}Eliminaría regla legada: .gemini/rules/backend-spec.md"
            )
        else:
            legacy_rule.unlink()
            logs.append("[OK] Eliminada regla legada: .gemini/rules/backend-spec.md")

    for sk in managed_skills:
        legacy_sk_dir = legacy_skills_dir / sk
        if legacy_sk_dir.exists() and legacy_sk_dir.is_dir():
            rel = f".gemini/skills/{sk}"
            if dry_run:
                logs.append(f"[OK] {prefix}Eliminaría skill legada: {rel}")
            else:
                shutil.rmtree(legacy_sk_dir)
                logs.append(f"[OK] Eliminada skill legada: {rel}")

    for hook_name in managed_hook_scripts:
        legacy_hook_script = legacy_hooks_dir / hook_name
        if legacy_hook_script.is_file():
            rel_hook = f".gemini/hooks/{hook_name}"
            if dry_run:
                logs.append(f"[OK] {prefix}Eliminaría hook legado: {rel_hook}")
            else:
                legacy_hook_script.unlink()
                logs.append(f"[OK] Eliminado hook legado: {rel_hook}")

    remove_legacy_hooks_json = _is_managed_only_hooks_json(legacy_hooks_json)
    if remove_legacy_hooks_json:
        if dry_run:
            logs.append(
                f"[OK] {prefix}Eliminaría configuración de hooks legada: .gemini/hooks.json"
            )
        else:
            legacy_hooks_json.unlink()
            logs.append("[OK] Eliminada configuración de hooks legada: .gemini/hooks.json")

    for dir_path in (legacy_rules_dir, legacy_skills_dir, legacy_hooks_dir, gemini_dir):
        if not dir_path.exists() or not dir_path.is_dir():
            continue
        rel_dir = dir_path.relative_to(target_dir).as_posix()
        if dry_run:
            entries = list(dir_path.iterdir())
            if dir_path == legacy_rules_dir:
                remaining = [e for e in entries if e.name != "backend-spec.md"]
            elif dir_path == legacy_skills_dir:
                remaining = [e for e in entries if e.name not in managed_skills]
            elif dir_path == legacy_hooks_dir:
                remaining = [e for e in entries if e.name not in managed_hook_scripts]
            else:
                remaining = []
                for e in entries:
                    if e == legacy_rules_dir and e.is_dir():
                        if any(sub.name != "backend-spec.md" for sub in e.iterdir()):
                            remaining.append(e)
                    elif e == legacy_skills_dir and e.is_dir():
                        if any(sub.name not in managed_skills for sub in e.iterdir()):
                            remaining.append(e)
                    elif e == legacy_hooks_dir and e.is_dir():
                        if any(sub.name not in managed_hook_scripts for sub in e.iterdir()):
                            remaining.append(e)
                    elif e == legacy_hooks_json and remove_legacy_hooks_json:
                        continue
                    else:
                        remaining.append(e)
            if not remaining:
                logs.append(f"[OK] {prefix}Podaría directorio legado vacío: {rel_dir}")
        else:
            try:
                if not any(dir_path.iterdir()):
                    dir_path.rmdir()
                    logs.append(f"[OK] Podado directorio legado vacío: {rel_dir}")
            except OSError:
                pass

    return logs


def _migrate_legacy_docs_and_config(
    target_dir: Path, templates_root: Path, dry_run: bool = False
) -> Dict[str, List[str]]:
    summary = {
        "cleaned_templates": [],
        "created_docs": [],
        "updated_index": [],
    }

    docs_dir = target_dir / "docs"
    tech_dir = docs_dir / "technical"
    func_dir = docs_dir / "functional"
    backlog_dir = docs_dir / "backlog"

    # 1. Limpieza de _template_*.md legados que estaban en docs/
    legacy_files = [
        tech_dir / "_template_database.md",
        tech_dir / "_template_components.md",
        tech_dir / "_template_tech_stack.md",
        tech_dir / "_template_deployment.md",
        tech_dir / "_template_test_spec.md",
        func_dir / "ocl-guidelines.md",
        func_dir / "use-cases" / "_template.md",
    ]
    for lf in legacy_files:
        if lf.exists():
            summary["cleaned_templates"].append(lf.name)
            if not dry_run:
                try:
                    lf.unlink()
                except Exception:
                    pass

    # 2. Creación no-destructiva de nuevos pilares en docs/
    clean_docs_src = templates_root / ".spec" / "docs"
    config_file = target_dir / ".spec" / "config.yaml"
    cfg_text = config_file.read_text(encoding="utf-8") if config_file.exists() else ""

    proj_name = target_dir.name
    ver_match = re.search(r'current_version:\s*["\']?([^"\'\r\n]+)["\']?', cfg_text)
    cur_ver = ver_match.group(1).strip() if ver_match else "0.1.0"
    rt_match = re.search(r'runtime_name:\s*["\']?([^"\'\r\n]+)["\']?', cfg_text)
    rt_name = rt_match.group(1).strip() if rt_match else "Backend"

    placeholders = {
        "PROJECT_NAME": proj_name,
        "CURRENT_VERSION": cur_ver,
        "MILESTONE_VERSION": f"v{cur_ver}",
        "RUNTIME_NAME": rt_name,
        "MANIFEST_FILE": "package.json",
        "SRC_EXT": ".ts",
        "VERSIONING_SCHEME": "semver",
        "VERSIONING_SCHEME_LABEL": "SemVer 2.0.0",
        "TODAY": datetime.date.today().isoformat(),
    }

    # Verificar docs/technical/api-contracts.md
    target_api_contracts = tech_dir / "api-contracts.md"
    src_api_contracts = clean_docs_src / "technical" / "api-contracts.md"
    if src_api_contracts.exists() and not target_api_contracts.exists():
        raw_text = src_api_contracts.read_text(encoding="utf-8")
        rendered = raw_text
        for k, v in placeholders.items():
            rendered = rendered.replace(f"{{{{{k}}}}}", v)
        summary["created_docs"].append("docs/technical/api-contracts.md")
        if not dry_run:
            tech_dir.mkdir(parents=True, exist_ok=True)
            target_api_contracts.write_text(rendered, encoding="utf-8")

    # Inyectar api-contracts.md en docs/technical/index.md si no está
    tech_index = tech_dir / "index.md"
    if tech_index.exists():
        idx_content = tech_index.read_text(encoding="utf-8")
        if "api-contracts.md" not in idx_content:
            row_insert = (
                "| **Contratos API, Eventos y RNFs** | [api-contracts.md](./api-contracts.md) | "
                "Endpoints HTTP/gRPC, catálogo de eventos asíncronos, idempotencia, concurrencia, seguridad RBAC y SLAs. |\n"
            )
            table_header_match = re.search(r"\|\s*Artefacto\s*\|\s*Archivo\s*\|[^\n]*\n\|[ :|-]+\|\n", idx_content)
            if table_header_match:
                end_pos = table_header_match.end()
                idx_content = idx_content[:end_pos] + row_insert + idx_content[end_pos:]
                summary["updated_index"].append("docs/technical/index.md")
                if not dry_run:
                    tech_index.write_text(idx_content, encoding="utf-8")

    # Verificar docs/backlog/audit-proposals.md
    target_audit_file = backlog_dir / "audit-proposals.md"
    src_audit_file = clean_docs_src / "backlog" / "audit-proposals.md"
    if src_audit_file.exists() and not target_audit_file.exists():
        raw_text = src_audit_file.read_text(encoding="utf-8")
        rendered = raw_text
        for k, v in placeholders.items():
            rendered = rendered.replace(f"{{{{{k}}}}}", v)
        summary["created_docs"].append("docs/backlog/audit-proposals.md")
        if not dry_run:
            backlog_dir.mkdir(parents=True, exist_ok=True)
            target_audit_file.write_text(rendered, encoding="utf-8")

    # Inyectar audit-proposals.md en docs/backlog/index.md si no está
    backlog_index = backlog_dir / "index.md"
    if backlog_index.exists():
        b_idx_content = backlog_index.read_text(encoding="utf-8")
        if "audit-proposals.md" not in b_idx_content:
            audit_row = "| [audit-proposals.md](./audit-proposals.md) | **Auditoría y Mejoras:** Buzón de deuda técnica, discrepancias (*doc drift*) y hallazgos Brownfield en espera de promoción. |\n"
            m_pend = re.search(r"\|\s*\[pending\.md\][^\n]+\n", b_idx_content)
            if m_pend:
                ins_pos = m_pend.end()
                b_idx_content = b_idx_content[:ins_pos] + audit_row + b_idx_content[ins_pos:]
                summary["updated_index"].append("docs/backlog/index.md")
                if not dry_run:
                    backlog_index.write_text(b_idx_content, encoding="utf-8")

    # Inyectar sección PENDING_DOMAINS en docs/functional/index.md si no está
    func_index = func_dir / "index.md"
    if func_index.exists():
        f_idx_content = func_index.read_text(encoding="utf-8")
        if "SYNC:PENDING_DOMAINS:START" not in f_idx_content:
            pending_sec = (
                "\n\n---\n\n## Módulos Legados Detectados (Modo Progresivo — Pendientes de Levantamiento As-Is)\n\n"
                "<!-- SYNC:PENDING_DOMAINS:START -->\n_Sin dominios legados pendientes de levantamiento._\n<!-- SYNC:PENDING_DOMAINS:END -->\n"
            )
            m_conv = re.search(r"\n---\s*\n##\s+Convenciones", f_idx_content)
            if m_conv:
                pos = m_conv.start()
                f_idx_content = f_idx_content[:pos] + pending_sec + f_idx_content[pos:]
            else:
                f_idx_content = f_idx_content.rstrip() + pending_sec
            summary["updated_index"].append("docs/functional/index.md")
            if not dry_run:
                func_index.write_text(f_idx_content, encoding="utf-8")

    return summary


def _migrate_config_yaml(
    target_dir: Path, installed_harnesses: List[str], dry_run: bool = False
):
    config_file = target_dir / ".spec" / "config.yaml"
    if not config_file.exists():
        return

    content = config_file.read_text(encoding="utf-8")

    # 1. Asegurar version actualizada del framework
    content = re.sub(
        r'^version:\s*["\']?[^"\'\r\n]+["\']?',
        f'version: "{__version__}"',
        content,
        flags=re.MULTILINE,
    )

    # 2. Asegurar paths.templates
    if "templates:" not in content:
        content = re.sub(
            r"(paths:\s*(?:\r?\n\s+[A-Za-z0-9_-]+:\s*[^\r\n]+)+)",
            r'\1\n  templates: ".spec/templates"',
            content,
            count=1,
        )

    # 3. Guardar lista de harnesses
    harnesses_yaml = "harnesses:\n" + "\n".join(f"  - {h}" for h in installed_harnesses)
    if "harnesses:" in content:
        content = re.sub(
            r"harnesses:\s*(?:\r?\n\s*-\s*[^\r\n]+)+",
            harnesses_yaml,
            content,
            count=1,
        )
    else:
        content = content.rstrip() + f"\n\n{harnesses_yaml}\n"

    # 4. Asegurar campos de ecosistema si faltaban (de v0.x)
    if "ecosystem:" not in content:
        detection = detect_ecosystem(target_dir)
        sig = detection.get("detected")
        if sig:
            extra = (
                f'ecosystem: "{sig["ecosystem"]}"\n'
                f'runtime_name: "{sig["name"]}"\n'
                f'src_ext: "{sig["src_ext"]}"\n'
                f'src_dir: "{sig["src_dir"]}"\n'
                f'test_pattern: "{sig["test_pattern"]}"'
            )
            content = re.sub(
                r'(project_name:\s*["\']?[^"\'\r\n]+["\']?)',
                r"\1\n" + extra,
                content,
                count=1,
            )

    if not dry_run:
        config_file.write_text(content, encoding="utf-8")


def _update_version_file_block(raw: str, version_file: str, fmt: str, field: str) -> str:
    block_pat = re.compile(
        r"(^version_file:\s*\r?\n)((?:[ \t]+[^\r\n]*\r?\n?)*)",
        re.MULTILINE,
    )
    m = block_pat.search(raw)
    if not m:
        return (
            raw.rstrip()
            + "\n\nversion_file:\n"
            + f'  path: "{version_file}"\n'
            + f'  format: "{fmt}"\n'
            + f'  field: "{field}"\n'
        )
    block_body = m.group(2)
    replacements = {"path": version_file, "format": fmt, "field": field}
    for key, val in replacements.items():
        key_pat = re.compile(
            rf"^([ \t]+{re.escape(key)}:\s*)([\"']?[^\"'\r\n#]+[\"']?)([ \t]*(?:#.*)?)$",
            re.MULTILINE,
        )
        block_body = key_pat.sub(
            lambda km, v=val: f'{km.group(1)}"{v}"{km.group(3)}',
            block_body,
            count=1,
        )
    return raw[: m.start(2)] + block_body + raw[m.end(2) :]


def _refresh_detected_stack(target_dir: Path, dry_run: bool = False) -> Optional[str]:
    """Re-detecta el manifiesto del repositorio y sincroniza .spec/config.yaml y tech-stack.md."""
    detection = detect_ecosystem(target_dir)
    sig = detection.get("detected")
    if not sig:
        return None

    ver_path = detection.get("version_path")
    detected_ver = (
        extract_version(ver_path, sig["format"]) if ver_path and Path(ver_path).is_file() else None
    )

    config_file = target_dir / ".spec" / "config.yaml"
    cfg_text = config_file.read_text(encoding="utf-8") if config_file.exists() else ""
    scheme_m = re.search(r'^versioning_scheme:\s*["\']?([^"\'\r\n]+)["\']?', cfg_text, re.MULTILINE)
    ver_m = re.search(r'^current_version:\s*["\']?([^"\'\r\n]+)["\']?', cfg_text, re.MULTILINE)
    scheme = scheme_m.group(1).strip() if scheme_m else "semver"
    cfg_ver = ver_m.group(1).strip() if ver_m else "0.1.0"
    effective_ver = detected_ver or cfg_ver

    tech_info = _scan_manifest_tech(target_dir, sig["manifest"])

    if not dry_run:
        if config_file.exists():
            raw = cfg_text
            top_updates = {
                "ecosystem": sig["ecosystem"],
                "runtime_name": sig["name"],
                "src_ext": sig["src_ext"],
                "src_dir": sig["src_dir"],
                "test_pattern": sig["test_pattern"],
            }
            for k, v in top_updates.items():
                pat = re.compile(rf'^({re.escape(k)}:\s*)["\']?[^"\'\r\n]+["\']?', re.MULTILINE)
                if pat.search(raw):
                    raw = pat.sub(lambda m, val=v: f'{m.group(1)}"{val}"', raw, count=1)

            raw = _update_version_file_block(
                raw, sig["version_file"], sig["format"], sig["field"]
            )

            if detected_ver and (cfg_ver == "0.1.0" or detected_ver != cfg_ver):
                next_ms = compute_next_milestone(detected_ver, scheme)
                raw = re.sub(
                    r'^current_version:\s*["\']?[^"\'\r\n]+["\']?',
                    f'current_version: "{detected_ver}"',
                    raw,
                    count=1,
                    flags=re.MULTILINE,
                )
                raw = re.sub(
                    r'^current_milestone:\s*["\']?[^"\'\r\n]+["\']?',
                    f'current_milestone: "{next_ms}"',
                    raw,
                    count=1,
                    flags=re.MULTILINE,
                )
            config_file.write_text(raw, encoding="utf-8")

        _update_tech_stack_sync(
            target_dir / "docs",
            sig,
            tech_info,
            effective_ver,
            testing_reason=f"Detectado en manifiesto ({tech_info['testing']})",
            source_cmd="spec update --refresh-stack",
        )

    return f"{sig['name']} ({sig['manifest']} / v{effective_ver} / {tech_info['framework']})"


def run_update(
    target_dir: Path,
    harness: Optional[str] = None,
    dry_run: bool = False,
    refresh_stack: bool = False,
    ci: Optional[str] = None,
) -> bool:
    target_dir = Path(target_dir).resolve()
    spec_dir = target_dir / ".spec"
    docs_dir = target_dir / "docs"

    if not spec_dir.exists() and not docs_dir.exists():
        print(
            f"[ERROR] {target_dir} no parece ser un proyecto backend-spec (no tiene .spec/ ni docs/)."
        )
        print("[INFO] Ejecuta 'backend-spec init' para inicializarlo por primera vez.")
        return False

    prefix = "[DRY-RUN] " if dry_run else ""
    print(f"\n[INFO] {prefix}Actualizando framework backend-spec a v{__version__} en: {target_dir}")

    templates_root = locate_framework_asset("templates")
    harnesses_root = locate_framework_asset("harnesses")

    if not templates_root or not harnesses_root:
        raise RuntimeError("No se encontraron los recursos base de backend-spec.")

    # 1. Determinar harnesses a actualizar
    installed_harnesses = _detect_installed_harnesses(target_dir)
    if harness:
        if harness == "all":
            for h in HARNESS_NAMES:
                if h not in installed_harnesses:
                    installed_harnesses.append(h)
        elif harness in HARNESS_NAMES:
            if harness not in installed_harnesses:
                installed_harnesses.append(harness)

    if not installed_harnesses:
        installed_harnesses = ["antigravity"]

    # 2. Refrescar Blueprints en .spec/templates/
    blueprints_src = templates_root / ".spec" / "templates"
    blueprints_dest = spec_dir / "templates"
    updated_bp_count = 0
    if blueprints_src.exists():
        if not dry_run:
            blueprints_dest.mkdir(parents=True, exist_ok=True)
        for bp in blueprints_src.glob("*.md"):
            dest_bp = blueprints_dest / bp.name
            if not dry_run:
                shutil.copy2(bp, dest_bp)
            updated_bp_count += 1
        print(f"[OK] {prefix}Blueprints actualizados en .spec/templates/ ({updated_bp_count} archivos)")

    # 3. Migración estructural limpia en docs/
    doc_mig = _migrate_legacy_docs_and_config(target_dir, templates_root, dry_run=dry_run)
    if doc_mig["cleaned_templates"]:
        print(
            f"[OK] {prefix}Limpiadas {len(doc_mig['cleaned_templates'])} plantillas legadas que residían en docs/: "
            f"{', '.join(doc_mig['cleaned_templates'])}"
        )
    if doc_mig["created_docs"]:
        print(f"[OK] {prefix}Creado pilar técnico/backlog faltante: {', '.join(doc_mig['created_docs'])}")
    if doc_mig["updated_index"]:
        print(f"[OK] {prefix}Actualizados índices de navegación: {', '.join(doc_mig['updated_index'])}")

    # 4. Migrar .spec/config.yaml
    _migrate_config_yaml(target_dir, installed_harnesses, dry_run=dry_run)
    print(f"[OK] {prefix}Configuración .spec/config.yaml actualizada con versión {__version__} y harnesses")

    if refresh_stack:
        refreshed = _refresh_detected_stack(target_dir, dry_run=dry_run)
        if refreshed:
            print(f"[OK] {prefix}Stack re-detectado desde manifiesto: {refreshed}")
        else:
            print(f"[WARN] {prefix}No se detectó manifiesto de ecosistema para --refresh-stack.")

    # 5. Actualizar Harnesses preservando reglas del usuario e instalando skills
    for h in installed_harnesses:
        if h == "antigravity":
            legacy_rule = target_dir / ".gemini" / "rules" / "backend-spec.md"
            dest_rule = target_dir / ".agents" / "rules" / "backend-spec.md"
            if legacy_rule.is_file() and not dest_rule.exists():
                if not dry_run:
                    dest_rule.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(legacy_rule, dest_rule)
                    print(
                        "[OK] Migrado adaptador Antigravity legado: "
                        ".gemini/rules/backend-spec.md -> .agents/rules/backend-spec.md"
                    )
                else:
                    print(
                        f"[OK] {prefix}Migraría adaptador Antigravity legado: "
                        ".gemini/rules/backend-spec.md -> .agents/rules/backend-spec.md"
                    )

            src_rule = harnesses_root / "antigravity" / "rules" / "backend-spec.md"
            res = _update_managed_markdown(dest_rule, src_rule, dry_run=dry_run)
            print(f"[OK] {prefix}Adaptador Antigravity (.agents/rules/backend-spec.md): {res}")

            skills_inst = _install_harness_skills(target_dir, templates_root, harnesses_root, h, dry_run=dry_run)
            if skills_inst:
                print(f"[OK] {prefix}Skills Antigravity instaladas: {', '.join(skills_inst)}")

            script_status, json_status = _install_antigravity_hooks(
                target_dir, templates_root, harnesses_root, dry_run=dry_run
            )
            if script_status in ("CREATED", "UPDATED"):
                print(
                    f"[OK] {prefix}Hooks Antigravity (.agents/hooks/spec_backlog_guard.py y spec_stop_check.py): {script_status}"
                )
            if json_status == "SKIPPED_INVALID_JSON":
                print(
                    f"[WARN] {prefix}.agents/hooks.json contiene JSON invalido o no es un objeto; "
                    "omitido sin sobrescribir."
                )
            elif json_status in ("CREATED", "UPDATED_KEY", "MERGED_PRESERVING_USER_HOOKS"):
                print(
                    f"[OK] {prefix}Configuracion de hooks Antigravity (.agents/hooks.json): {json_status}"
                )

            mig_logs = _migrate_legacy_antigravity_paths(
                target_dir, HARNESS_SKILLS["antigravity"], dry_run=dry_run
            )
            for log_msg in mig_logs:
                print(log_msg)

        elif h == "cursor":
            dest_rule = target_dir / ".cursor" / "rules" / "backend-spec.mdc"
            src_rule = harnesses_root / "cursor" / "rules" / "backend-spec.mdc"
            res = _update_managed_markdown(dest_rule, src_rule, dry_run=dry_run)
            print(f"[OK] {prefix}Adaptador Cursor (.cursor/rules/backend-spec.mdc): {res}")

            cmd_src = templates_root / ".cursor" / "commands"
            cmd_dest = target_dir / ".cursor" / "commands"
            if cmd_src.exists():
                if not dry_run:
                    cmd_dest.mkdir(parents=True, exist_ok=True)
                for f in cmd_src.glob("*.md"):
                    if not dry_run:
                        shutil.copy2(f, cmd_dest / f.name)
                print(f"[OK] {prefix}Comandos de Cursor actualizados en .cursor/commands/")

            skills_inst = _install_harness_skills(target_dir, templates_root, harnesses_root, h, dry_run=dry_run)
            if skills_inst:
                print(f"[OK] {prefix}Skills Cursor instaladas: {', '.join(skills_inst)}")

            script_status, json_status = _install_cursor_hooks(
                target_dir, templates_root, harnesses_root, dry_run=dry_run
            )
            if script_status in ("CREATED", "UPDATED"):
                print(
                    f"[OK] {prefix}Hooks compartidos (.spec/hooks/spec_backlog_guard.py y spec_stop_check.py): {script_status}"
                )
            if json_status == "SKIPPED_INVALID_JSON":
                print(
                    f"[WARN] {prefix}.cursor/hooks.json contiene JSON invalido o estructura no compatible; "
                    "omitido sin sobrescribir."
                )
            elif json_status in ("CREATED", "UPDATED_KEY", "MERGED_PRESERVING_USER_HOOKS"):
                print(
                    f"[OK] {prefix}Configuracion de hooks Cursor (.cursor/hooks.json): {json_status}"
                )

        elif h == "claude":
            dest_rule = target_dir / "CLAUDE.md"
            src_rule = harnesses_root / "claude" / "CLAUDE.md"
            res = _update_managed_markdown(dest_rule, src_rule, dry_run=dry_run)
            print(f"[OK] {prefix}Adaptador Claude Code (CLAUDE.md): {res}")

            cmd_src = templates_root / ".claude" / "commands"
            cmd_dest = target_dir / ".claude" / "commands"
            if cmd_src.exists():
                if not dry_run:
                    cmd_dest.mkdir(parents=True, exist_ok=True)
                for f in cmd_src.glob("*.md"):
                    if not dry_run:
                        shutil.copy2(f, cmd_dest / f.name)
                print(f"[OK] {prefix}Comandos de Claude Code actualizados en .claude/commands/")

            skills_inst = _install_harness_skills(target_dir, templates_root, harnesses_root, h, dry_run=dry_run)
            if skills_inst:
                print(f"[OK] {prefix}Skills Claude Code instaladas: {', '.join(skills_inst)}")

            script_status, json_status = _install_claude_hooks(
                target_dir, templates_root, harnesses_root, dry_run=dry_run
            )
            if script_status in ("CREATED", "UPDATED"):
                print(
                    f"[OK] {prefix}Hooks compartidos (.spec/hooks/spec_backlog_guard.py y spec_stop_check.py): {script_status}"
                )
            if json_status == "SKIPPED_INVALID_JSON":
                print(
                    f"[WARN] {prefix}.claude/settings.json contiene JSON invalido o estructura no compatible; "
                    "omitido sin sobrescribir."
                )
            elif json_status in ("CREATED", "UPDATED_KEY", "MERGED_PRESERVING_USER_HOOKS"):
                print(
                    f"[OK] {prefix}Configuracion de hooks Claude Code (.claude/settings.json): {json_status}"
                )

        elif h == "grok":
            script_status, json_status = _install_grok_hooks(
                target_dir, templates_root, harnesses_root, dry_run=dry_run
            )
            if script_status in ("CREATED", "UPDATED"):
                print(
                    f"[OK] {prefix}Hooks compartidos (.spec/hooks/spec_backlog_guard.py y spec_stop_check.py): {script_status}"
                )
            if json_status in ("CREATED", "UPDATED"):
                print(
                    f"[OK] {prefix}Configuracion de hooks Grok Build "
                    f"(.grok/hooks/backend-spec-backlog-guard.json): {json_status}"
                )
                print(
                    f"[INFO] {prefix}En Grok Build ejecuta '/hooks-trust' para confiar en el hook instalado."
                )

        elif h == "windsurf":
            dest_rule = target_dir / ".windsurfrules"
            src_rule = harnesses_root / "windsurf" / ".windsurfrules"
            res = _update_managed_markdown(dest_rule, src_rule, dry_run=dry_run)
            print(f"[OK] {prefix}Adaptador Windsurf (.windsurfrules): {res}")

            wf_src = templates_root / ".windsurf" / "workflows"
            wf_dest = target_dir / ".windsurf" / "workflows"
            if wf_src.exists():
                if not dry_run:
                    wf_dest.mkdir(parents=True, exist_ok=True)
                for f in wf_src.glob("*.md"):
                    if not dry_run:
                        shutil.copy2(f, wf_dest / f.name)
                print(f"[OK] {prefix}Workflows de Windsurf actualizados en .windsurf/workflows/")

            skills_inst = _install_harness_skills(target_dir, templates_root, harnesses_root, h, dry_run=dry_run)
            if skills_inst:
                print(f"[OK] {prefix}Skills Windsurf instaladas: {', '.join(skills_inst)}")

    # 6. Fusión aditiva en .graphifyignore
    graphify_src = templates_root / ".graphifyignore"
    graphify_dest = target_dir / ".graphifyignore"
    if graphify_src.exists():
        added = _merge_graphifyignore(graphify_dest, graphify_src, dry_run=dry_run)
        if added > 0:
            print(f"[OK] {prefix}.graphifyignore actualizado (+{added} patrones nuevos fusionados)")
        else:
            print(f"[OK] {prefix}.graphifyignore al día (cero duplicados)")

    # 7. Actualización del hook pre-commit
    hook_src = templates_root / ".githooks" / "pre-commit"
    if hook_src.exists():
        hook_res = _update_pre_commit_hook(target_dir, hook_src, dry_run=dry_run)
        if hook_res != "NO_GIT":
            print(f"[OK] {prefix}Git hook .git/hooks/pre-commit: {hook_res}")

    # 7b. Actualización / instalación opt-in de guardrail GitHub Actions
    ci_res = _update_github_ci_workflow(
        target_dir, templates_root, ci=ci, force=False, dry_run=dry_run
    )
    if ci_res in ("CREATED", "UPDATED"):
        print(f"[OK] {prefix}Workflow CI .github/workflows/backend-spec-check.yml: {ci_res}")
    elif ci_res == "SKIPPED_CUSTOM":
        print(
            f"[INFO] {prefix}.github/workflows/backend-spec-check.yml personalizado detectado "
            "(conservado sin sobrescribir)"
        )

    # 8. Sincronizar y validar si no es dry-run
    if not dry_run:
        print("\n[INFO] Verificando integridad tras la actualización...")
        run_sync_index(target_dir)
        check_ok = run_check(target_dir)
        if check_ok:
            print("[OK] Proyecto actualizado exitosamente y verificado al 100%.\n")
        else:
            print("[WARN] Actualización completada con advertencias en la verificación.\n")
        return check_ok
    else:
        print(f"\n[OK] {prefix}Previsualización completada (cero archivos modificados en disco).\n")
        return True
