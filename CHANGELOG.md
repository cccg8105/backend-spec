# Registro de Cambios (Changelog)

Todos los cambios notables en este proyecto se documentan en este archivo.

El formato se basa en [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y este proyecto se adhiere a [Semantic Versioning 2.0.0](https://semver.org/lang/es/).

---

## Guía de Versionamiento Semántico (SemVer)

Las versiones se estructuran bajo el esquema `MAJOR.MINOR.PATCH`:

- **MAJOR (x.0.0):** Cambios que rompen la compatibilidad hacia atrás (breaking changes). Ejemplos: reestructuración obligatoria de directorios (`.spec/`, `docs/`), cambios en la sintaxis de esquemas JSON que invalidan especificaciones anteriores, eliminación o cambio de argumentos obligatorios en comandos del CLI.
- **MINOR (0.x.0):** Nuevas funcionalidades que mantienen la compatibilidad hacia atrás. Ejemplos: soporte para nuevos harnesses de IA, nuevos comandos en el CLI, adición de detectores de nuevos frameworks o lenguajes, nuevos campos opcionales en esquemas o plantillas.
- **PATCH (0.0.x):** Correcciones de errores y mejoras internas que mantienen la compatibilidad hacia atrás. Ejemplos: corrección de expresiones regulares en el validador, ajustes en mensajes de ayuda, correcciones de enlaces en plantillas, actualización de documentación.

---

## [Unreleased]

### Added
- Sugerencia automática de tags y GitHub Releases al cerrar hitos en `backend-spec resolve` (`cli/backend_spec/commands/resolve_cmd.py`, `[REQ-BACK-CORE-001]`):
  - Emite `[RELEASE-HINT]` con los comandos sugeridos (`git tag -a`, `git push origin main --follow-tags`, `gh release create --generate-notes`) cuando se pasa `--bump` o al resolver el último requerimiento activo de un milestone SemVer `vX.Y.Z`, e informa `[INFO] Quedan N requerimiento(s) activo(s)...` en caso contrario.
  - Instrucciones en `agent-prompts/AGENTS.md`, `agent-prompts/commands/04_execute_requirement.md` y `guides/03-daily-workflow-two-speeds.md` para proponer al usuario la creación del tag y GitHub Release tras el merge a `main` sin ejecutarlos de forma silenciosa.
  - Nueva suite de pruebas `cli/tests/test_release_hint.py`.
- Soporte de backlog `--per-file` (`--multi-file` y `backlog.mode: multi-file` en `.spec/config.yaml`) y sincronización consolidada `<!-- SYNC:ITEMS:START/END -->`:
  - Nuevo flag `--per-file` / `--multi-file` en `backend-spec req:new` (`__main__.py` y `new_req_cmd.py`) para escribir requerimientos en `docs/backlog/items/<REQ-ID>.md` y ejecutar `run_sync_index` automáticamente.
  - Nuevas utilidades `collect_active_requirements()` y `render_pending_items_block()` en `sync_index_cmd.py` para consolidar en `<!-- SYNC:ITEMS:START/END -->` de `docs/backlog/pending.md` los requerimientos de `items/*.md` e inline en `pending.md`, agrupados por `## Milestone vX.Y.Z` en orden SemVer ascendente y con cálculo del impacto máximo agregado (`MAJOR > MINOR > PATCH`).
  - Soporte completo en `resolve_cmd.py` (retiro desde `docs/backlog/items/*.md` o `pending.md` con auto-sync) y `check_cmd.py` (validación de enlaces/esquemas/fronteras en `items/*.md`, `evaluate_guard_path` y detección de desincronización de `SYNC:ITEMS` como `[WARN]` por defecto o `[ERROR]` con `--strict-backlog`).
  - Marcadores `<!-- SYNC:ITEMS:START/END -->` añadidos en `templates/.spec/docs/backlog/pending.md`, documentación actualizada en `agent-prompts/AGENTS.md`, `agent-prompts/commands/03_create_requirement.md`, `templates/.spec/skills/backend-spec/SKILL.md`, `guides/03-daily-workflow-two-speeds.md` y `guides/04-cli-harnesses-and-contracts.md`.
  - Reglas operativas del repositorio en `.agents/rules/repo-workflow.md` y backlog interno del framework en `docs/backlog/{pending,index,changelog}.md`.
  - Nueva suite de pruebas `cli/tests/test_per_file_and_pending_sync.py`.
- Hook `Stop` multi-harness habilitado por defecto (`spec_stop_check.py`) y alineación total de prompts/reglas/workflows al flujo autónomo de 12 pasos:
  - Nuevos scripts idénticos con saltos de línea LF `templates/.spec/hooks/spec_stop_check.py` y `templates/.agents/hooks/spec_stop_check.py` (100% Python `stdlib`, *fail-open*, parser `--format` seguro que nunca sale con código `2` por flags desconocidos, UTF-8 en `stdin`/`stdout`/`stderr`, timeout `12s`, ejecuta `backend-spec check --dir <project_root>` sin `--strict-backlog`).
  - Guardias anti-bucle estrictas (máx. 1 auto-continuación por turno) para **Antigravity** (`continuationActive`, `terminationReason`), **Claude Code** (`stop_hook_active`, `continuationActive`), **Cursor** (`status`, `loop_count >= 1`, `stop_hook_active`) y **Grok Build** (`stop_hook_active`, `continuationActive`), con formato de respuesta nativo (`continue`, `block`, `followup_message`, exit `2` + `stderr`).
  - Nueva clave `hooks.stop_check_enabled: true` en `templates/.spec/config.yaml` y en el config generado por `backend-spec init`.
  - Actualización de manifiestos de hooks (`harnesses/antigravity/hooks.json`, `harnesses/claude/settings.hooks.json`, `harnesses/cursor/hooks.json`, `harnesses/grok/hooks.json`) y fusión JSON segura en `init_cmd.py` / `update_cmd.py` para `PreToolUse`/`preToolUse` y `Stop`/`stop`, preservando hooks y configuraciones ajenas, omitiendo JSON inválido y respetando `--dry-run`.
  - Alineación de `agent-prompts/AGENTS.md`, `agent-prompts/commands/04_execute_requirement.md` (orden corregido `9: Pre-Resolve -> 10: sync && check -> 11: resolve`), `templates/.spec/skills/backend-spec/SKILL.md`, las 4 reglas en `harnesses/`, `templates/.claude/commands/spec-resolve.md` y `templates/.windsurf/workflows/spec-execute.md` con autonomía operativa del agente, `backend-spec sync` en Fast-Track y `graphify update` condicional (`graphify-out/`).
  - Documentación del flujo de 12 pasos (Mermaid `flowchart TD`), hook `Stop`, `hooks.stop_check_enabled` y guardias anti-bucle en `guides/03-daily-workflow-two-speeds.md`, `guides/04-cli-harnesses-and-contracts.md` y `README.md`.
  - Nueva suite de pruebas `cli/tests/test_stop_hook_and_prompt_alignment.py` (igualdad byte a byte LF, E2E de los 4 formatos, anti-bucle, `stop_check_enabled: false`, *fail-open*, merge JSON seguro y pruebas anti-*doc drift*).
- Guardia `PreToolUse` multi-harness de backlog y versión SemVer objetivo (defensa en profundidad de 3 capas: `PreToolUse` -> `pre-commit` -> CI):
  - `evaluate_guard_path()` en `cli/backend_spec/commands/check_cmd.py` y flags `--guard-path` / `--hook-mode {deny,ask,off}` en `backend-spec check`, devolviendo JSON camelCase estricto (`decision` y `reason` opcional) con exit code `0`.
  - Script compartido `templates/.spec/hooks/spec_backlog_guard.py` (sincronizado en `templates/.agents/hooks/spec_backlog_guard.py`, 100% Python stdlib, *fail-open*) con soporte `--format {antigravity,claude,cursor,grok}`, extracción dual `toolCall.args` / `tool_input`, resolución de raíz vía `cwd` / `workspacePaths` / `CLAUDE_PROJECT_DIR` y traducción de salida por harness (incluyendo exit code `2` + `stderr` para Grok Build `deny`).
  - Nuevo 5to harness oficial `grok` en `--harness` (`init` y `update`), `HARNESS_DETECTION_PATHS`, y exclusiones `.grok` / `.grok/` en `bootstrap_cmd.py`, `check_cmd.py` y `ecosystem_detector.py`.
  - Manifiestos y plantillas de hooks en `harnesses/antigravity/hooks.json`, `harnesses/claude/settings.hooks.json`, `harnesses/cursor/hooks.json` y `harnesses/grok/hooks.json`.
  - Instalación y fusión JSON segura en `init` y `update` para Antigravity (`.agents/hooks.json`), Claude Code (`.claude/settings.json` preservando `permissions`, `env`, MCPs y hooks ajenos), Cursor (`.cursor/hooks.json` preservando `"version": 1` y hooks ajenos) y Grok Build (`.grok/hooks/backend-spec-backlog-guard.json`, aviso `/hooks-trust`), respetando `--dry-run` y omitiendo sin sobrescribir archivos con JSON inválido.
  - Sección opcional `hooks.pre_tool_use_mode: "deny"` en `templates/.spec/config.yaml`, tabla de 4 harnesses `PreToolUse` en `guides/03-daily-workflow-two-speeds.md`, `guides/04-cli-harnesses-and-contracts.md` y `README.md`, y suite ampliada `cli/tests/test_pre_tool_use_hook.py`.
- Modelo de **3 Capas** (`Living Specs` en `docs/functional/`, `docs/technical/` + `Backlog` en `docs/backlog/pending.md` + `Detalle de Cambio` inmutable en `docs/backlog/changes/<REQ-ID>.md`): nueva propiedad `references.change_spec` en `schemas/requirement.schema.json`, plantilla `_template_change_spec.md`, flag `--with-change-spec` en `backend-spec req:new`, validación estricta en `backend-spec check` para `MAJOR`/`MINOR` activos y enlaces existentes, recordatorio dual funcional/técnico en `backend-spec resolve`, regla **"Enriquecer antes de crear"** sobre `UC-*` en Full y Fast-Track (`PATCH`), y diagramas Mermaid (`flowchart LR` / `flowchart TD`) en `README.md`, `guides/03-daily-workflow-two-speeds.md`, prompts y skills (`42/42` pruebas en verde).
- Compuerta `Pre-Resolve` de sincronización de documentación técnica (`docs/technical/*`) por iteración en prompts (`AGENTS.md`, `04_execute_requirement.md`), skill `backend-spec/SKILL.md`, guía `guides/03-daily-workflow-two-speeds.md` y recordatorio determinista en `resolve_cmd.py`.
- Estrategia unificada de ramas y promoción (`PR -> CI`, `main -> Staging`, `tag vX.Y.Z -> Producción`) en `templates/.spec/docs/technical/deployment-strategy.md`, `templates/.spec/templates/_template_deployment.md` y guías operativas, alineada con `resolve` (integración) vs. `resolve --bump` + tag (release) y con adaptación explícita para Brownfield y monorepos.
- Contrato de variables de entorno por ambiente en `schemas/technical/deployment-strategy.schema.json` (propiedades opcionales aditivas `branching_model`, `environments`, `required`, `ci_source`, `environments` en items), tablas de variables (`vars.*` vs. `secrets.*`/Vault), `.env.example` sin credenciales y auditoría `gh variable/secret list`.
- Nueva skill bajo demanda `backend-deploy` en `templates/.spec/skills/backend-deploy/SKILL.md`, instalada en los 4 harnesses (`antigravity`, `claude`, `cursor`, `windsurf`) y referenciada en `agent-prompts/` y `harnesses/`.
- Flag opt-in `--ci {none,github}` en `backend-spec init` y `backend-spec update` para instalar/actualizar el guardrail de servidor `.github/workflows/backend-spec-check.yml` (`# BACKEND-SPEC-CI-MANAGED`) fijado al tag del framework (con fallback automático a `@main`), respetando workflows personalizados y otros workflows existentes.
- Trazabilidad inversa `UC-* -> REQ-*` (`[WARN]` por defecto y `--strict-backlog` en `backend-spec check`), agrupación automática bajo `## Milestone vX.Y.Z` en `new_req_cmd.py`, filtrado de bloques cercados y columna `Version` ordenada por SemVer/prioridad en `sync_index_cmd.py`, y refuerzo del flujo Greenfield multi-iteración en `AGENTS.md`, `03_create_requirement.md`, skills y `guides/01-new-projects-greenfield.md` (`38/38` pruebas en verde).

### Changed
- Migración del adaptador y skills de Google Antigravity de `.gemini/` a `.agents/` (`.agents/rules/backend-spec.md` y `.agents/skills/`), incluyendo migración automática y segura de rutas legadas en `backend-spec update` (preserva texto del usuario fuera de los marcadores gestionados y archivos ajenos en `.gemini/`, poda directorios vacíos y soporta `--dry-run`) y compatibilidad hacia atrás en listas de exclusión y detección.
- Actualizados `agent-prompts/commands/02c_plan_deployment.md`, `guides/01-new-projects-greenfield.md`, `guides/03-daily-workflow-two-speeds.md` y `guides/04-cli-harnesses-and-contracts.md` con el flujo `backend-deploy` y `--ci github`.

### Fixed
- Actualización de seguridad en `examples/sample-payment-api/package.json` (`zod` `^3.23.8` -> `^4.6.6`, `vitest` `^2.1.0` -> `^4.1.11`), incorporando y reemplazando `fix/sample-payment-api-dependabot`.
- Matriz de versiones de Python en `.github/workflows/ci.yml` actualizada de `["3.9", "3.12"]` a `["3.11", "3.13"]` para resolver el fallo en runners `ubuntu-latest` (Ubuntu 26.04 sin binarios de Python 3.9 EOL) y el uso de `tomllib` (Python 3.11+) en la suite de pruebas de empaquetado.

### Planned
- Compuerta obligatoria `Pre-Resolve` de revisión y actualización de documentación técnica (`api-contracts.md`, `database-model.md`, `component-design.md`, `tech-stack.md`, `deployment-strategy.md`) por iteración en `04_execute_requirement.md`, `AGENTS.md`, `backend-spec/SKILL.md`, `guides/03-daily-workflow-two-speeds.md` y recordatorio de `Referencia Técnica` en `resolve_cmd.py`.
- Soporte para exportación automática de contratos a colecciones Postman y OpenAPI 3.1.
- Detección ampliada para arquitecturas Serverless (AWS Lambda, Cloudflare Workers).

---

## [1.2.0] - 2026-11-14

### Added
- Reestructuración documental bajo arquitectura Hub & Spoke: [README.md](README.md) ejecutivo (~46 líneas) enlazado a cuatro guías operativas modulares en `guides/` (`01-new-projects-greenfield.md`, `02-existing-projects-brownfield.md`, `03-daily-workflow-two-speeds.md`, `04-cli-harnesses-and-contracts.md`).
- Detección inteligente de scaffolds iniciales (`_is_fresh_scaffold`) y nuevos campos aditivos `project_state` (`empty`, `scaffold`, `brownfield`) e `is_fresh_scaffold` en `detect_ecosystem()`, guiando proyectos recién creados hacia la Ceremonia de Fundación Día 0 en lugar de `bootstrap`.
- Nuevas banderas en CLI: `--version` en el comando raíz, `--ecosystem` y `--mode {auto,greenfield,brownfield}` en `backend-spec init`, y `--refresh-stack` en `backend-spec update` (compatible con `--dry-run`) para re-detectar el manifiesto y sincronizar `.spec/config.yaml` + `docs/technical/tech-stack.md`.
- Soporte explícito de `"dotnet"` en `ECOSYSTEM_SIGNATURES` y helper `get_ecosystem_signature()` en `ecosystem_detector.py`.
- Integración del protocolo formal de diagnóstico (`/diagnose`) en el flujo `PATCH` (Fast-Track) de `agent-prompts/`.
- Pautas de auditoría de diff y prevención de code smells (`/code-review`) y diseño con *test seams* en la ejecución de requerimientos.
- Instrucciones de instalación remota directa vía Git (`uv tool install git+...`, `pipx`, `uvx`) en `README.md` y `guides/04-cli-harnesses-and-contracts.md`.
- Protocolo estandarizado de **Diagnóstico y Remediación de Vulnerabilidades (Dependabot + GitHub CLI `gh`)**:
  - Prerrequisito explícito de instalación y autenticación de **GitHub CLI (`gh`)** (`gh auth login`, scope `security_events`) en `README.md`, `guides/01-new-projects-greenfield.md` y `guides/04-cli-harnesses-and-contracts.md`.
  - Flujo de 3 rutas documentado en `guides/03-daily-workflow-two-speeds.md`, `agent-prompts/AGENTS.md`, reglas multi-harness (`harnesses/`), skills/comandos (`templates/`) y `tech-stack.md`: **Ruta 1 (`PATCH` Fast-Track bajo `REQ-SEC-*`)**, **Ruta 2 (`MINOR`/`MAJOR` Carril Completo)** ante *breaking changes* en código fuente/contratos y **Ruta 3** para alertas sin parche o tooling de desarrollo.
  - Nuevo flag opt-in `--security` en `backend-spec check` (`audit_github_dependabot_alerts()` en `check_cmd.py`) para consultar alertas abiertas de Dependabot en GitHub vía `gh` y bloquear con código `1` ante vulnerabilidades `critical` o `high`.

### Changed
- Normalización de salida de consola en todos los subcomandos CLI (`init`, `update`, `bootstrap`, `req:new`, `sync`, `check`, `resolve`), sustituyendo emojis por etiquetas ASCII consistentes (`[INFO]`, `[OK]`, `[WARN]`, `[ERROR]`).
- Empaquetado `sdist` en `pyproject.toml` ampliado con `"guides/**"` y `"agent-prompts/**"`.
- Actualización dinámica de versión del framework (`__version__`) en `.spec/config.yaml`, `backend-spec --help` y `backend-spec check`.

---

## [1.1.0] - 2026-11-04

### Changed
- Actualización y consolidación de la documentación técnica en `README.md`.
- Normalización estilística de títulos y encabezados en toda la documentación para alineación con estándares profesionales.
- Refuerzo en las directivas de actualización no destructiva (`backend-spec update`) para proyectos existentes.

---

## [1.0.0] - 2026-11-01

### Added
- Lanzamiento inicial del framework y herramienta de línea de comandos `backend-spec`.
- CLI ejecutable en Python estándar (>= 3.9) con cero dependencias externas en tiempo de ejecución:
  - `backend-spec init`: Inicialización interactiva o desatendida de la estructura `.spec/` y `docs/`.
  - `backend-spec bootstrap`: Escaneo automático de repositorios existentes (*Brownfield*) con generación de `.spec/bootstrap-report.md`.
  - `backend-spec req:new`: Creación delimitada de requerimientos para carril completo o carril *Fast-Track*.
  - `backend-spec check`: Validación estricta de enlaces físicos, esquemas JSON Draft-07 y verificación de commits con `--staged`.
  - `backend-spec sync`: Sincronización automática de índices en `docs/functional/` y `docs/backlog/`.
  - `backend-spec resolve`: Cierre y archivado inmutable de requerimientos con actualización automática de versión (`--bump`).
  - `backend-spec update`: Actualización segura de reglas de agentes y plantillas sin modificar `docs/`.
- Motor de validación propio (`schema_validator.py`):
  - Parser independiente de bloques YAML Frontmatter.
  - Validador JSON Schema Draft-07 nativo sin librerías externas.
- Detector de ecosistemas backend (`ecosystem_detector.py`):
  - Soporte para Node.js/TypeScript (NestJS, Express, Fastify).
  - Soporte para Python (FastAPI, Django, Flask).
  - Soporte para Java / Spring Boot (Maven y Gradle).
  - Soporte para Kotlin (Gradle Kotlin DSL).
  - Soporte para Rust (Actix, Axum).
  - Soporte para Go (Gin, Echo, Fiber).
- Extractor y actualizador de versiones (`version_extractor.py`) con soporte para SemVer, CalVer y Sequential, incluyendo validación anti-downgrade.
- Esquemas JSON formales en `schemas/`:
  - `use-case.schema.json`: Esquema para especificaciones funcionales y reglas de negocio.
  - `requirement.schema.json`: Esquema para requerimientos en `pending.md` y `changelog.md`.
  - `technical/`: Esquemas para contratos de API, diseño de componentes, modelo de datos, estrategia de despliegue y stack tecnológico.
- Protocolo Gatekeeper de Dos Velocidades:
  - Carril Completo (`MAJOR` / `MINOR`): Entrevista, Caso de Uso formal con Mermaid y OCL, contratos técnicos y aprobación explícita.
  - Carril *Fast-Track* (`PATCH`): Micro-especificación ágil para hotfixes y refactorizaciones sin alteración de contratos.
- Adopción formal de Object Constraint Language (OCL):
  - Guía normativa `ocl-guidelines.md` para precondiciones (`pre`), postcondiciones (`post` con `@pre`) e invariantes (`inv`).
- Soporte Multi-Harness para agentes de Inteligencia Artificial:
  - Reglas y comandos para Google Antigravity (`rules/backend-spec.md`).
  - Adaptador para Claude Code (`CLAUDE.md` y skills/comandos).
  - Reglas para Cursor (`.cursor/rules/backend-spec.mdc` y comandos).
  - Configuración y workflows para Windsurf (`.windsurfrules`).
- Mecanismo de protección en Git:
  - Hook `pre-commit` para prevenir *commits fantasma* de código fuente sin trazabilidad en el backlog.
- Proyecto de referencia completo en `examples/sample-payment-api/`.
- Batería integral de pruebas unitarias en `cli/tests/`.

---

## [0.1.0] - 2026-10-31

### Added
- Inicialización del repositorio y estructura base del proyecto.

---

[Unreleased]: https://github.com/cccg8105/backend-spec/compare/v1.2.0...HEAD
[1.2.0]: https://github.com/cccg8105/backend-spec/compare/v1.1.0...v1.2.0
[1.1.0]: https://github.com/cccg8105/backend-spec/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/cccg8105/backend-spec/compare/v0.1.0...v1.0.0
[0.1.0]: https://github.com/cccg8105/backend-spec/releases/tag/v0.1.0
