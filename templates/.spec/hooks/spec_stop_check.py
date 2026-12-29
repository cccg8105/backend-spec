#!/usr/bin/env python3
"""Hook Stop agnostico de harness para validar integridad con backend-spec check al cerrar el turno."""

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

for _stream in (sys.stdin, sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

VALID_FORMATS = ("antigravity", "claude", "cursor", "grok")
DISABLED_VALUES = ("false", "off", "no", "0")
MAX_SUMMARY_CHARS = 1200
CHECK_TIMEOUT_SECONDS = 12


def _parse_format(argv: List[str]) -> str:
    """Parsea --format sin salir nunca con codigo 2 ante flags desconocidos o invalidos."""
    fmt = "antigravity"
    idx = 0
    while idx < len(argv):
        token = argv[idx]
        if token == "--format":
            if idx + 1 < len(argv):
                candidate = argv[idx + 1].strip().lower()
                if candidate in VALID_FORMATS:
                    fmt = candidate
                idx += 2
                continue
        elif token.startswith("--format="):
            candidate = token.split("=", 1)[1].strip().lower()
            if candidate in VALID_FORMATS:
                fmt = candidate
        idx += 1
    return fmt


def _emit_allow() -> int:
    print("{}")
    return 0


def _is_loop_guarded(fmt: str, event: Dict[str, Any]) -> bool:
    if fmt == "antigravity":
        if event.get("continuationActive") is True:
            return True
        if event.get("terminationReason") not in (None, "", "NO_TOOL_CALL"):
            return True
        return False

    if fmt in ("claude", "grok"):
        return event.get("stop_hook_active") is True or event.get("continuationActive") is True

    if fmt == "cursor":
        status = str(event.get("status") or "").lower()
        if status in ("aborted", "error"):
            return True
        if event.get("stop_hook_active") is True:
            return True
        raw_loop = event.get("loop_count")
        try:
            loop_count = int(raw_loop) if raw_loop is not None and not isinstance(raw_loop, bool) else (
                1 if raw_loop is True else 0
            )
        except (ValueError, TypeError):
            loop_count = 0
        if loop_count >= 1:
            return True
        return False

    return False


def _resolve_project_root(event: Dict[str, Any]) -> Optional[Path]:
    candidates: List[Path] = []
    cwd_val = event.get("cwd")
    if isinstance(cwd_val, str) and cwd_val.strip():
        candidates.append(Path(cwd_val.strip()))

    ws_paths = event.get("workspacePaths")
    if isinstance(ws_paths, list) and ws_paths:
        first_ws = ws_paths[0]
        if isinstance(first_ws, str) and first_ws.strip():
            candidates.append(Path(first_ws.strip()))

    claude_dir = os.environ.get("CLAUDE_PROJECT_DIR")
    if isinstance(claude_dir, str) and claude_dir.strip():
        candidates.append(Path(claude_dir.strip()))

    candidates.append(Path(os.getcwd()))

    seen = set()
    for base in candidates:
        try:
            resolved_base = base.resolve()
        except OSError:
            continue
        for current in (resolved_base, *resolved_base.parents):
            if current in seen:
                continue
            seen.add(current)
            if (current / ".spec" / "config.yaml").is_file():
                return current
    return None


def _is_stop_check_enabled(config_path: Path) -> bool:
    try:
        text = config_path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False

    in_hooks = False
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(line) - len(line.lstrip(" \t"))
        if indent == 0:
            in_hooks = bool(re.match(r"^hooks\s*:\s*(?:#.*)?$", stripped))
            continue
        if in_hooks:
            match = re.match(r"^stop_check_enabled\s*:\s*([^#\r\n]+)", stripped)
            if match:
                raw_val = match.group(1).strip().strip('"').strip("'").lower()
                return raw_val not in DISABLED_VALUES
    return True


def _resolve_cli_command(project_root: Path) -> Optional[List[str]]:
    for bin_name in ("backend-spec", "spec"):
        bin_path = shutil.which(bin_name)
        if bin_path:
            return [bin_path, "check", "--dir", str(project_root)]

    local_main = project_root / "cli" / "main.py"
    if local_main.is_file():
        return [
            sys.executable,
            "-B",
            str(local_main),
            "check",
            "--dir",
            str(project_root),
        ]
    return None


def _build_summary(stdout: str, stderr: str) -> str:
    parts = []
    if stdout and stdout.strip():
        parts.append(stdout.strip())
    if stderr and stderr.strip():
        parts.append(stderr.strip())
    combined = "\n".join(parts).strip()
    if not combined:
        combined = "Validacion fallida sin salida detallada."
    header = "backend-spec check fallo al cerrar el turno. Corrige los errores detectados antes de finalizar:\n"
    budget = MAX_SUMMARY_CHARS - len(header)
    if len(combined) > budget:
        combined = "...\n" + combined[-(budget - 4) :]
    return header + combined


def _format_failure(fmt: str, summary: str) -> Tuple[int, Optional[Dict[str, Any]], str]:
    if fmt == "claude":
        return 0, {"decision": "block", "reason": summary}, ""
    if fmt == "cursor":
        return 0, {"followup_message": summary}, ""
    if fmt == "grok":
        return 2, None, summary
    # Default: antigravity
    return 0, {"decision": "continue", "reason": summary}, ""


def main() -> int:
    fmt = _parse_format(sys.argv[1:])
    try:
        raw_input = sys.stdin.read()
        if not raw_input or not raw_input.strip():
            return _emit_allow()

        event = json.loads(raw_input)
        if not isinstance(event, dict):
            return _emit_allow()

        if _is_loop_guarded(fmt, event):
            return _emit_allow()

        project_root = _resolve_project_root(event)
        if project_root is None:
            return _emit_allow()

        config_path = project_root / ".spec" / "config.yaml"
        if not config_path.is_file() or not _is_stop_check_enabled(config_path):
            return _emit_allow()

        cmd = _resolve_cli_command(project_root)
        if cmd is None:
            return _emit_allow()

        env = os.environ.copy()
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        proc = subprocess.run(
            cmd,
            cwd=str(project_root),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=env,
            timeout=CHECK_TIMEOUT_SECONDS,
        )
        if proc.returncode == 0:
            return _emit_allow()

        summary = _build_summary(proc.stdout, proc.stderr)
        code, payload, err_text = _format_failure(fmt, summary)
        if payload is not None:
            print(json.dumps(payload, ensure_ascii=False))
        if err_text:
            print(err_text, file=sys.stderr)
        return code
    except Exception:
        return _emit_allow()


if __name__ == "__main__":
    raise SystemExit(main())
