import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

repo_root = Path(__file__).resolve().parents[2]
cli_dir = repo_root / "cli"
if str(cli_dir) not in sys.path:
    sys.path.insert(0, str(cli_dir))

from backend_spec.commands.check_cmd import evaluate_guard_path
from backend_spec.commands.init_cmd import run_init
from backend_spec.commands.update_cmd import run_update


def _write_req(
    pending_file: Path,
    req_id: str = "REQ-BILL-001",
    target_version: str = "v0.2.0",
    artifact_path: str = "src/billing/service.py",
    action: str = "MODIFY",
    fenced: bool = False,
) -> None:
    pending_file.parent.mkdir(parents=True, exist_ok=True)
    block = (
        f"### [{req_id}] Procesar cobro\n"
        "- **Prioridad:** P1\n"
        "- **Tipo:** Feature (MINOR)\n"
        f"- **Versión Objetivo:** `{target_version}`\n"
        "- **Referencia Funcional:** `N/A (PATCH / Fast-Track)`\n"
        "- **Referencia Técnica:** `docs/technical/component-design.md`\n\n"
        "#### Fronteras y Artefactos:\n"
        "- **Artefactos a Modificar / Crear:**\n"
        f"  - `{artifact_path}` [{action}]\n"
        "- **Restricciones:**\n"
        "  - Ninguna\n\n"
        "#### Criterios de Aceptación:\n"
        "- [ ] Prueba unitaria\n"
    )
    if fenced:
        content = f"# Backlog\n\n```markdown\n{block}\n```\n"
    else:
        content = f"# Backlog\n\n## Milestone {target_version or 'TBD'}\n\n{block}\n"
    pending_file.write_text(content, encoding="utf-8")


