import shutil
import sys
import tempfile
import unittest
from pathlib import Path

cli_dir = Path(__file__).resolve().parent.parent
if str(cli_dir) not in sys.path:
    sys.path.insert(0, str(cli_dir))

from backend_spec.detector.ecosystem_detector import (
    detect_ecosystem,
    get_ecosystem_signature,
)


class TestEcosystemDetector(unittest.TestCase):
    def setUp(self):
        self.test_dir = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.test_dir, ignore_errors=True)

    def test_greenfield_detection(self):
        result = detect_ecosystem(self.test_dir)
        self.assertEqual(result["mode"], "greenfield")
        self.assertEqual(result["project_state"], "empty")
        self.assertFalse(result["is_fresh_scaffold"])
        self.assertIsNone(result["detected"])

    def test_brownfield_node_detection(self):
        (self.test_dir / "package.json").write_text(
            '{"name": "test", "version": "1.0.0"}', encoding="utf-8"
        )
        result = detect_ecosystem(self.test_dir)
        self.assertEqual(result["mode"], "brownfield")
        self.assertEqual(result["detected"]["ecosystem"], "node")
        self.assertEqual(result["detected"]["src_ext"], ".ts")

    def test_brownfield_python_detection(self):
        (self.test_dir / "pyproject.toml").write_text(
            '[project]\nversion = "2.1.0"', encoding="utf-8"
        )
        result = detect_ecosystem(self.test_dir)
        self.assertEqual(result["mode"], "brownfield")
        self.assertEqual(result["detected"]["ecosystem"], "python")
        self.assertEqual(result["detected"]["src_ext"], ".py")

    def test_brownfield_go_uses_version_file(self):
        (self.test_dir / "go.mod").write_text(
            "module github.com/acme/payments\n\ngo 1.22\n", encoding="utf-8"
        )
        result = detect_ecosystem(self.test_dir)
        self.assertEqual(result["mode"], "brownfield")
        self.assertEqual(result["detected"]["ecosystem"], "go")
        self.assertEqual(result["detected"]["version_file"], "VERSION")
        self.assertEqual(result["detected"]["format"], "plain")

    def test_fresh_scaffold_vs_real_brownfield(self):
        py_scaf = self.test_dir / "py-scaffold"
        py_scaf.mkdir()
        (py_scaf / "pyproject.toml").write_text('[project]\nname = "svc"\nversion = "0.1.0"\n', encoding="utf-8")
        (py_scaf / "main.py").write_text("print('hello')\n", encoding="utf-8")

        det_scaf = detect_ecosystem(py_scaf)
        self.assertEqual(det_scaf["mode"], "brownfield")
        self.assertEqual(det_scaf["project_state"], "scaffold")
        self.assertTrue(det_scaf["is_fresh_scaffold"])

        # Añadir módulo de dominio real -> pasa a brownfield real
        (py_scaf / "src" / "modules" / "orders").mkdir(parents=True)
        (py_scaf / "src" / "modules" / "orders" / "service.py").write_text("def create(): pass\n", encoding="utf-8")
        det_real = detect_ecosystem(py_scaf)
        self.assertEqual(det_real["project_state"], "brownfield")
        self.assertFalse(det_real["is_fresh_scaffold"])

    def test_dotnet_signature_helper(self):
        dotnet_sig = get_ecosystem_signature("dotnet")
        self.assertEqual(dotnet_sig["ecosystem"], "dotnet")
        self.assertEqual(dotnet_sig["src_ext"], ".cs")
        self.assertEqual(dotnet_sig["format"], "xml")
        with self.assertRaises(ValueError):
            get_ecosystem_signature("unknown-stack")


if __name__ == "__main__":
    unittest.main()
