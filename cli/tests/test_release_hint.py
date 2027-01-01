import io
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

CLI_ROOT = Path(__file__).resolve().parents[1]
if str(CLI_ROOT) not in sys.path:
    sys.path.insert(0, str(CLI_ROOT))

from backend_spec.commands.init_cmd import run_init
from backend_spec.commands.new_req_cmd import run_new_req
from backend_spec.commands.resolve_cmd import run_resolve


class TestReleaseHint(unittest.TestCase):
    def setUp(self):
        self.test_dir = Path(tempfile.mkdtemp(prefix="bspec_relhint_"))
        run_init(target_dir=self.test_dir, harness="antigravity", ecosystem="python")

    def tearDown(self):
        shutil.rmtree(self.test_dir, ignore_errors=True)

    def _run_resolve_capture(self, req_id: str, auto_bump: bool = False):
        buf = io.StringIO()
        with redirect_stdout(buf):
            ok = run_resolve(self.test_dir, req_id, auto_bump=auto_bump)
        return ok, buf.getvalue()

    def test_intermediate_item_emits_info_without_release_hint(self):
        req1 = run_new_req(
            self.test_dir,
            "Primer item del hito",
            domain="core",
            impact="PATCH",
            target_version="v1.3.0",
        )
        req2 = run_new_req(
            self.test_dir,
            "Segundo item del hito",
            domain="core",
            impact="PATCH",
            target_version="v1.3.0",
        )
        self.assertIsNotNone(req1)
        self.assertIsNotNone(req2)

        ok, out = self._run_resolve_capture(req1, auto_bump=False)
        self.assertTrue(ok)
        self.assertNotIn("[RELEASE-HINT]", out)
        self.assertIn(
            "[INFO] Quedan 1 requerimiento(s) activo(s) en v1.3.0 antes del corte de release.",
            out,
        )

    def test_final_item_in_milestone_emits_release_hint(self):
        req1 = run_new_req(
            self.test_dir,
            "Unico item del hito",
            domain="core",
            impact="PATCH",
            target_version="v1.3.0",
        )
        self.assertIsNotNone(req1)

        ok, out = self._run_resolve_capture(req1, auto_bump=False)
        self.assertTrue(ok)
        self.assertIn("[RELEASE-HINT] Hito v1.3.0 listo para corte de release.", out)
        self.assertIn('1. git tag -a v1.3.0 -m "Release v1.3.0"', out)
        self.assertIn("2. git push origin main --follow-tags", out)
        self.assertIn("3. gh release create v1.3.0 --generate-notes", out)
        self.assertNotIn("antes del corte de release.", out)

    def test_auto_bump_emits_release_hint_even_with_remaining_items(self):
        req1 = run_new_req(
            self.test_dir,
            "Primer item con bump",
            domain="core",
            impact="PATCH",
            target_version="v1.3.0",
        )
        req2 = run_new_req(
            self.test_dir,
            "Segundo item pendiente",
            domain="core",
            impact="PATCH",
            target_version="v1.3.0",
        )
        self.assertIsNotNone(req1)
        self.assertIsNotNone(req2)

        ok, out = self._run_resolve_capture(req1, auto_bump=True)
        self.assertTrue(ok)
        self.assertIn("[RELEASE-HINT] Hito v1.3.0 listo para corte de release.", out)
        self.assertIn('1. git tag -a v1.3.0 -m "Release v1.3.0"', out)
        self.assertNotIn("antes del corte de release.", out)


if __name__ == "__main__":
    unittest.main()
