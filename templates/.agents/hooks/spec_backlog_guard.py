#!/usr/bin/env python3
"""Guardia PreToolUse agnostico de harness para validar backlog activo antes de editar codigo fuente."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

PATH_ARG_KEYS = ("Path", "TargetFile", "file_path", "path", "target_file")
VALID_DECISIONS = ("allow", "deny", "ask")


def _emit(payload: Dict[str, str]) -> None:
    print(json.dumps(payload, ensure_ascii=False))


def _allow() -> None:
    _emit({"decision": "allow"})


def _extract_target_path(payload: Dict[str, Any]) -> Optional[str]:
    tool_call = payload.get("toolCall")
    if not isinstance(tool_call, dict):
        return None
    args = tool_call.get("args")
    if not isinstance(args, dict):
        return None
    for key in PATH_ARG_KEYS:
        val = args.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    return None


def _resolve_project_root(payload: Dict[str, Any]) -> Optional[Path]:
    candidates: List[Path] = []
    cwd_val = payload.get("cwd")
    if isinstance(cwd_val, str) and cwd_val.strip():
        candidates.append(Path(cwd_val.strip()))

    ws_paths = payload.get("workspacePaths")
    if isinstance(ws_paths, list) and ws_paths:
        first_ws = ws_paths[0]
        if isinstance(first_ws, str) and first_ws.strip():
            candidates.append(Path(first_ws.strip()))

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
            if (current / ".spec" / "config.yaml").is_file() or (
                current / "docs" / "backlog" / "pending.md"
            ).is_file():
                return current
    return None


def _resolve_cli_command(project_root: Path, target_path: str) -> Optional[List[str]]:
    for bin_name in ("backend-spec", "spec"):
        bin_path = shutil.which(bin_name)
        if bin_path:
            return [bin_path, "check", "--dir", str(project_root), "--guard-path", target_path]

    local_main = project_root / "cli" / "main.py"
    if local_main.is_file():
        return [
            sys.executable,
            "-B",
            str(local_main),
            "check",
            "--dir",
            str(project_root),
            "--guard-path",
            target_path,
        ]
    return None


def main() -> int:
    try:
        raw_input = sys.stdin.read()
        if not raw_input or not raw_input.strip():
            _allow()
            return 0

        payload = json.loads(raw_input)
        if not isinstance(payload, dict):
            _allow()
            return 0

        target_path = _extract_target_path(payload)
        if not target_path:
            _allow()
            return 0

        project_root = _resolve_project_root(payload)
        if project_root is None:
            _allow()
            return 0

        cmd = _resolve_cli_command(project_root, target_path)
        if cmd is None:
            _allow()
            return 0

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
            timeout=8,
        )
        if proc.returncode != 0 or not proc.stdout or not proc.stdout.strip():
            _allow()
            return 0

        parsed = json.loads(proc.stdout)
        if not isinstance(parsed, dict):
            _allow()
            return 0

        decision = parsed.get("decision")
        if decision not in VALID_DECISIONS:
            _allow()
            return 0

        out: Dict[str, str] = {"decision": decision}
        if decision != "allow":
            reason = parsed.get("reason")
            if isinstance(reason, str) and reason.strip():
                out["reason"] = reason.strip()

        _emit(out)
        return 0
    except Exception:
        _allow()
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
