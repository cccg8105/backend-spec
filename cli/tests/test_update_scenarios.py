import io
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

cli_dir = Path(__file__).resolve().parent.parent
if str(cli_dir) not in sys.path:
    sys.path.insert(0, str(cli_dir))

from backend_spec import __version__
from backend_spec.commands.check_cmd import run_check
from backend_spec.commands.init_cmd import run_init
from backend_spec.commands.update_cmd import run_update


class TestUpdateScenarios(unittest.TestCase):
    def setUp(self):
        self.test_dir = Path(tempfile.mkdtemp())
        # Mock package.json y .git
        (self.test_dir / "package.json").write_text(
            '{\n  "name": "update-test-api",\n  "version": "1.0.0"\n}\n', encoding="utf-8"
        )
        (self.test_dir / ".git").mkdir()

    def tearDown(self):
        shutil.rmtree(self.test_dir, ignore_errors=True)

    def test_scenario_1_standard_update_protects_docs(self):
        """Escenario 1: Actualizar framework no modifica ni sobrescribe jamás docs/ viva."""
        run_init(self.test_dir, harness="antigravity")

        db_model = self.test_dir / "docs" / "technical" / "database-model.md"
        custom_user_doc = (
            "---\nartifact_type: database-model\n---\n"
            "# Mi Modelo de Base de Datos Real\n\n"
            "```mermaid\nerDiagram\n  CUSTOM_USER_TABLE {\n    uuid id PK\n  }\n```\n"
        )
        db_model.write_text(custom_user_doc, encoding="utf-8")

        pending_file = self.test_dir / "docs" / "backlog" / "pending.md"
        custom_pending = (
            "# Backlog Vivo con Tareas Reales\n\n"
            "### [REQ-CUSTOM-001] Tarea de usuario\n"
            "- **Prioridad:** P2\n"
            "- **Tipo:** Hotfix / Fix (PATCH - Fast-Track)\n"
            "- **Versión Objetivo:** `v1.0.0`\n"
            "- **Referencia Funcional:** `N/A (PATCH / Fast-Track)`\n"
            "- **Referencia Técnica:** `docs/technical/component-design.md`\n\n"
            "#### Fronteras y Artefactos:\n"
            "- **Artefactos a Modificar / Crear:**\n"
            "  - `src/custom.ts` [NEW]\n"
            "- **Restricciones:**\n"
            "  - Ninguna\n\n"
            "#### Criterios de Aceptación:\n"
            "- [ ] Completar tarea\n"
        )
        pending_file.write_text(custom_pending, encoding="utf-8")

        # Corromper o desactualizar una plantilla en .spec/templates/
        uc_tmpl = self.test_dir / ".spec" / "templates" / "_template_use_case.md"
        uc_tmpl.write_text("# Plantilla vieja desactualizada\n", encoding="utf-8")

        # Ejecutar update
        ok = run_update(self.test_dir)
        self.assertTrue(ok)

        # La plantilla en .spec/templates/ se refrescó con la última versión del framework
        self.assertIn("UC-[DOMINIO]-[ID]", uc_tmpl.read_text(encoding="utf-8"))

        # Pero los documentos vivos en docs/ se mantuvieron 100% idénticos
        self.assertEqual(db_model.read_text(encoding="utf-8"), custom_user_doc)
        self.assertEqual(pending_file.read_text(encoding="utf-8"), custom_pending)

    def test_scenario_2_legacy_v0_migration(self):
        """Escenario 2: Migrar proyecto legado v0.x eliminando _template_* de docs/ y añadiendo api-contracts.md."""
        docs_dir = self.test_dir / "docs"
        tech_dir = docs_dir / "technical"
        func_dir = docs_dir / "functional"
        backlog_dir = docs_dir / "backlog"

        tech_dir.mkdir(parents=True, exist_ok=True)
        func_dir.mkdir(parents=True, exist_ok=True)
        backlog_dir.mkdir(parents=True, exist_ok=True)

        # Archivos legados v0.x dentro de docs/
        (tech_dir / "_template_database.md").write_text("# legacy template\n", encoding="utf-8")
        (func_dir / "ocl-guidelines.md").write_text("# legacy ocl\n", encoding="utf-8")
        (tech_dir / "database-model.md").write_text(
            "---\nartifact_type: database-model\n---\n# DB\n", encoding="utf-8"
        )
        (tech_dir / "component-design.md").write_text(
            "---\nartifact_type: component-design\n---\n# Components\n", encoding="utf-8"
        )
        (tech_dir / "tech-stack.md").write_text(
            "---\nartifact_type: tech-stack\n---\n# Tech Stack\n", encoding="utf-8"
        )
        (tech_dir / "deployment-strategy.md").write_text(
            "---\nartifact_type: deployment-strategy\n---\n# Deployment\n", encoding="utf-8"
        )
        (tech_dir / "index.md").write_text(
            "# Indice Tecnico\n\n| Artefacto | Archivo |\n| :--- | :--- |\n| Modelo | [database-model.md](./database-model.md) |\n",
            encoding="utf-8",
        )
        (func_dir / "index.md").write_text("# Indice Funcional\n", encoding="utf-8")
        (backlog_dir / "pending.md").write_text("# Pending\n", encoding="utf-8")
        (backlog_dir / "index.md").write_text("# Backlog Index\n", encoding="utf-8")
        (backlog_dir / "changelog.md").write_text("# Changelog\n", encoding="utf-8")

        spec_dir = self.test_dir / ".spec"
        spec_dir.mkdir(parents=True, exist_ok=True)
        (spec_dir / "config.yaml").write_text(
            'version: "0.1.0"\nproject_name: "legacy-app"\ncurrent_version: "1.0.0"\npaths:\n  backlog: "docs/backlog"\n',
            encoding="utf-8",
        )

        ok = run_update(self.test_dir)
        self.assertTrue(ok)

        # Plantillas legadas eliminadas de docs/
        self.assertFalse((tech_dir / "_template_database.md").exists())
        self.assertFalse((func_dir / "ocl-guidelines.md").exists())

        # Nuevo pilar api-contracts.md creado
        self.assertTrue((tech_dir / "api-contracts.md").exists())
        self.assertIn("api-contracts.md", (tech_dir / "index.md").read_text(encoding="utf-8"))

        # Blueprints creados en .spec/templates/
        self.assertTrue((spec_dir / "templates" / "_template_use_case.md").exists())
        self.assertTrue((spec_dir / "templates" / "ocl-guidelines.md").exists())

        # Config actualizado a la versión vigente del framework
        cfg = (spec_dir / "config.yaml").read_text(encoding="utf-8")
        self.assertIn(f'version: "{__version__}"', cfg)
        self.assertIn('templates: ".spec/templates"', cfg)

        # Buzón audit-proposals.md creado en docs/backlog/
        self.assertTrue((self.test_dir / "docs" / "backlog" / "audit-proposals.md").exists())

        self.assertTrue(run_check(self.test_dir))

    def test_scenario_3_custom_user_rules_and_graphifyignore_preserved(self):
        """Escenario 3: Preservar reglas propias en CLAUDE.md y patrones en .graphifyignore."""
        run_init(self.test_dir, harness="claude")

        claude_file = self.test_dir / "CLAUDE.md"
        claude_initial = claude_file.read_text(encoding="utf-8")
        user_custom_rule = (
            "\n\n# Directivas Propias del Proyecto\n"
            "- Prohibido hacer commits directos a main sin PR previo.\n"
            "- Todos los logs deben usar prefijo [PAYMENT-CORE].\n"
        )
        claude_file.write_text(claude_initial + user_custom_rule, encoding="utf-8")

        graphify_file = self.test_dir / ".graphifyignore"
        user_ignore_pattern = "\n# Ignorar carpeta secreta de tokens\nsecret-tokens-vault/\n"
        graphify_file.write_text(graphify_file.read_text(encoding="utf-8") + user_ignore_pattern, encoding="utf-8")

        ok = run_update(self.test_dir)
        self.assertTrue(ok)

        # Verificar que el bloque gestionado de backend-spec existe
        claude_updated = claude_file.read_text(encoding="utf-8")
        self.assertIn("<!-- BACKEND-SPEC:START -->", claude_updated)
        self.assertIn("<!-- BACKEND-SPEC:END -->", claude_updated)

        # Y que las reglas propias del usuario se conservaron intactas
        self.assertIn("Directivas Propias del Proyecto", claude_updated)
        self.assertIn("secret-tokens-vault/", graphify_file.read_text(encoding="utf-8"))

    def test_scenario_4_selective_harness_autodetection_and_expansion(self):
        """Escenario 4: Auto-detectar solo los harnesses existentes y permitir expandir con --harness."""
        run_init(self.test_dir, harness="claude")
        self.assertTrue((self.test_dir / "CLAUDE.md").exists())
        self.assertFalse((self.test_dir / ".cursor").exists())

        # Update sin banderas -> solo actualiza claude, no crea cursor
        ok = run_update(self.test_dir)
        self.assertTrue(ok)
        self.assertFalse((self.test_dir / ".cursor").exists())

        # Update con --harness cursor -> añade Cursor al proyecto
        ok2 = run_update(self.test_dir, harness="cursor")
        self.assertTrue(ok2)
        self.assertTrue((self.test_dir / ".cursor" / "rules" / "backend-spec.mdc").exists())
        self.assertTrue((self.test_dir / ".cursor" / "commands" / "spec-plan.md").exists())

    def test_scenario_5_dry_run_makes_zero_disk_changes(self):
        """Escenario 5: Modo --dry-run previsualiza sin modificar ningún archivo en disco."""
        run_init(self.test_dir, harness="windsurf")
        bp_file = self.test_dir / ".spec" / "templates" / "_template_use_case.md"
        bp_file.unlink()
        self.assertFalse(bp_file.exists())

        ok = run_update(self.test_dir, dry_run=True)
        self.assertTrue(ok)

        # En dry-run el archivo borrado no debe ser recreado físicamente
        self.assertFalse(bp_file.exists())

    def test_scenario_6_foreign_pre_commit_hook_preserved(self):
        """Escenario 6: Si existe un hook pre-commit de otra herramienta, inyectar el bloque sin destruirlo."""
        hook_path = self.test_dir / ".git" / "hooks" / "pre-commit"
        hook_path.parent.mkdir(parents=True, exist_ok=True)
        foreign_hook = "#!/bin/sh\n\necho 'Ejecutando ESLint pre-commit'\nnpm run lint\nexit 0\n"
        hook_path.write_text(foreign_hook, encoding="utf-8")

        run_init(self.test_dir, harness="antigravity")
        ok = run_update(self.test_dir)
        self.assertTrue(ok)

        updated_hook = hook_path.read_text(encoding="utf-8")
        # Ambos deben coexistir
        self.assertIn("npm run lint", updated_hook)
        self.assertIn("# BACKEND-SPEC:START", updated_hook)
        self.assertIn("backend-spec check --staged", updated_hook)

    def test_scenario_7_update_refresh_stack_from_empty_init(self):
        """Escenario 7: Init en carpeta vacía con --ecosystem seguido de manifiesto + update --refresh-stack."""
        empty_proj = self.test_dir / "zero-file-py"
        empty_proj.mkdir()

        run_init(empty_proj, harness="antigravity", ecosystem="python", mode="greenfield")
        cfg_before = (empty_proj / ".spec" / "config.yaml").read_text(encoding="utf-8")
        self.assertIn('ecosystem: "python"', cfg_before)
        self.assertIn('current_version: "0.1.0"', cfg_before)

        # Crear posteriormente pyproject.toml con dependencias reales
        (empty_proj / "pyproject.toml").write_text(
            '[project]\nname = "zero-file-py"\nversion = "0.2.0"\n'
            'dependencies = ["fastapi>=0.115.0", "sqlalchemy>=2.0.0", "pytest>=8.0.0"]\n',
            encoding="utf-8",
        )

        # dry-run no modifica disco
        ok_dry = run_update(empty_proj, dry_run=True, refresh_stack=True)
        self.assertTrue(ok_dry)
        tech_stack_file = empty_proj / "docs" / "technical" / "tech-stack.md"
        self.assertNotIn("| **Framework Backend** | FastAPI |", tech_stack_file.read_text(encoding="utf-8"))
        self.assertIn('current_version: "0.1.0"', (empty_proj / ".spec" / "config.yaml").read_text(encoding="utf-8"))

        # refresh real actualiza .spec/config.yaml y tech-stack.md sin dañar docs vivas
        ok_real = run_update(empty_proj, dry_run=False, refresh_stack=True)
        self.assertTrue(ok_real)

        tech_after = tech_stack_file.read_text(encoding="utf-8")
        self.assertIn("| **Framework Backend** | FastAPI |", tech_after)
        self.assertIn("SQLAlchemy", tech_after)
        self.assertIn("Pytest", tech_after)
        self.assertIn("v0.2.0", tech_after)

        cfg_after = (empty_proj / ".spec" / "config.yaml").read_text(encoding="utf-8")
        self.assertIn('current_version: "0.2.0"', cfg_after)
        self.assertIn('current_milestone: "v0.3.0"', cfg_after)
        self.assertTrue(run_check(empty_proj))

    def test_scenario_8_ci_github_opt_in_and_preservation(self):
        """Escenario 8: --ci none por defecto, --ci github opt-in, dry-run y preservacion de custom."""
        # 1. init sin --ci no crea .github/workflows
        proj_default = self.test_dir / "proj-default"
        proj_default.mkdir()
        run_init(proj_default, harness="antigravity")
        self.assertFalse((proj_default / ".github").exists())

        # 2. init --ci github instala workflow gestionado pineado a @v{__version__}
        proj_ci = self.test_dir / "proj-ci"
        proj_ci.mkdir()
        run_init(proj_ci, harness="antigravity", ci="github")
        wf_path = proj_ci / ".github" / "workflows" / "backend-spec-check.yml"
        self.assertTrue(wf_path.exists())
        wf_txt = wf_path.read_text(encoding="utf-8")
        self.assertIn("# BACKEND-SPEC-CI-MANAGED", wf_txt)
        self.assertIn(f"@v{__version__}", wf_txt)

        # 3. update --ci github --dry-run en proj_default no crea archivo en disco
        self.assertTrue(run_update(proj_default, dry_run=True, ci="github"))
        self.assertFalse((proj_default / ".github" / "workflows" / "backend-spec-check.yml").exists())

        # 4. update --ci github respeta otro workflow existente (ci.yml)
        user_ci = proj_default / ".github" / "workflows" / "ci.yml"
        user_ci.parent.mkdir(parents=True, exist_ok=True)
        user_ci.write_text("name: Custom App CI\n", encoding="utf-8")

        self.assertTrue(run_update(proj_default, dry_run=False, ci="github"))
        managed_wf = proj_default / ".github" / "workflows" / "backend-spec-check.yml"
        self.assertTrue(managed_wf.exists())
        self.assertEqual(user_ci.read_text(encoding="utf-8"), "name: Custom App CI\n")

        # 5. Si el usuario retira el marcador gestionado, update preserva el archivo personalizado
        custom_body = "name: My Customized Spec Check\n"
        managed_wf.write_text(custom_body, encoding="utf-8")
        self.assertTrue(run_update(proj_default, dry_run=False, ci="github"))
        self.assertEqual(managed_wf.read_text(encoding="utf-8"), custom_body)

    def test_scenario_9_antigravity_legacy_gemini_to_agents_migration(self):
        """Escenario 9: Migra .gemini/ legado a .agents/ preservando reglas y archivos del usuario."""
        proj = self.test_dir / "legacy-antigravity"
        proj.mkdir()
        (proj / "package.json").write_text(
            '{\n  "name": "legacy-ag-api",\n  "version": "1.0.0"\n}\n', encoding="utf-8"
        )
        run_init(proj, harness="antigravity")

        # Simular proyecto creado antes de la migración a .agents/
        shutil.move(str(proj / ".agents"), str(proj / ".gemini"))
        self.assertFalse((proj / ".agents").exists())

        legacy_rule = proj / ".gemini" / "rules" / "backend-spec.md"
        user_rule_tail = "\n\n# Regla Propia de Antigravity\n- Mantener respuestas en español.\n"
        legacy_rule.write_text(
            legacy_rule.read_text(encoding="utf-8") + user_rule_tail, encoding="utf-8"
        )

        # Añadir archivo de usuario ajeno en .gemini/rules/
        custom_file = proj / ".gemini" / "rules" / "custom.md"
        custom_content = "# Regla ajena al framework\n"
        custom_file.write_text(custom_content, encoding="utf-8")

        # 1. Dry-run: cero cambios en disco y registra mensajes [DRY-RUN]
        buf = io.StringIO()
        with redirect_stdout(buf):
            ok_dry = run_update(proj, dry_run=True)
        self.assertTrue(ok_dry)
        dry_output = buf.getvalue()
        self.assertIn("[DRY-RUN]", dry_output)
        self.assertIn(".gemini/rules/backend-spec.md -> .agents/rules/backend-spec.md", dry_output)
        self.assertFalse((proj / ".agents").exists())
        self.assertTrue(legacy_rule.exists())
        self.assertTrue((proj / ".gemini" / "skills" / "backend-spec" / "SKILL.md").exists())

        # 2. Update real: migra a .agents/, preserva texto fuera de marcadores y custom.md
        ok_real = run_update(proj, dry_run=False)
        self.assertTrue(ok_real)

        new_rule = proj / ".agents" / "rules" / "backend-spec.md"
        self.assertTrue(new_rule.exists())
        new_rule_text = new_rule.read_text(encoding="utf-8")
        self.assertIn("<!-- BACKEND-SPEC:START -->", new_rule_text)
        self.assertIn("<!-- BACKEND-SPEC:END -->", new_rule_text)
        self.assertIn(".agents/skills/backend-deploy/SKILL.md", new_rule_text)
        self.assertIn("Regla Propia de Antigravity", new_rule_text)

        self.assertTrue((proj / ".agents" / "skills" / "backend-spec" / "SKILL.md").exists())
        self.assertTrue((proj / ".agents" / "skills" / "backend-spec-bootstrap" / "SKILL.md").exists())
        self.assertTrue((proj / ".agents" / "skills" / "backend-deploy" / "SKILL.md").exists())

        self.assertFalse(legacy_rule.exists())
        self.assertFalse((proj / ".gemini" / "skills").exists())
        self.assertTrue(custom_file.exists())
        self.assertEqual(custom_file.read_text(encoding="utf-8"), custom_content)

        # 3. Proyecto sin archivos ajenos: poda .gemini/rules, .gemini/skills y .gemini por completo
        clean_proj = self.test_dir / "legacy-antigravity-clean"
        clean_proj.mkdir()
        (clean_proj / "package.json").write_text(
            '{\n  "name": "legacy-ag-clean",\n  "version": "1.0.0"\n}\n', encoding="utf-8"
        )
        run_init(clean_proj, harness="antigravity")
        shutil.move(str(clean_proj / ".agents"), str(clean_proj / ".gemini"))

        self.assertTrue(run_update(clean_proj, dry_run=False))
        self.assertTrue((clean_proj / ".agents" / "rules" / "backend-spec.md").exists())
        self.assertTrue((clean_proj / ".agents" / "skills" / "backend-spec" / "SKILL.md").exists())
        self.assertFalse((clean_proj / ".gemini").exists())


if __name__ == "__main__":
    unittest.main()
