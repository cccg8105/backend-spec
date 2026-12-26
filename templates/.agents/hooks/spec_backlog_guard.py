#!/usr/bin/env python3
"""Guardia PreToolUse agnostico de harness para validar backlog activo antes de editar codigo fuente."""

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

PATH_ARG_KEYS = ("Path", "TargetFile", "file_path", "path", "target_file")
VALID_DECISIONS = ("allow", "deny", "ask")
VALID_FORMATS = ("antigravity", "claude", "cursor", "grok")


def _parse_format(argv: List[str]) -> str:
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--format", dest="fmt", choices=VALID_FORMATS, default="antigravity")
    try:
        args, _ = parser.parse_known_args(argv)
        return args.fmt
    except SystemExit:
        return "antigravity"


def _emit_json(payload: Dict[str, Any]) -> None:
    print(json.dumps(payload, ensure_ascii=False))


def _format_response(fmt: str, decision: str, reason: str = "") -> Tuple[int, Optional[Dict[str, Any]], str]:
    """Traduce una decision canonica al protocolo esperado por el harness.

    Retorna (exit_code, stdout_json_or_none, stderr_text).
    """
    if decision not in VALID_DECISIONS:
        decision = "allow"
    clean_reason = reason.strip() if isinstance(reason, str) else ""

    if fmt == "claude":
        if decision == "allow":
            return 0, {}, ""
        return (
            0,
            {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": decision,
                    "permissionDecisionReason": clean_reason,
                }
            },
            "",
        )

    if fmt == "cursor":
        if decision == "allow":
            return 0, {"permission": "allow"}, ""
        return (
            0,
            {
                "permission": decision,
                "user_message": clean_reason,
                "agent_message": clean_reason,
            },
            "",
        )

    if fmt == "grok":
        if decision == "allow":
            return 0, {"decision": "allow"}, ""
        if decision == "deny":
            return 2, None, clean_reason
        out_grok: Dict[str, Any] = {"decision": "ask"}
        if clean_reason:
            out_grok["reason"] = clean_reason
        return 0, out_grok, ""

    # Default: antigravity
    out: Dict[str, Any] = {"decision": decision}
    if decision != "allow" and clean_reason:
        out["reason"] = clean_reason
    return 0, out, ""


def _emit_allow(fmt: str) -> int:
    code, payload, err_text = _format_response(fmt, "allow")
    if payload is not None:
        _emit_json(payload)
    if err_text:
        print(err_text, file=sys.stderr)
    return code


def _extract_path_from_mapping(mapping: Any) -> Optional[str]:
    if not isinstance(mapping, dict):
        return None
    for key in PATH_ARG_KEYS:
        val = mapping.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    return None


def _extract_target_path(payload: Dict[str, Any]) -> Optional[str]:
    tool_call = payload.get("toolCall")
    if isinstance(tool_call, dict):
        found = _extract_path_from_mapping(tool_call.get("args"))
        if found:
            return found

    found = _extract_path_from_mapping(payload.get("tool_input"))
    if found:
        return found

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
    fmt = _parse_format(sys.argv[1:])
    try:
        raw_input = sys.stdin.read()
        if not raw_input or not raw_input.strip():
            return _emit_allow(fmt)

        payload = json.loads(raw_input)
        if not isinstance(payload, dict):
            return _emit_allow(fmt)

        target_path = _extract_target_path(payload)
        if not target_path:
            return _emit_allow(fmt)

        project_root = _resolve_project_root(payload)
        if project_root is None:
            return _emit_allow(fmt)

        cmd = _resolve_cli_command(project_root, target_path)
        if cmd is None:
            return _emit_allow(fmt)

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
            return _emit_allow(fmt)

        parsed = json.loads(proc.stdout)
        if not isinstance(parsed, dict):
            return _emit_allow(fmt)

        decision = parsed.get("decision")
        if decision not in VALID_DECISIONS:
            return _emit_allow(fmt)

        reason = parsed.get("reason")
        code, out_payload, err_text = _format_response(
            fmt,
            decision,
            reason if isinstance(reason, str) else "",
        )
        if out_payload is not None:
            _emit_json(out_payload)
        if err_text:
            print(err_text, file=sys.stderr)
        return code
    except Exception:
        return _emit_allow(fmt)


if __name__ == "__main__":
    raise SystemExit(main())