class TestPreToolUseHook(unittest.TestCase):
    def setUp(self):
        self.test_dir = Path(tempfile.mkdtemp())
        self.spec_dir = self.test_dir / ".spec"
        self.spec_dir.mkdir(parents=True, exist_ok=True)
        (self.spec_dir / "config.yaml").write_text(
            'version: "1.2.0"\nproject_name: "guard-test"\n',
            encoding="utf-8",
        )
        self.pending_file = self.test_dir / "docs" / "backlog" / "pending.md"
        self.pending_file.parent.mkdir(parents=True, exist_ok=True)
        self.pending_file.write_text("# Backlog Pendiente\n", encoding="utf-8")

    def tearDown(self):
        shutil.rmtree(self.test_dir, ignore_errors=True)

    def test_non_source_files_are_allowed(self):
        for rel in (
            "docs/backlog/pending.md",
            "docs/technical/api-contracts.md",
            ".agents/hooks.json",
            ".agents/hooks/spec_backlog_guard.py",
            ".spec/helper.py",
            "README.md",
            "tests/test_billing.py",
            "setup.py",
        ):
            res = evaluate_guard_path(self.test_dir, rel)
            self.assertEqual(res, {"decision": "allow"}, msg=f"Failed for {rel}")

        outside = Path(self.test_dir).parent / "outside_dir" / "secret.py"
        self.assertEqual(
            evaluate_guard_path(self.test_dir, str(outside)),
            {"decision": "allow"},
        )

    def test_source_file_without_active_req_is_denied(self):
        res = evaluate_guard_path(self.test_dir, "src/billing/service.py")
        self.assertEqual(res["decision"], "deny")
        self.assertIn("req:new", res["reason"])
        self.assertIn("src/billing/service.py", res["reason"])

        # REQ-* dentro de bloque cercado no cuenta como activo
        _write_req(self.pending_file, fenced=True)
        res_fenced = evaluate_guard_path(self.test_dir, "src/billing/service.py")
        self.assertEqual(res_fenced["decision"], "deny")
        self.assertIn("req:new", res_fenced["reason"])

    def test_source_file_not_listed_in_boundaries_is_denied(self):
        _write_req(
            self.pending_file,
            req_id="REQ-AUTH-001",
            target_version="v0.2.0",
            artifact_path="src/auth/jwt.py",
        )
        res = evaluate_guard_path(self.test_dir, "src/billing/service.py")
        self.assertEqual(res["decision"], "deny")
        self.assertIn("REQ-AUTH-001", res["reason"])
        self.assertIn("Fronteras y Artefactos", res["reason"])
        self.assertIn("src/billing/service.py", res["reason"])

    def test_source_file_with_missing_or_invalid_target_version_is_denied(self):
        for bad_version in ("", "TBD", "vX.Y.Z", "release-next"):
            _write_req(
                self.pending_file,
                req_id="REQ-BILL-002",
                target_version=bad_version,
                artifact_path="src/billing/service.py",
            )
            res = evaluate_guard_path(self.test_dir, "src/billing/service.py")
            self.assertEqual(res["decision"], "deny", msg=f"Version={bad_version!r}")
            self.assertIn("REQ-BILL-002", res["reason"])
            self.assertIn("Versión Objetivo", res["reason"])
            self.assertIn("v0.2.0", res["reason"])

    def test_source_file_with_valid_req_and_semver_is_allowed(self):
        _write_req(
            self.pending_file,
            req_id="REQ-BILL-003",
            target_version="v0.2.0",
            artifact_path="src/billing/service.py",
        )
        self.assertEqual(
            evaluate_guard_path(self.test_dir, "src/billing/service.py"),
            {"decision": "allow"},
        )
        # Normalización de separadores Windows y ruta absoluta dentro del proyecto
        abs_win_path = str(self.test_dir / "src" / "billing" / "service.py")
        self.assertEqual(
            evaluate_guard_path(self.test_dir, abs_win_path),
            {"decision": "allow"},
        )
        self.assertEqual(
            evaluate_guard_path(self.test_dir, r"src\billing\service.py"),
            {"decision": "allow"},
        )

    def test_hook_mode_config_and_cli_override(self):
        (self.spec_dir / "config.yaml").write_text(
            'version: "1.2.0"\nhooks:\n  pre_tool_use_mode: ask\n',
            encoding="utf-8",
        )
        res_ask = evaluate_guard_path(self.test_dir, "src/billing/service.py")
        self.assertEqual(res_ask["decision"], "ask")
        self.assertIn("reason", res_ask)

        (self.spec_dir / "config.yaml").write_text(
            'version: "1.2.0"\nhooks:\n  pre_tool_use_mode: "off"\n',
            encoding="utf-8",
        )
        self.assertEqual(
            evaluate_guard_path(self.test_dir, "src/billing/service.py"),
            {"decision": "allow"},
        )

        # Override explícito --hook-mode gana sobre config.yaml
        res_override = evaluate_guard_path(
            self.test_dir, "src/billing/service.py", hook_mode="deny"
        )
        self.assertEqual(res_override["decision"], "deny")

        main_py = repo_root / "cli" / "main.py"
        env = os.environ.copy()
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        proc = subprocess.run(
            [
                sys.executable,
                "-B",
                str(main_py),
                "check",
                "--dir",
                str(self.test_dir),
                "--guard-path",
                "src/billing/service.py",
                "--hook-mode",
                "ask",
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            env=env,
            timeout=15,
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual(data["decision"], "ask")
        self.assertIn("reason", data)
        self.assertEqual(set(data.keys()), {"decision", "reason"})

    def test_guard_script_end_to_end_and_fail_open(self):
        script_path = repo_root / "templates" / ".agents" / "hooks" / "spec_backlog_guard.py"
        self.assertTrue(script_path.is_file())

        # Preparar proyecto con cli/main.py propio para evitar depender de PATH global
        proj = self.test_dir / "e2e-proj"
        (proj / ".spec").mkdir(parents=True)
        (proj / ".spec" / "config.yaml").write_text(
            'version: "1.2.0"\nhooks:\n  pre_tool_use_mode: deny\n',
            encoding="utf-8",
        )
        (proj / "docs" / "backlog").mkdir(parents=True)
        (proj / "docs" / "backlog" / "pending.md").write_text("# Backlog\n", encoding="utf-8")

        shim_dir = proj / "cli"
        shim_dir.mkdir(parents=True)
        (shim_dir / "main.py").write_text(
            f"import sys\nsys.path.insert(0, {str(cli_dir)!r})\n"
            "from backend_spec.__main__ import main\n"
            "main()\n",
            encoding="utf-8",
        )

        env = os.environ.copy()
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        # Aislar PATH para forzar el fallback local cli/main.py sin interferencia global
        env["PATH"] = str(self.test_dir / "empty-bin")

        # 1. Bloqueo deny cuando no hay REQ-* activo (con Path en toolCall.args)
        payload_deny = {
            "cwd": str(proj),
            "workspacePaths": [str(proj)],
            "toolCall": {
                "name": "write_file",
                "args": {"Path": str(proj / "src" / "app.py")},
            },
        }
        proc_deny = subprocess.run(
            [sys.executable, "-B", str(script_path)],
            input=json.dumps(payload_deny),
            capture_output=True,
            text=True,
            encoding="utf-8",
            env=env,
            timeout=15,
        )
        self.assertEqual(proc_deny.returncode, 0, msg=proc_deny.stderr)
        out_deny = json.loads(proc_deny.stdout)
        self.assertEqual(out_deny["decision"], "deny")
        self.assertIn("req:new", out_deny["reason"])
        self.assertEqual(set(out_deny.keys()), {"decision", "reason"})

        # 2. Permitido cuando existe REQ-* válido con target_file en snake_case
        _write_req(
            proj / "docs" / "backlog" / "pending.md",
            req_id="REQ-APP-001",
            target_version="v1.0.0",
            artifact_path="src/app.py",
        )
        payload_allow = {
            "workspacePaths": [str(proj)],
            "toolCall": {
                "name": "edit_file",
                "args": {"target_file": "src/app.py"},
            },
        }
        proc_allow = subprocess.run(
            [sys.executable, "-B", str(script_path)],
            input=json.dumps(payload_allow),
            capture_output=True,
            text=True,
            encoding="utf-8",
            env=env,
            timeout=15,
        )
        self.assertEqual(proc_allow.returncode, 0, msg=proc_allow.stderr)
        out_allow = json.loads(proc_allow.stdout)
        self.assertEqual(out_allow, {"decision": "allow"})

        # 3. Fail-open ante JSON inválido
        proc_bad = subprocess.run(
            [sys.executable, "-B", str(script_path)],
            input="{invalid-json",
            capture_output=True,
            text=True,
            encoding="utf-8",
            env=env,
            timeout=15,
        )
        self.assertEqual(proc_bad.returncode, 0, msg=proc_bad.stderr)
        self.assertEqual(json.loads(proc_bad.stdout), {"decision": "allow"})

        # 4. Fail-open ante payload vacío
        proc_empty = subprocess.run(
            [sys.executable, "-B", str(script_path)],
            input="",
            capture_output=True,
            text=True,
            encoding="utf-8",
            env=env,
            timeout=15,
        )
        self.assertEqual(proc_empty.returncode, 0, msg=proc_empty.stderr)
        self.assertEqual(json.loads(proc_empty.stdout), {"decision": "allow"})

    def test_init_and_update_hooks_json_merge_safety(self):
        proj = self.test_dir / "merge-proj"
        proj.mkdir()
        (proj / "package.json").write_text(
            '{\n  "name": "merge-api",\n  "version": "1.0.0"\n}\n',
            encoding="utf-8",
        )

        # init instala script y hooks.json
        run_init(proj, harness="antigravity")
        guard_dest = proj / ".agents" / "hooks" / "spec_backlog_guard.py"
        hooks_json = proj / ".agents" / "hooks.json"
        self.assertTrue(guard_dest.is_file())
        self.assertTrue(hooks_json.is_file())

        initial_cfg = json.loads(hooks_json.read_text(encoding="utf-8"))
        self.assertIn("backend-spec-backlog-guard", initial_cfg)

        # Añadir hook ajeno y deshabilitar backend-spec-backlog-guard explícitamente
        user_cfg = {
            "user-custom-hook": {
                "PostToolUse": [{"matcher": "run_command", "hooks": []}]
            },
            "backend-spec-backlog-guard": {
                "enabled": False,
                "PreToolUse": [],
            },
        }
        hooks_json.write_text(json.dumps(user_cfg, indent=2), encoding="utf-8")

        # 1. dry-run no modifica disco
        guard_dest.unlink()
        self.assertTrue(run_update(proj, dry_run=True))
        self.assertFalse(guard_dest.exists())
        self.assertEqual(
            json.loads(hooks_json.read_text(encoding="utf-8")),
            user_cfg,
        )

        # 2. update real preserva hook ajeno y "enabled": false
        self.assertTrue(run_update(proj, dry_run=False))
        self.assertTrue(guard_dest.is_file())
        merged_cfg = json.loads(hooks_json.read_text(encoding="utf-8"))
        self.assertIn("user-custom-hook", merged_cfg)
        self.assertEqual(merged_cfg["user-custom-hook"], user_cfg["user-custom-hook"])
        self.assertIs(merged_cfg["backend-spec-backlog-guard"]["enabled"], False)
        self.assertTrue(merged_cfg["backend-spec-backlog-guard"]["PreToolUse"])

        # 3. JSON inválido no se sobrescribe
        broken_raw = "{not valid json"
        hooks_json.write_text(broken_raw, encoding="utf-8")
        self.assertTrue(run_update(proj, dry_run=False))
        self.assertEqual(hooks_json.read_text(encoding="utf-8"), broken_raw)

    def test_guard_script_copies_are_identical(self):
        shared_script = repo_root / "templates" / ".spec" / "hooks" / "spec_backlog_guard.py"
        ag_script = repo_root / "templates" / ".agents" / "hooks" / "spec_backlog_guard.py"
        self.assertTrue(shared_script.is_file())
        self.assertTrue(ag_script.is_file())
        self.assertEqual(
            shared_script.read_text(encoding="utf-8"),
            ag_script.read_text(encoding="utf-8"),
        )

    def test_guard_script_multi_harness_formats_e2e(self):
        script_path = repo_root / "templates" / ".spec" / "hooks" / "spec_backlog_guard.py"
        proj = self.test_dir / "multi-e2e"
        (proj / ".spec").mkdir(parents=True)
        (proj / ".spec" / "config.yaml").write_text(
            'version: "1.2.0"\nhooks:\n  pre_tool_use_mode: deny\n',
            encoding="utf-8",
        )
        (proj / "docs" / "backlog").mkdir(parents=True)
        (proj / "docs" / "backlog" / "pending.md").write_text("# Backlog\n", encoding="utf-8")

        shim_dir = proj / "cli"
        shim_dir.mkdir(parents=True)
        (shim_dir / "main.py").write_text(
            f"import sys\nsys.path.insert(0, {str(cli_dir)!r})\n"
            "from backend_spec.__main__ import main\n"
            "main()\n",
            encoding="utf-8",
        )

        env_base = os.environ.copy()
        env_base["PYTHONDONTWRITEBYTECODE"] = "1"
        env_base["PATH"] = str(self.test_dir / "empty-bin")
        env_claude_dir = dict(env_base)
        env_claude_dir["CLAUDE_PROJECT_DIR"] = str(proj)

        # Ejecutar desde un directorio externo para verificar resolucion via CLAUDE_PROJECT_DIR
        other_cwd = self.test_dir / "elsewhere"
        other_cwd.mkdir(parents=True)

        cases = [
            ("antigravity", {"toolCall": {"name": "edit_file", "args": {"Path": "src/app.py"}}}),
            ("claude", {"tool_input": {"file_path": "src/app.py"}}),
            ("cursor", {"tool_input": {"file_path": "src/app.py"}}),
            ("grok", {"tool_input": {"file_path": "src/app.py"}}),
        ]

        # 1. Caso DENY (sin REQ-* activo)
        for fmt, payload in cases:
            with self.subTest(case="deny", fmt=fmt):
                proc = subprocess.run(
                    [sys.executable, "-B", str(script_path), "--format", fmt],
                    input=json.dumps(payload),
                    cwd=str(other_cwd),
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    env=env_claude_dir,
                    timeout=15,
                )
                if fmt == "grok":
                    self.assertEqual(proc.returncode, 2, msg=proc.stdout)
                    self.assertEqual(proc.stdout.strip(), "")
                    self.assertIn("req:new", proc.stderr)
                elif fmt == "claude":
                    self.assertEqual(proc.returncode, 0, msg=proc.stderr)
                    out = json.loads(proc.stdout)
                    hso = out["hookSpecificOutput"]
                    self.assertEqual(hso["hookEventName"], "PreToolUse")
                    self.assertEqual(hso["permissionDecision"], "deny")
                    self.assertIn("req:new", hso["permissionDecisionReason"])
                elif fmt == "cursor":
                    self.assertEqual(proc.returncode, 0, msg=proc.stderr)
                    out = json.loads(proc.stdout)
                    self.assertEqual(out["permission"], "deny")
                    self.assertIn("req:new", out["user_message"])
                    self.assertEqual(out["user_message"], out["agent_message"])
                else:
                    self.assertEqual(proc.returncode, 0, msg=proc.stderr)
                    out = json.loads(proc.stdout)
                    self.assertEqual(out["decision"], "deny")
                    self.assertIn("req:new", out["reason"])

        # 2. Caso ASK
        (proj / ".spec" / "config.yaml").write_text(
            'version: "1.2.0"\nhooks:\n  pre_tool_use_mode: ask\n',
            encoding="utf-8",
        )
        for fmt, payload in cases:
            with self.subTest(case="ask", fmt=fmt):
                proc = subprocess.run(
                    [sys.executable, "-B", str(script_path), "--format", fmt],
                    input=json.dumps(payload),
                    cwd=str(other_cwd),
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    env=env_claude_dir,
                    timeout=15,
                )
                self.assertEqual(proc.returncode, 0, msg=proc.stderr)
                out = json.loads(proc.stdout)
                if fmt == "claude":
                    hso = out["hookSpecificOutput"]
                    self.assertEqual(hso["hookEventName"], "PreToolUse")
                    self.assertEqual(hso["permissionDecision"], "ask")
                    self.assertIn("req:new", hso["permissionDecisionReason"])
                elif fmt == "cursor":
                    self.assertEqual(out["permission"], "ask")
                    self.assertIn("req:new", out["user_message"])
                    self.assertEqual(out["user_message"], out["agent_message"])
                else:
                    self.assertEqual(out["decision"], "ask")
                    self.assertIn("req:new", out["reason"])

        # 3. Caso ALLOW (con REQ-* valido) y fail-open con JSON invalido
        _write_req(
            proj / "docs" / "backlog" / "pending.md",
            req_id="REQ-APP-001",
            target_version="v1.0.0",
            artifact_path="src/app.py",
        )
        expected_allow = {
            "antigravity": {"decision": "allow"},
            "claude": {},
            "cursor": {"permission": "allow"},
            "grok": {"decision": "allow"},
        }
        for fmt, payload in cases:
            with self.subTest(case="allow", fmt=fmt):
                proc = subprocess.run(
                    [sys.executable, "-B", str(script_path), "--format", fmt],
                    input=json.dumps(payload),
                    cwd=str(other_cwd),
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    env=env_claude_dir,
                    timeout=15,
                )
                self.assertEqual(proc.returncode, 0, msg=proc.stderr)
                self.assertEqual(json.loads(proc.stdout), expected_allow[fmt])

            with self.subTest(case="fail_open", fmt=fmt):
                proc_bad = subprocess.run(
                    [sys.executable, "-B", str(script_path), "--format", fmt],
                    input="{broken-json",
                    cwd=str(other_cwd),
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    env=env_claude_dir,
                    timeout=15,
                )
                self.assertEqual(proc_bad.returncode, 0, msg=proc_bad.stderr)
                self.assertEqual(json.loads(proc_bad.stdout), expected_allow[fmt])

    def test_claude_settings_merge_safety(self):
        proj = self.test_dir / "claude-merge"
        proj.mkdir()
        (proj / "package.json").write_text(
            '{\n  "name": "claude-api",\n  "version": "1.0.0"\n}\n',
            encoding="utf-8",
        )

        # Pre-cargar settings.json del usuario con permissions, env, mcpServers y hook ajeno
        settings_path = proj / ".claude" / "settings.json"
        settings_path.parent.mkdir(parents=True, exist_ok=True)
        foreign_hook = {
            "matcher": "Bash",
            "hooks": [{"type": "command", "command": "echo user-bash-hook", "timeout": 5}],
        }
        user_settings = {
            "permissions": {"allow": ["Read", "Bash(git status)"]},
            "env": {"NODE_ENV": "test"},
            "mcpServers": {"local": {"command": "node"}},
            "hooks": {
                "PreToolUse": [foreign_hook],
                "PostToolUse": [{"matcher": "Write", "hooks": []}],
            },
        }
        settings_path.write_text(json.dumps(user_settings, indent=2), encoding="utf-8")

        run_init(proj, harness="claude")
        shared_guard = proj / ".spec" / "hooks" / "spec_backlog_guard.py"
        self.assertTrue(shared_guard.is_file())

        merged = json.loads(settings_path.read_text(encoding="utf-8"))
        self.assertEqual(merged["permissions"], user_settings["permissions"])
        self.assertEqual(merged["env"], user_settings["env"])
        self.assertEqual(merged["mcpServers"], user_settings["mcpServers"])
        self.assertEqual(merged["hooks"]["PostToolUse"], user_settings["hooks"]["PostToolUse"])
        ptu = merged["hooks"]["PreToolUse"]
        self.assertEqual(len(ptu), 2)
        self.assertIn(foreign_hook, ptu)
        managed = [e for e in ptu if e != foreign_hook]
        self.assertEqual(len(managed), 1)
        self.assertEqual(managed[0]["matcher"], "Edit|Write|MultiEdit")
        self.assertIn("spec_backlog_guard.py --format claude", managed[0]["hooks"][0]["command"])

        # Re-ejecutar update es idempotente (no duplica la entrada gestionada)
        self.assertTrue(run_update(proj, dry_run=False))
        merged_again = json.loads(settings_path.read_text(encoding="utf-8"))
        self.assertEqual(len(merged_again["hooks"]["PreToolUse"]), 2)

        # dry-run no modifica disco
        shared_guard.unlink()
        settings_path.write_text(json.dumps(user_settings, indent=2), encoding="utf-8")
        self.assertTrue(run_update(proj, dry_run=True))
        self.assertFalse(shared_guard.exists())
        self.assertEqual(json.loads(settings_path.read_text(encoding="utf-8")), user_settings)

        # JSON inválido no se sobrescribe
        broken_raw = "{invalid claude json"
        settings_path.write_text(broken_raw, encoding="utf-8")
        self.assertTrue(run_update(proj, dry_run=False))
        self.assertEqual(settings_path.read_text(encoding="utf-8"), broken_raw)

    def test_cursor_hooks_merge_safety(self):
        proj = self.test_dir / "cursor-merge"
        proj.mkdir()
        (proj / "package.json").write_text(
            '{\n  "name": "cursor-api",\n  "version": "1.0.0"\n}\n',
            encoding="utf-8",
        )

        hooks_path = proj / ".cursor" / "hooks.json"
        hooks_path.parent.mkdir(parents=True, exist_ok=True)
        foreign_entry = {"matcher": "Shell", "command": "echo user-cursor-hook", "timeout": 5}
        # Omitir version intencionalmente para comprobar que se establece en 1
        user_hooks = {
            "hooks": {
                "preToolUse": [foreign_entry],
                "afterFileEdit": [{"command": "echo formatted"}],
            }
        }
        hooks_path.write_text(json.dumps(user_hooks, indent=2), encoding="utf-8")

        run_init(proj, harness="cursor")
        shared_guard = proj / ".spec" / "hooks" / "spec_backlog_guard.py"
        self.assertTrue(shared_guard.is_file())

        merged = json.loads(hooks_path.read_text(encoding="utf-8"))
        self.assertEqual(merged["version"], 1)
        self.assertEqual(merged["hooks"]["afterFileEdit"], user_hooks["hooks"]["afterFileEdit"])
        ptu = merged["hooks"]["preToolUse"]
        self.assertEqual(len(ptu), 2)
        self.assertIn(foreign_entry, ptu)
        managed = [e for e in ptu if e != foreign_entry]
        self.assertEqual(len(managed), 1)
        self.assertEqual(managed[0]["matcher"], "Edit|Write")
        self.assertIn("spec_backlog_guard.py --format cursor", managed[0]["command"])

        # Re-ejecutar update es idempotente
        self.assertTrue(run_update(proj, dry_run=False))
        merged_again = json.loads(hooks_path.read_text(encoding="utf-8"))
        self.assertEqual(len(merged_again["hooks"]["preToolUse"]), 2)

        # dry-run no modifica disco
        shared_guard.unlink()
        hooks_path.write_text(json.dumps(user_hooks, indent=2), encoding="utf-8")
        self.assertTrue(run_update(proj, dry_run=True))
        self.assertFalse(shared_guard.exists())
        self.assertEqual(json.loads(hooks_path.read_text(encoding="utf-8")), user_hooks)

        # JSON inválido no se sobrescribe
        broken_raw = "{invalid cursor json"
        hooks_path.write_text(broken_raw, encoding="utf-8")
        self.assertTrue(run_update(proj, dry_run=False))
        self.assertEqual(hooks_path.read_text(encoding="utf-8"), broken_raw)

    def test_grok_install_autodetect_and_non_source_exclusion(self):
        proj = self.test_dir / "grok-proj"
        proj.mkdir()
        (proj / "package.json").write_text(
            '{\n  "name": "grok-api",\n  "version": "1.0.0"\n}\n',
            encoding="utf-8",
        )

        run_init(proj, harness="grok")
        grok_hook = proj / ".grok" / "hooks" / "backend-spec-backlog-guard.json"
        shared_guard = proj / ".spec" / "hooks" / "spec_backlog_guard.py"
        self.assertTrue(grok_hook.is_file())
        self.assertTrue(shared_guard.is_file())

        grok_cfg = json.loads(grok_hook.read_text(encoding="utf-8"))
        cmd = grok_cfg["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
        self.assertIn("spec_backlog_guard.py --format grok", cmd)

        # Verificar que update auto-detecta grok sin pasar --harness
        shared_guard.unlink()
        self.assertTrue(run_update(proj, dry_run=True))
        self.assertFalse(shared_guard.exists())

        self.assertTrue(run_update(proj, dry_run=False))
        self.assertTrue(shared_guard.is_file())
        cfg_yaml = (proj / ".spec" / "config.yaml").read_text(encoding="utf-8")
        self.assertIn("- grok", cfg_yaml)

        # .grok/ siempre permitido por evaluate_guard_path
        self.assertEqual(
            evaluate_guard_path(proj, ".grok/hooks/helper.py"),
            {"decision": "allow"},
        )


if __name__ == "__main__":
    unittest.main()
