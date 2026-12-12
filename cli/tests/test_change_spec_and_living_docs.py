import contextlib
import io
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

CLI_DIR = Path(__file__).resolve().parent.parent
if str(CLI_DIR) not in sys.path:
    sys.path.insert(0, str(CLI_DIR))

from backend_spec.commands.check_cmd import run_check
from backend_spec.commands.init_cmd import run_init
from backend_spec.commands.new_req_cmd import run_new_req
from backend_spec.commands.resolve_cmd import run_resolve
from backend_spec.commands.sync_index_cmd import run_sync_index
from backend_spec.validator.schema_validator import (
    extract_requirement_data,
    load_json_schema,
    validate_against_schema,
)


def _write_uc(project_root: Path, rel_path: str, uc_id: str, title: str, domain: str = "core") -> Path:
    target = project_root / rel_path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        f"""---
id: {uc_id}
title: "{title}"
domain: {domain}
actor: Usuario API
status: "Activo"
trigger: "POST /api/v1/{domain}"
ocl_applied: false
---

# {uc_id}: {title}

- **Dominio:** `{domain}`
- **Actor Principal:** `Usuario API`
- **Disparador (Trigger):** `POST /api/v1/{domain}`

```mermaid
flowchart TD
    A["Inicio"] --> B["Fin"]
```
""",
        encoding="utf-8",
    )
    return target


