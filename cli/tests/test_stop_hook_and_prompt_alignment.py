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

from backend_spec.commands.init_cmd import run_init
from backend_spec.commands.update_cmd import run_update


class TestStopHookAndPromptAlignment(unittest.TestCase):
    def setUp(self):
        self.test_dir = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.test_dir, ignore_errors=True)

    def _create_project_with_cli_shim(self, stop_enabled_yaml: str = "true") -> Path:
        proj = self.test_dir / "stop-proj"
        proj.mkdir(parents=True, exist_ok=True)
        (proj / "package.json").write_text(
            '{\n  "name": "stop-api",\n  "version": "1.0.0"\n}\n',
            encoding="utf-8",
        )
        run_init(proj, harness="all")
        cfg_path = proj / ".spec" / "config.yaml"
        cfg_text = cfg_path.read_text(encoding="utf-8")
        cfg_path.write_text(
            cfg_text.replace("stop_check_enabled: true", f"stop_check_enabled: {stop_enabled_yaml}"),
            encoding="utf-8",
        )

        shim_dir = proj / "cli"
        shim_dir.mkdir(parents=True, exist_ok=True)
        (shim_dir / "main.py").write_text(
            f"import sys\nsys.path.insert(0, {str(cli_dir)!r})\n"
            "from backend_spec.__main__ import main\n"
            "main()\n",
            encoding="utf-8",
        )
        return proj

    def _isolated_env(self, extra=None):
        env = os.environ.copy()
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        env["PATH"] = str(self.test_dir / "empty-bin")
        if extra:
            env.update(extra)
        return env

    def test_stop_hook_script_copies_are_byte_identical_lf(self):
        shared_script = repo_root / "templates" / ".spec" / "hooks" / "spec_stop_check.py"
        ag_script = repo_root / "templates" / ".agents" / "hooks" / "spec_stop_check.py"
        self.assertTrue(shared_script.is_file())
        self.assertTrue(ag_script.is_file())

        shared_bytes = shared_script.read_bytes()
        ag_bytes = ag_script.read_bytes()
        self.assertEqual(shared_bytes, ag_bytes)
        self.assertNotIn(b"\r\n", shared_bytes)
        self.assertEqual(
            shared_script.read_text(encoding="utf-8"),
            ag_script.read_text(encoding="utf-8"),
        )

    def test_stop_hook_e2e_all_formats_clean_and_broken(self):
        script_path = repo_root / "templates" / ".spec" / "hooks" / "spec_stop_check.py"
        proj = self._create_project_with_cli_shim()
        other_cwd = self.test_dir / "outside"
        other_cwd.mkdir(parents=True, exist_ok=True)
        env = self._isolated_env({"CLAUDE_PROJECT_DIR": str(proj)})

        formats = ("antigravity", "claude", "cursor", "grok")

        # 1. Proyecto limpio -> {} y exit 0
        for fmt in formats:
            with self.subTest(case="clean", fmt=fmt):
                proc = subprocess.run(
                    [sys.executable, "-B", str(script_path), "--format", fmt],
                    input=json.dumps({"cwd": str(proj)}),
                    cwd=str(other_cwd),
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    env=env,
                    timeout=15,
                )
                self.assertEqual(proc.returncode, 0, msg=proc.stderr)
                self.assertEqual(json.loads(proc.stdout), {})

        # 2. UC-* huerfano SIN --strict-backlog NO debe disparar bloqueo (Decision 2)
        orphan_uc = proj / "docs" / "functional" / "use-cases" / "UC-CORE-001-draft.md"
        orphan_uc.parent.mkdir(parents=True, exist_ok=True)
        orphan_uc.write_text(
            "---\n"
            "id: UC-CORE-001\n"
            'title: "Borrador de plan"\n'
            "domain: core\n"
            "actor: Usuario API\n"
            'status: "Activo"\n'
            'trigger: "POST /api/v1/core"\n'
            "ocl_applied: false\n"
            "---\n\n"
            "# UC-CORE-001: Borrador de plan\n\n"
            "```mermaid\nflowchart TD\n  A[Inicio] --> B[Fin]\n```\n",
            encoding="utf-8",
        )
        proc_orphan = subprocess.run(
            [sys.executable, "-B", str(script_path), "--format", "antigravity"],
            input=json.dumps({"workspacePaths": [str(proj)]}),
            cwd=str(other_cwd),
            capture_output=True,
            text=True,
            encoding="utf-8",
            env=env,
            timeout=15,
        )
        self.assertEqual(proc_orphan.returncode, 0, msg=proc_orphan.stderr)
        self.assertEqual(json.loads(proc_orphan.stdout), {})

        # 3. Romper un enlace Markdown -> cada harness recibe su contrato exacto
        api_doc = proj / "docs" / "technical" / "api-contracts.md"
        api_doc.write_text(
            api_doc.read_text(encoding="utf-8") + "\nVer [roto](./archivo-inexistente.md).\n",
            encoding="utf-8",
        )
        for fmt in formats:
            with self.subTest(case="broken", fmt=fmt):
                proc = subprocess.run(
                    [sys.executable, "-B", str(script_path), "--format", fmt],
                    input=json.dumps({}),
                    cwd=str(other_cwd),
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    env=env,
                    timeout=15,
                )
                if fmt == "antigravity":
                    self.assertEqual(proc.returncode, 0, msg=proc.stderr)
                    out = json.loads(proc.stdout)
                    self.assertEqual(out["decision"], "continue")
                    self.assertIn("backend-spec check", out["reason"])
                    self.assertLessEqual(len(out["reason"]), 1200)
                elif fmt == "claude":
                    self.assertEqual(proc.returncode, 0, msg=proc.stderr)
                    out = json.loads(proc.stdout)
                    self.assertEqual(out["decision"], "block")
                    self.assertIn("backend-spec check", out["reason"])
                    self.assertLessEqual(len(out["reason"]), 1200)
                elif fmt == "cursor":
                    self.assertEqual(proc.returncode, 0, msg=proc.stderr)
                    out = json.loads(proc.stdout)
                    self.assertIn("followup_message", out)
                    self.assertIn("backend-spec check", out["followup_message"])
                    self.assertLessEqual(len(out["followup_message"]), 1200)
                else:
                    self.assertEqual(proc.returncode, 2, msg=proc.stdout)
                    self.assertEqual(proc.stdout.strip(), "")
                    self.assertIn("backend-spec check", proc.stderr)
                    self.assertLessEqual(len(proc.stderr), 1205)

        # 4. Guardias anti-bucle (incluso con spec rota -> exit 0 y {})
        loop_cases = [
            ("antigravity", {"continuationActive": True}),
            ("antigravity", {"terminationReason": "USER_CANCELED"}),
            ("claude", {"stop_hook_active": True}),
            ("claude", {"continuationActive": True}),
            ("grok", {"stop_hook_active": True}),
            ("grok", {"continuationActive": True}),
            ("cursor", {"loop_count": 1}),
            ("cursor", {"status": "aborted"}),
            ("cursor", {"status": "error"}),
            ("cursor", {"stop_hook_active": True}),
        ]
        for fmt, event in loop_cases:
            with self.subTest(case="anti_loop", fmt=fmt, event=event):
                proc = subprocess.run(
                    [sys.executable, "-B", str(script_path), "--format", fmt],
                    input=json.dumps(event),
                    cwd=str(other_cwd),
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    env=env,
                    timeout=15,
                )
                self.assertEqual(proc.returncode, 0, msg=proc.stderr)
                self.assertEqual(json.loads(proc.stdout), {})

    def test_stop_hook_disabled_invalid_json_and_unknown_flags_fail_open(self):
        script_path = repo_root / "templates" / ".spec" / "hooks" / "spec_stop_check.py"
        proj = self._create_project_with_cli_shim(stop_enabled_yaml="false")
        # Romper el proyecto para confirmar que disabled y fail-open omiten el fallo
        api_doc = proj / "docs" / "technical" / "api-contracts.md"
        api_doc.write_text(
            api_doc.read_text(encoding="utf-8") + "\nVer [roto](./no-existe.md).\n",
            encoding="utf-8",
        )
        env = self._isolated_env()

        for disabled_val in ("false", '"off"', "no", "0"):
            cfg_path = proj / ".spec" / "config.yaml"
            cfg_path.write_text(
                'version: "1.2.0"\nhooks:\n  stop_check_enabled: ' + disabled_val + "\n",
                encoding="utf-8",
            )
            proc = subprocess.run(
                [sys.executable, "-B", str(script_path), "--format", "grok"],
                input=json.dumps({"cwd": str(proj)}),
                capture_output=True,
                text=True,
                encoding="utf-8",
                env=env,
                timeout=15,
            )
            self.assertEqual(proc.returncode, 0, msg=f"val={disabled_val} err={proc.stderr}")
            self.assertEqual(json.loads(proc.stdout), {})

        # JSON invalido, entrada vacia y flags desconocidos / formato invalido nunca salen con codigo 2
        for args, stdin_data in [
            (["--unknown-flag", "--format", "bogus"], "{broken-json"),
            (["--format=unknown"], ""),
            (["--format"], json.dumps({"cwd": str(self.test_dir / "no-config")})),
        ]:
            with self.subTest(args=args, stdin_data=stdin_data):
                proc = subprocess.run(
                    [sys.executable, "-B", str(script_path), *args],
                    input=stdin_data,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    env=env,
                    timeout=15,
                )
                self.assertEqual(proc.returncode, 0, msg=proc.stderr)
                self.assertEqual(json.loads(proc.stdout), {})

    def test_safe_merge_stop_and_pre_tool_use_across_all_4_harnesses(self):
        # 1. Antigravity
        ag_proj = self.test_dir / "ag-merge"
        ag_proj.mkdir()
        (ag_proj / "package.json").write_text('{"name": "ag", "version": "1.0.0"}\n', encoding="utf-8")
        ag_hooks = ag_proj / ".agents" / "hooks.json"
        ag_hooks.parent.mkdir(parents=True, exist_ok=True)
        foreign_ag = {"user-hook": {"Stop": [{"type": "command", "command": "echo user"}]}}
        ag_hooks.write_text(
            json.dumps(
                {
                    **foreign_ag,
                    "backend-spec-backlog-guard": {"enabled": False, "PreToolUse": []},
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        run_init(ag_proj, harness="antigravity")
        self.assertTrue((ag_proj / ".agents" / "hooks" / "spec_stop_check.py").is_file())
        self.assertIn(
            "stop_check_enabled: true",
            (ag_proj / ".spec" / "config.yaml").read_text(encoding="utf-8"),
        )
        ag_cfg = json.loads(ag_hooks.read_text(encoding="utf-8"))
        self.assertEqual(ag_cfg["user-hook"], foreign_ag["user-hook"])
        self.assertIs(ag_cfg["backend-spec-backlog-guard"]["enabled"], False)
        self.assertIn(
            "spec_stop_check.py --format antigravity",
            ag_cfg["backend-spec-backlog-guard"]["Stop"][0]["command"],
        )

        # dry-run no recrea script borrado
        (ag_proj / ".agents" / "hooks" / "spec_stop_check.py").unlink()
        self.assertTrue(run_update(ag_proj, dry_run=True))
        self.assertFalse((ag_proj / ".agents" / "hooks" / "spec_stop_check.py").exists())
        self.assertTrue(run_update(ag_proj, dry_run=False))
        self.assertTrue((ag_proj / ".agents" / "hooks" / "spec_stop_check.py").is_file())

        # 2. Claude Code
        cl_proj = self.test_dir / "cl-merge"
        cl_proj.mkdir()
        (cl_proj / "package.json").write_text('{"name": "cl", "version": "1.0.0"}\n', encoding="utf-8")
        cl_settings = cl_proj / ".claude" / "settings.json"
        cl_settings.parent.mkdir(parents=True, exist_ok=True)
        foreign_stop = {
            "matcher": "",
            "hooks": [{"type": "command", "command": "echo user-stop", "timeout": 5}],
        }
        cl_user = {
            "permissions": {"allow": ["Read"]},
            "env": {"APP_ENV": "test"},
            "mcpServers": {"demo": {"command": "node"}},
            "hooks": {"Stop": [foreign_stop]},
        }
        cl_settings.write_text(json.dumps(cl_user, indent=2), encoding="utf-8")
        run_init(cl_proj, harness="claude")
        self.assertTrue((cl_proj / ".spec" / "hooks" / "spec_stop_check.py").is_file())
        cl_cfg = json.loads(cl_settings.read_text(encoding="utf-8"))
        self.assertEqual(cl_cfg["permissions"], cl_user["permissions"])
        self.assertEqual(cl_cfg["env"], cl_user["env"])
        self.assertEqual(cl_cfg["mcpServers"], cl_user["mcpServers"])
        self.assertEqual(len(cl_cfg["hooks"]["PreToolUse"]), 1)
        self.assertEqual(len(cl_cfg["hooks"]["Stop"]), 2)
        self.assertIn(foreign_stop, cl_cfg["hooks"]["Stop"])
        self.assertTrue(run_update(cl_proj, dry_run=False))
        cl_cfg_again = json.loads(cl_settings.read_text(encoding="utf-8"))
        self.assertEqual(len(cl_cfg_again["hooks"]["Stop"]), 2)

        # JSON invalido se omite sin sobrescribir
        cl_settings.write_text("{bad json", encoding="utf-8")
        self.assertTrue(run_update(cl_proj, dry_run=False))
        self.assertEqual(cl_settings.read_text(encoding="utf-8"), "{bad json")

        # 3. Cursor
        cu_proj = self.test_dir / "cu-merge"
        cu_proj.mkdir()
        (cu_proj / "package.json").write_text('{"name": "cu", "version": "1.0.0"}\n', encoding="utf-8")
        cu_hooks = cu_proj / ".cursor" / "hooks.json"
        cu_hooks.parent.mkdir(parents=True, exist_ok=True)
        foreign_cu_stop = {"command": "echo user-cursor-stop", "timeout": 5}
        cu_hooks.write_text(
            json.dumps({"hooks": {"stop": [foreign_cu_stop]}}, indent=2),
            encoding="utf-8",
        )
        run_init(cu_proj, harness="cursor")
        self.assertTrue((cu_proj / ".spec" / "hooks" / "spec_stop_check.py").is_file())
        cu_cfg = json.loads(cu_hooks.read_text(encoding="utf-8"))
        self.assertEqual(cu_cfg["version"], 1)
        self.assertEqual(len(cu_cfg["hooks"]["preToolUse"]), 1)
        self.assertEqual(len(cu_cfg["hooks"]["stop"]), 2)
        self.assertIn(foreign_cu_stop, cu_cfg["hooks"]["stop"])
        self.assertTrue(run_update(cu_proj, dry_run=False))
        cu_cfg_again = json.loads(cu_hooks.read_text(encoding="utf-8"))
        self.assertEqual(len(cu_cfg_again["hooks"]["stop"]), 2)

        cu_hooks.write_text("{bad json", encoding="utf-8")
        self.assertTrue(run_update(cu_proj, dry_run=False))
        self.assertEqual(cu_hooks.read_text(encoding="utf-8"), "{bad json")

        # 4. Grok Build
        gk_proj = self.test_dir / "gk-merge"
        gk_proj.mkdir()
        (gk_proj / "package.json").write_text('{"name": "gk", "version": "1.0.0"}\n', encoding="utf-8")
        run_init(gk_proj, harness="grok")
        gk_hook_file = gk_proj / ".grok" / "hooks" / "backend-spec-backlog-guard.json"
        self.assertTrue((gk_proj / ".spec" / "hooks" / "spec_stop_check.py").is_file())
        gk_cfg = json.loads(gk_hook_file.read_text(encoding="utf-8"))
        self.assertIn(
            "spec_stop_check.py --format grok",
            gk_cfg["hooks"]["Stop"][0]["hooks"][0]["command"],
        )

    def test_prompts_skills_rules_and_commands_aligned_anti_doc_drift(self):
        required_files = [
            "agent-prompts/AGENTS.md",
            "agent-prompts/commands/04_execute_requirement.md",
            "templates/.spec/skills/backend-spec/SKILL.md",
            "harnesses/antigravity/rules/backend-spec.md",
            "harnesses/claude/CLAUDE.md",
            "harnesses/cursor/rules/backend-spec.mdc",
            "harnesses/windsurf/.windsurfrules",
            "templates/.claude/commands/spec-resolve.md",
            "templates/.windsurf/workflows/spec-execute.md",
        ]
        required_tokens = (
            "sync",
            "check",
            "[x]",
            "Pre-Resolve",
            "resolve",
            "/code-review",
            "graphify update",
            "graphify-out/",
        )
        for rel in required_files:
            content = (repo_root / rel).read_text(encoding="utf-8")
            for token in required_tokens:
                with self.subTest(file=rel, token=token):
                    self.assertIn(token, content)

        # Verificar orden corregido en 04_execute_requirement.md (9: Pre-Resolve -> 10: sync && check -> 11: resolve)
        exec_doc = (repo_root / "agent-prompts/commands/04_execute_requirement.md").read_text(
            encoding="utf-8"
        )
        idx_pre = exec_doc.index("9. `/code-review` + Checklist `Pre-Resolve`")
        idx_sync = exec_doc.index("10. Validación CLI y Graphify condicional:")
        idx_res = exec_doc.index("11. Resolución autónoma:")
        self.assertLess(idx_pre, idx_sync)
        self.assertLess(idx_sync, idx_res)

        # Verificar presencia de backend-spec sync en Fast-Track para guias principales
        for rel in (
            "agent-prompts/AGENTS.md",
            "templates/.spec/skills/backend-spec/SKILL.md",
            "harnesses/antigravity/rules/backend-spec.md",
            "harnesses/claude/CLAUDE.md",
            "harnesses/cursor/rules/backend-spec.mdc",
            "harnesses/windsurf/.windsurfrules",
        ):
            content = (repo_root / rel).read_text(encoding="utf-8")
            self.assertIn("backend-spec sync", content, msg=rel)


if __name__ == "__main__":
    unittest.main()
