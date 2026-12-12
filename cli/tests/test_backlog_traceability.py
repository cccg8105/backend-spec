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
from backend_spec.commands.new_req_cmd import _insert_req_under_milestone, run_new_req
from backend_spec.commands.resolve_cmd import run_resolve
from backend_spec.commands.sync_index_cmd import run_sync_index


def _write_valid_uc(
    project_root: Path,
    rel_path: str,
    uc_id: str,
    title: str,
    domain: str = "core",
    status: str = "Activo",
) -> Path:
    target = project_root / rel_path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        f"""---
id: {uc_id}
title: "{title}"
domain: {domain}
actor: Usuario API
status: "{status}"
trigger: "POST /api/v1/{domain}"
ocl_applied: false
---

# {uc_id}: {title}

- **Dominio:** `{domain}`
- **Actor Principal:** `Usuario API`
- **Disparador (Trigger):** `POST /api/v1/{domain}`

```mermaid
flowchart TD
    A[Inicio] --> B[Fin]
```
""",
        encoding="utf-8",
    )
    return target


class TestBacklogTraceability(unittest.TestCase):
    def setUp(self):
        self.test_dir = Path(tempfile.mkdtemp())
        (self.test_dir / "package.json").write_text(
            '{\n  "name": "traceability-api",\n  "version": "0.1.0"\n}\n',
            encoding="utf-8",
        )
        (self.test_dir / ".git").mkdir()
        run_init(self.test_dir, harness="antigravity", versioning="semver")

    def tearDown(self):
        shutil.rmtree(self.test_dir, ignore_errors=True)

    def test_insert_req_under_milestone_groups_and_cleans_placeholder(self):
        pending_initial = (
            "# Backlog\n\n---\n\n"
            "## Milestone v0.2.0\n\n"
            "*(Sin requerimientos pendientes en este milestone)*\n\n"
            "---\n\n"
            "## Milestone v0.3.0\n\n"
            "### [REQ-CORE-099] Existente en 0.3.0\n"
        )
        block_020 = "### [REQ-CORE-001] Nuevo MVP\n- **Prioridad:** P1\n"
        res1 = _insert_req_under_milestone(pending_initial, block_020, "0.2.0")

        self.assertNotIn("*(Sin requerimientos pendientes", res1)
        pos_m020 = res1.index("## Milestone v0.2.0")
        pos_req001 = res1.index("### [REQ-CORE-001] Nuevo MVP")
        pos_m030 = res1.index("## Milestone v0.3.0")
        self.assertTrue(pos_m020 < pos_req001 < pos_m030)

        # Agregar un nuevo milestone v0.4.0 que no existe
        block_040 = "### [REQ-CORE-002] Futuro\n- **Prioridad:** P2\n"
        res2 = _insert_req_under_milestone(res1, block_040, "v0.4.0")
        self.assertIn("## Milestone v0.4.0", res2)
        self.assertGreater(
            res2.index("### [REQ-CORE-002] Futuro"),
            res2.index("## Milestone v0.4.0"),
        )

    def test_sync_index_filters_fenced_blocks_and_sorts_by_semver_priority_id(self):
        uc_a = "docs/functional/use-cases/UC-CORE-001-a.md"
        uc_b = "docs/functional/use-cases/UC-CORE-002-b.md"
        uc_c = "docs/functional/use-cases/UC-AUTH-001-c.md"
        _write_valid_uc(self.test_dir, uc_a, "UC-CORE-001", "Caso A")
        _write_valid_uc(self.test_dir, uc_b, "UC-CORE-002", "Caso B")
        _write_valid_uc(self.test_dir, uc_c, "UC-AUTH-001", "Caso C", domain="auth")

        pending_path = self.test_dir / "docs" / "backlog" / "pending.md"
        pending_path.write_text(
            """# Backlog

```markdown
### [REQ-FAKE-999] Ejemplo dentro de bloque cercado
- **Prioridad:** P1
- **Tipo:** Feature (MINOR)
- **Versión Objetivo:** `v0.1.0`
- **Referencia Funcional:** `docs/functional/use-cases/UC-FAKE-999.md`
```

## Milestone v0.10.0

### [REQ-CORE-002] Tercer orden por SemVer
- **Prioridad:** P1
- **Tipo:** Feature (MINOR)
- **Versión Objetivo:** `v0.10.0`
- **Referencia Funcional:** `docs/functional/use-cases/UC-CORE-002-b.md`
- **Referencia Técnica:** `docs/technical/component-design.md`

#### Fronteras y Artefactos:
- **Artefactos a Modificar / Crear:**
  - `src/b.ts` [NEW]

#### Criterios de Aceptación:
- [ ] Listo

## Milestone v0.2.0

### [REQ-CORE-001] Segundo en v0.2.0 por prioridad P2
- **Prioridad:** P2
- **Tipo:** Feature (MINOR)
- **Versión Objetivo:** `v0.2.0`
- **Referencia Funcional:** `docs/functional/use-cases/UC-CORE-001-a.md`
- **Referencia Técnica:** `docs/technical/component-design.md`

#### Fronteras y Artefactos:
- **Artefactos a Modificar / Crear:**
  - `src/a.ts` [NEW]

#### Criterios de Aceptación:
- [ ] Listo

### [REQ-AUTH-001] Primero en v0.2.0 por prioridad P1
- **Prioridad:** P1
- **Tipo:** Feature (MINOR)
- **Versión Objetivo:** `v0.2.0`
- **Referencia Funcional:** `docs/functional/use-cases/UC-AUTH-001-c.md`
- **Referencia Técnica:** `docs/technical/component-design.md`

#### Fronteras y Artefactos:
- **Artefactos a Modificar / Crear:**
  - `src/c.ts` [NEW]

#### Criterios de Aceptación:
- [ ] Listo
""",
            encoding="utf-8",
        )

        reqs_count, ucs_count = run_sync_index(self.test_dir)
        self.assertEqual(reqs_count, 3)
        self.assertEqual(ucs_count, 3)

        idx_text = (self.test_dir / "docs" / "backlog" / "index.md").read_text(encoding="utf-8")
        self.assertIn("| ID Requerimiento | Título | Version |", idx_text)
        self.assertNotIn("REQ-FAKE-999", idx_text)

        pos_auth = idx_text.index("REQ-AUTH-001")
        pos_core1 = idx_text.index("REQ-CORE-001")
        pos_core2 = idx_text.index("REQ-CORE-002")
        self.assertTrue(pos_auth < pos_core1 < pos_core2)

    def test_inverse_traceability_strict_backlog_and_brownfield_exemption(self):
        uc_orphan = "docs/functional/use-cases/UC-CORE-001-orphan.md"
        uc_asis = "docs/functional/use-cases/UC-LEGACY-001-asis.md"
        _write_valid_uc(self.test_dir, uc_orphan, "UC-CORE-001", "Caso Huerfano")
        _write_valid_uc(
            self.test_dir,
            uc_asis,
            "UC-LEGACY-001",
            "Caso As-Is Legado",
            domain="legacy",
            status="As-Is (Brownfield)",
        )
        run_sync_index(self.test_dir)

        # Con strict_backlog=False: warning pero retorna True
        buf_warn = io.StringIO()
        with contextlib.redirect_stdout(buf_warn):
            ok_default = run_check(self.test_dir, strict_backlog=False)
        self.assertTrue(ok_default)
        out_warn = buf_warn.getvalue()
        self.assertIn("UC-CORE-001", out_warn)
        self.assertNotIn("UC-LEGACY-001", out_warn)

        # Con strict_backlog=True: error y retorna False
        buf_err = io.StringIO()
        with contextlib.redirect_stdout(buf_err):
            ok_strict = run_check(self.test_dir, strict_backlog=True)
        self.assertFalse(ok_strict)
        out_err = buf_err.getvalue()
        self.assertIn("UC-CORE-001", out_err)
        self.assertNotIn("UC-LEGACY-001", out_err)

        # Vincular UC-CORE-001 mediante req:new con --version v0.2.0
        req_id = run_new_req(
            project_root=self.test_dir,
            title="Cubrir caso huerfano",
            domain="core",
            priority="P1",
            impact="MINOR",
            target_version="v0.2.0",
            uc_ref=uc_orphan,
            with_change_spec=True,
        )
        self.assertEqual(req_id, "REQ-CORE-001")
        self.assertTrue(run_check(self.test_dir, strict_backlog=True))

        # Incluso tras resolver hacia changelog.md, sigue cubierto
        self.assertTrue(run_resolve(self.test_dir, "REQ-CORE-001"))
        self.assertTrue(run_check(self.test_dir, strict_backlog=True))

    def test_cli_strict_backlog_flag_end_to_end(self):
        uc_orphan = "docs/functional/use-cases/UC-CORE-005-unlinked.md"
        _write_valid_uc(self.test_dir, uc_orphan, "UC-CORE-005", "Sin Vincular")
        run_sync_index(self.test_dir)

        # Bloque cercado en pending.md no debe contar como cobertura real
        pending_path = self.test_dir / "docs" / "backlog" / "pending.md"
        pending_text = pending_path.read_text(encoding="utf-8")
        pending_path.write_text(
            pending_text
            + "\n```markdown\n- **Referencia Funcional:** `docs/functional/use-cases/UC-CORE-005-unlinked.md`\n```\n",
            encoding="utf-8",
        )

        env = os.environ.copy()
        env["PYTHONPATH"] = str(CLI_DIR) + os.pathsep + env.get("PYTHONPATH", "")
        proc = subprocess.run(
            [
                sys.executable,
                "-m",
                "backend_spec",
                "check",
                "--strict-backlog",
                "--dir",
                str(self.test_dir),
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=env,
        )
        self.assertEqual(proc.returncode, 1)
        self.assertIn("UC-CORE-005", proc.stdout)


if __name__ == "__main__":
    unittest.main()