class TestChangeSpecAndLivingDocs(unittest.TestCase):
    def setUp(self):
        self.test_dir = Path(tempfile.mkdtemp())
        (self.test_dir / "package.json").write_text(
            '{\n  "name": "change-spec-api",\n  "version": "1.0.0"\n}\n',
            encoding="utf-8",
        )
        (self.test_dir / ".git").mkdir()
        run_init(self.test_dir, harness="antigravity", versioning="semver")

    def tearDown(self):
        shutil.rmtree(self.test_dir, ignore_errors=True)

    def test_schema_and_extract_change_spec(self):
        req_schema = load_json_schema("requirement.schema.json")
        self.assertIsNotNone(req_schema)

        block_with_cs = """### [REQ-CORE-001] Crear pedido
- **Prioridad:** P1
- **Tipo:** Feature (MINOR)
- **Versión Objetivo:** `v1.1.0`
- **Referencia Funcional:** `docs/functional/use-cases/UC-CORE-001.md`
- **Referencia Técnica:** `docs/technical/component-design.md`
- **Detalle de Cambio:** `docs/backlog/changes/REQ-CORE-001.md`

#### Fronteras y Artefactos:
- **Artefactos a Modificar / Crear:**
  - `src/orders.ts` [NEW]
- **Restricciones:**
  - Ninguna

#### Criterios de Aceptación:
- [ ] Prueba verde
"""
        data_with_cs = extract_requirement_data(block_with_cs)
        self.assertEqual(data_with_cs["references"]["change_spec"], "docs/backlog/changes/REQ-CORE-001.md")
        self.assertEqual(validate_against_schema(data_with_cs, req_schema), [])

        block_na_cs = block_with_cs.replace(
            "`docs/backlog/changes/REQ-CORE-001.md`", "`N/A (PATCH)`"
        )
        self.assertEqual(extract_requirement_data(block_na_cs)["references"]["change_spec"], "")

        block_empty_cs = block_with_cs.replace(
            "- **Detalle de Cambio:** `docs/backlog/changes/REQ-CORE-001.md`\n", ""
        )
        data_no_cs = extract_requirement_data(block_empty_cs)
        self.assertEqual(data_no_cs["references"]["change_spec"], "")
        self.assertEqual(validate_against_schema(data_no_cs, req_schema), [])

    def test_new_req_with_change_spec_template_and_no_overwrite(self):
        tmpl = self.test_dir / ".spec" / "templates" / "_template_change_spec.md"
        self.assertTrue(tmpl.is_file())

        uc_rel = "docs/functional/use-cases/UC-BILL-001-charge.md"
        _write_uc(self.test_dir, uc_rel, "UC-BILL-001", "Cobrar orden", domain="billing")
        run_sync_index(self.test_dir)

        req1 = run_new_req(
            self.test_dir,
            title="Cobro idempotente",
            domain="billing",
            priority="P1",
            impact="MINOR",
            uc_ref=uc_rel,
            with_change_spec=True,
        )
        self.assertEqual(req1, "REQ-BILLING-001")
        cs1 = self.test_dir / "docs" / "backlog" / "changes" / "REQ-BILLING-001.md"
        self.assertTrue(cs1.is_file())
        cs1_text = cs1.read_text(encoding="utf-8")
        self.assertIn("CHG-REQ-BILLING-001", cs1_text)
        self.assertIn("## 1. Contexto y Objetivo / Diagnostico (/diagnose)", cs1_text)
        self.assertIn("## 2. Impacto en Documentos Vivos (Delta)", cs1_text)
        self.assertIn("## 3. Diseno Tactico y Plan Paso a Paso", cs1_text)
        self.assertIn("## 4. Plan de Pruebas y Riesgos", cs1_text)
        self.assertTrue(run_check(self.test_dir, strict_backlog=True))

        # Si el archivo ya existe previamente, --with-change-spec no debe sobrescribirlo
        cs2 = self.test_dir / "docs" / "backlog" / "changes" / "REQ-BILLING-002.md"
        cs2.parent.mkdir(parents=True, exist_ok=True)
        custom_cs = "# Detalle personalizado previo\n"
        cs2.write_text(custom_cs, encoding="utf-8")

        env = os.environ.copy()
        env["PYTHONPATH"] = str(CLI_DIR) + os.pathsep + env.get("PYTHONPATH", "")
        proc = subprocess.run(
            [
                sys.executable,
                "-m",
                "backend_spec",
                "req:new",
                "Reembolso parcial",
                "--domain",
                "billing",
                "--impact",
                "MINOR",
                "--uc",
                uc_rel,
                "--with-change-spec",
                "--dir",
                str(self.test_dir),
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=env,
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stderr + proc.stdout)
        self.assertEqual(cs2.read_text(encoding="utf-8"), custom_cs)
        pending_text = (self.test_dir / "docs" / "backlog" / "pending.md").read_text(encoding="utf-8")
        self.assertIn("- **Detalle de Cambio:** `docs/backlog/changes/REQ-BILLING-002.md`", pending_text)

    def test_check_strict_change_spec_policy(self):
        uc_rel = "docs/functional/use-cases/UC-CORE-001-flow.md"
        _write_uc(self.test_dir, uc_rel, "UC-CORE-001", "Flujo principal")
        run_sync_index(self.test_dir)

        # 1. MINOR sin Detalle de Cambio falla run_check
        req_minor = run_new_req(
            self.test_dir,
            title="Feature sin change spec",
            domain="core",
            impact="MINOR",
            uc_ref=uc_rel,
            with_change_spec=False,
        )
        self.assertEqual(req_minor, "REQ-CORE-001")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            ok_missing = run_check(self.test_dir)
        self.assertFalse(ok_missing)
        self.assertIn("--with-change-spec", buf.getvalue())

        # 2. MAJOR sin Detalle de Cambio tambien falla run_check
        pending_path = self.test_dir / "docs" / "backlog" / "pending.md"
        pending_path.write_text(
            pending_path.read_text(encoding="utf-8").replace("Feature (MINOR)", "Feature (MAJOR)"),
            encoding="utf-8",
        )
        self.assertFalse(run_check(self.test_dir))

        # 3. Enlazar Detalle de Cambio inexistente falla run_check
        pending_path.write_text(
            pending_path.read_text(encoding="utf-8").replace(
                "- **Referencia Técnica:** `docs/technical/component-design.md`, `docs/technical/api-contracts.md`",
                "- **Referencia Técnica:** `docs/technical/component-design.md`, `docs/technical/api-contracts.md`\n"
                "- **Detalle de Cambio:** `docs/backlog/changes/REQ-CORE-001.md`",
            ),
            encoding="utf-8",
        )
        self.assertFalse(run_check(self.test_dir))

        # 4. Detalle de Cambio con enlace Markdown roto falla run_check
        cs_path = self.test_dir / "docs" / "backlog" / "changes" / "REQ-CORE-001.md"
        cs_path.parent.mkdir(parents=True, exist_ok=True)
        cs_path.write_text("# Detalle\n\nVer [roto](./no-existe.md).\n", encoding="utf-8")
        self.assertFalse(run_check(self.test_dir))

        # 5. Detalle de Cambio valido pasa run_check
        cs_path.write_text("# Detalle\n\nSin enlaces rotos.\n", encoding="utf-8")
        self.assertTrue(run_check(self.test_dir))

        # 6. PATCH sin Detalle de Cambio pasa run_check; PATCH con Detalle de Cambio inexistente falla
        req_patch = run_new_req(
            self.test_dir,
            title="Fix interno rapido",
            domain="core",
            impact="PATCH",
            with_change_spec=False,
        )
        self.assertEqual(req_patch, "REQ-CORE-002")
        self.assertTrue(run_check(self.test_dir))

    def test_patch_preserves_explicit_uc_and_pre_resolve_checklist(self):
        uc_rel = "docs/functional/use-cases/UC-AUTH-001-login.md"
        _write_uc(self.test_dir, uc_rel, "UC-AUTH-001", "Login seguro", domain="auth")
        run_sync_index(self.test_dir)

        # PATCH con --uc explicito conserva la referencia funcional (no sobreescribe con N/A)
        req_patch_uc = run_new_req(
            self.test_dir,
            title="Manejar token revocado en login",
            domain="auth",
            impact="PATCH",
            uc_ref=uc_rel,
            with_change_spec=True,
        )
        self.assertEqual(req_patch_uc, "REQ-AUTH-001")
        pending_text = (self.test_dir / "docs" / "backlog" / "pending.md").read_text(encoding="utf-8")
        self.assertIn(f"- **Referencia Funcional:** `{uc_rel}`", pending_text)
        self.assertIn("- **Detalle de Cambio:** `docs/backlog/changes/REQ-AUTH-001.md`", pending_text)
        self.assertTrue(run_check(self.test_dir, strict_backlog=True))

        # Resolve imprime ambos checklists Pre-Resolve y conserva Detalle de Cambio en changelog.md
        buf_with_uc = io.StringIO()
        with contextlib.redirect_stdout(buf_with_uc):
            self.assertTrue(run_resolve(self.test_dir, req_patch_uc))
        out_with_uc = buf_with_uc.getvalue()
        self.assertIn("Checklist Pre-Resolve (Documentos Vivos Funcionales a confirmar/enriquecer):", out_with_uc)
        self.assertIn(uc_rel, out_with_uc)
        self.assertIn("Checklist Pre-Resolve (Referencias Tecnicas a confirmar/actualizar):", out_with_uc)

        changelog_text = (self.test_dir / "docs" / "backlog" / "changelog.md").read_text(encoding="utf-8")
        self.assertIn("- **Detalle de Cambio:** `docs/backlog/changes/REQ-AUTH-001.md`", changelog_text)

        # PATCH con N/A omite el checklist funcional en Pre-Resolve
        req_patch_na = run_new_req(
            self.test_dir,
            title="Ajustar log interno",
            domain="auth",
            impact="PATCH",
        )
        buf_na = io.StringIO()
        with contextlib.redirect_stdout(buf_na):
            self.assertTrue(run_resolve(self.test_dir, req_patch_na))
        out_na = buf_na.getvalue()
        self.assertNotIn("Documentos Vivos Funcionales a confirmar/enriquecer", out_na)
        self.assertIn("Checklist Pre-Resolve (Referencias Tecnicas a confirmar/actualizar):", out_na)


if __name__ == "__main__":
    unittest.main()
