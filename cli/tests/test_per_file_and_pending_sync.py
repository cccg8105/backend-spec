import io
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

CLI_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = CLI_ROOT.parent
if str(CLI_ROOT) not in sys.path:
    sys.path.insert(0, str(CLI_ROOT))

from backend_spec.commands.check_cmd import evaluate_guard_path, run_check
from backend_spec.commands.init_cmd import run_init
from backend_spec.commands.new_req_cmd import run_new_req
from backend_spec.commands.resolve_cmd import run_resolve
from backend_spec.commands.sync_index_cmd import (
    collect_active_requirements,
    run_sync_index,
)


class TestPerFileAndPendingSync(unittest.TestCase):
    def setUp(self):
        self.test_dir = Path(tempfile.mkdtemp(prefix="bspec_perfile_"))
        run_init(target_dir=self.test_dir, harness="antigravity", ecosystem="python")

    def tearDown(self):
        shutil.rmtree(self.test_dir, ignore_errors=True)

    def _run_cli(self, *args: str) -> subprocess.CompletedProcess:
        env = os.environ.copy()
        env["PYTHONPATH"] = str(CLI_ROOT)
        return subprocess.run(
            [sys.executable, "-m", "backend_spec", *args, "--dir", str(self.test_dir)],
            cwd=str(REPO_ROOT),
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )

    def test_per_file_and_multi_file_alias_and_config_mode(self):
        # 1. --per-file via CLI
        res = self._run_cli(
            "req:new",
            "Corregir timeout de sesion",
            "--domain",
            "auth",
            "--impact",
            "PATCH",
            "--version",
            "v0.2.0",
            "--per-file",
        )
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)

        item1 = self.test_dir / "docs" / "backlog" / "items" / "REQ-AUTH-001.md"
        self.assertTrue(item1.is_file())

        # 2. --multi-file alias via CLI
        res2 = self._run_cli(
            "req:new",
            "Ajustar log de auditoria",
            "--domain",
            "auth",
            "--impact",
            "PATCH",
            "--version",
            "v0.2.0",
            "--multi-file",
        )
        self.assertEqual(res2.returncode, 0, res2.stdout + res2.stderr)

        item2 = self.test_dir / "docs" / "backlog" / "items" / "REQ-AUTH-002.md"
        self.assertTrue(item2.is_file())

        # 3. backlog.mode: multi-file en .spec/config.yaml sin pasar flag
        cfg_file = self.test_dir / ".spec" / "config.yaml"
        cfg_text = cfg_file.read_text(encoding="utf-8")
        cfg_file.write_text(
            cfg_text + '\nbacklog:\n  mode: "multi-file"\n',
            encoding="utf-8",
        )
        req3 = run_new_req(
            project_root=self.test_dir,
            title="Refinar cache de tokens",
            domain="auth",
            impact="PATCH",
            target_version="v0.2.0",
        )
        self.assertEqual(req3, "REQ-AUTH-003")
        item3 = self.test_dir / "docs" / "backlog" / "items" / "REQ-AUTH-003.md"
        self.assertTrue(item3.is_file())

        pending_text = (
            self.test_dir / "docs" / "backlog" / "pending.md"
        ).read_text(encoding="utf-8")
        self.assertNotIn("### [REQ-AUTH-001]", pending_text)
        self.assertIn("[`REQ-AUTH-001`](items/REQ-AUTH-001.md)", pending_text)
        self.assertIn("[`REQ-AUTH-002`](items/REQ-AUTH-002.md)", pending_text)
        self.assertIn("[`REQ-AUTH-003`](items/REQ-AUTH-003.md)", pending_text)

    def test_sync_items_semver_order_and_aggregated_max_impact(self):
        # Crear inline PATCH en v0.3.0
        req_inline = run_new_req(
            project_root=self.test_dir,
            title="Inline fix en v0.3.0",
            domain="core",
            impact="PATCH",
            target_version="v0.3.0",
            per_file=False,
        )
        self.assertEqual(req_inline, "REQ-CORE-001")

        # Crear per-file PATCH en v0.2.0 y MAJOR en v0.2.0 -> max impact v0.2.0 debe ser MAJOR
        req_patch = run_new_req(
            project_root=self.test_dir,
            title="Fix menor en v0.2.0",
            domain="core",
            impact="PATCH",
            target_version="v0.2.0",
            per_file=True,
        )
        self.assertEqual(req_patch, "REQ-CORE-002")

        uc_path = (
            self.test_dir
            / "docs"
            / "functional"
            / "use-cases"
            / "UC-BILL-001-checkout.md"
        )
        uc_path.write_text("# UC-BILL-001: Checkout\n", encoding="utf-8")
        req_major = run_new_req(
            project_root=self.test_dir,
            title="Nuevo motor de cobros",
            domain="bill",
            impact="MAJOR",
            target_version="v0.2.0",
            uc_ref="docs/functional/use-cases/UC-BILL-001-checkout.md",
            with_change_spec=True,
            per_file=True,
        )
        self.assertEqual(req_major, "REQ-BILL-001")

        # Re-sync explicito
        synced_reqs, _ = run_sync_index(self.test_dir)
        self.assertEqual(synced_reqs, 3)

        pending_text = (
            self.test_dir / "docs" / "backlog" / "pending.md"
        ).read_text(encoding="utf-8")
        start_idx = pending_text.index("<!-- SYNC:ITEMS:START -->")
        end_idx = pending_text.index("<!-- SYNC:ITEMS:END -->")
        sync_block = pending_text[start_idx:end_idx]

        # Verificar orden SemVer ascendente: v0.2.0 antes que v0.3.0
        idx_v020 = sync_block.index("## Milestone v0.2.0 (Impacto máximo: MAJOR)")
        idx_v030 = sync_block.index("## Milestone v0.3.0 (Impacto máximo: PATCH)")
        self.assertLess(idx_v020, idx_v030)

        # Verificar enlaces items/*.md e inline
        self.assertIn("[`REQ-BILL-001`](items/REQ-BILL-001.md)", sync_block)
        self.assertIn("[`REQ-CORE-002`](items/REQ-CORE-002.md)", sync_block)
        self.assertIn("`REQ-CORE-001` — **Inline fix en v0.3.0** (`P2`, `PATCH`, Pendiente, inline en `pending.md`)", sync_block)

        # Verificar collect_active_requirements
        active = collect_active_requirements(self.test_dir / "docs" / "backlog")
        self.assertEqual(len(active), 3)

    def test_resolve_from_items_and_check_sync_drift(self):
        req_id = run_new_req(
            project_root=self.test_dir,
            title="Parche en cola de eventos",
            domain="core",
            impact="PATCH",
            target_version="v0.2.0",
            per_file=True,
        )
        self.assertEqual(req_id, "REQ-CORE-001")

        # evaluate_guard_path debe permitir editar el artefacto declarado en items/REQ-CORE-001.md
        guard = evaluate_guard_path(
            self.test_dir,
            "src/application/core_parche_en_cola_de_eventos.py",
        )
        self.assertEqual(guard["decision"], "allow")

        # Check inicial debe pasar sin warnings de sync drift
        buf_ok = io.StringIO()
        with redirect_stdout(buf_ok):
            ok = run_check(self.test_dir, strict_backlog=True)
        self.assertTrue(ok, buf_ok.getvalue())

        # Provocar sync drift en pending.md
        pending_file = self.test_dir / "docs" / "backlog" / "pending.md"
        original_pending = pending_file.read_text(encoding="utf-8")
        drifted_pending = original_pending.replace(
            "<!-- SYNC:ITEMS:START -->",
            "<!-- SYNC:ITEMS:START -->\n- stale line",
            1,
        )
        pending_file.write_text(drifted_pending, encoding="utf-8")

        # Por defecto: [WARN] y retorna True
        buf_warn = io.StringIO()
        with redirect_stdout(buf_warn):
            ok_warn = run_check(self.test_dir, strict_backlog=False)
        self.assertTrue(ok_warn, buf_warn.getvalue())
        self.assertIn("[WARN]", buf_warn.getvalue())
        self.assertIn("SYNC:ITEMS", buf_warn.getvalue())

        # Con strict_backlog=True: [ERROR] y retorna False
        buf_err = io.StringIO()
        with redirect_stdout(buf_err):
            ok_strict = run_check(self.test_dir, strict_backlog=True)
        self.assertFalse(ok_strict, buf_err.getvalue())
        self.assertIn("[ERROR]", buf_err.getvalue())
        self.assertIn("SYNC:ITEMS", buf_err.getvalue())

        # Resolver desde docs/backlog/items/REQ-CORE-001.md
        resolved = run_resolve(self.test_dir, req_id)
        self.assertTrue(resolved)
        self.assertFalse(
            (self.test_dir / "docs" / "backlog" / "items" / "REQ-CORE-001.md").exists()
        )

        # Auto-sync en resolve debe limpiar SYNC:ITEMS y archivar en changelog.md
        pending_after = pending_file.read_text(encoding="utf-8")
        self.assertNotIn("REQ-CORE-001", pending_after)
        self.assertIn("_Sin requerimientos pendientes en el milestone actual._", pending_after)

        changelog_after = (
            self.test_dir / "docs" / "backlog" / "changelog.md"
        ).read_text(encoding="utf-8")
        self.assertIn("### [REQ-CORE-001] Parche en cola de eventos", changelog_after)


if __name__ == "__main__":
    unittest.main()
