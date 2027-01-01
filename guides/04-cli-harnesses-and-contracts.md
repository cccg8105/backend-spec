# Guía 04: Referencia de CLI, Harnesses, Estructura y Contratos

Esta guía reúne la referencia técnica completa de instalación, los 7 subcomandos de `backend-spec` / `spec`, la anatomía del framework y de un proyecto inicializado, la coexistencia en monorepos y los esquemas JSON Draft-07.

---

## 1. Instalación, Ejecución Local y Actualización

### Prerrequisitos del Sistema y GitHub CLI (`gh`)

1. **Python `>=3.9`:** `backend-spec` está implementado íntegramente en biblioteca estándar sin dependencias externas en tiempo de ejecución y empaquetado con Hatchling.
2. **Git:** Necesario para inicialización del historial y la activación del hook `.git/hooks/pre-commit`.
3. **GitHub CLI (`gh`) — Prerrequisito para Diagnóstico de Vulnerabilidades (Dependabot):** Para que los agentes de IA y `backend-spec check --security` puedan consultar alertas de seguridad de GitHub y PRs de Dependabot automáticamente, instala `gh` y autentica tu sesión:

```bash
# Windows (winget)
winget install --id GitHub.cli

# macOS (Homebrew)
brew install gh

# Debian / Ubuntu Linux
sudo apt update && sudo apt install gh

# Autenticación y verificación de permisos sobre alertas de seguridad
gh auth login
gh auth status
# Si tu token actual no tiene permiso para alertas de Dependabot en repos privados/propios:
gh auth refresh -s security_events
# Prueba rápida dentro del repositorio del proyecto:
gh api "repos/{owner}/{repo}/dependabot/alerts?state=open&per_page=1"
```

### Instalación y Actualización del CLI (`backend-spec` / `spec`)

```bash
# Instalación global recomendada desde GitHub con uv:
uv tool install git+https://github.com/cccg8105/backend-spec.git

# Instalación reproducible fijada a un tag de release (recomendada para equipos/CI):
uv tool install git+https://github.com/cccg8105/backend-spec.git@v1.2.0

# Instalación directa desde el wheel publicado en GitHub Releases (sin clonar el repo):
uv tool install https://github.com/cccg8105/backend-spec/releases/download/v1.2.0/backend_spec-1.2.0-py3-none-any.whl

# Alternativa con pipx o ejecución puntual sin instalar:
pipx install git+https://github.com/cccg8105/backend-spec.git
uvx --from git+https://github.com/cccg8105/backend-spec.git backend-spec --version

# Instalación local editable / desde repositorio clonado (desarrollo):
uv tool install --from . backend-spec
pip install -e .

# Actualización global del CLI y sincronización segura en un proyecto consumidor:
uv tool upgrade backend-spec
backend-spec update --dir . --dry-run
backend-spec update --dir .
```

Dentro del repositorio clonado del framework también dispones de los wrappers locales [`spec`](../spec) (POSIX / Git Bash) y [`spec.ps1`](../spec.ps1) (PowerShell), los cuales invocan directamente [cli/main.py](../cli/main.py).

---

## 2. Catálogo de Subcomandos (`backend-spec` / `spec`)

Ambas entradas de consola (`backend-spec` y su alias corto `spec`) comparten las mismas opciones, además de la bandera global `--version`:

| Comando | Flags Principales | Propósito |
| :--- | :--- | :--- |
| `spec init` | `--dir DIR`, `--harness {all,antigravity,cursor,claude,windsurf,grok}`, `--versioning {semver,calver,sequential}`, `--ecosystem {node,python,python_legacy,java_maven,kotlin_gradle,java_gradle,rust,go,dotnet}`, `--mode {auto,greenfield,brownfield}`, `--ci {none,github}`, `-i/--interactive`, `-f/--force` | Inicializa `.spec/`, `docs/`, blueprints, reglas del harness, hooks `PreToolUse`, skills (incluyendo `backend-deploy`), `.graphifyignore`, `.gitignore`, `.git/hooks/pre-commit` y opcionalmente el guardrail `.github/workflows/backend-spec-check.yml` (`--ci github`). |
| `spec update` | `--dir DIR`, `--harness {all,antigravity,cursor,claude,windsurf,grok}`, `--dry-run`, `--refresh-stack`, `--ci {none,github}` | Actualiza de forma idempotente `.spec/templates/`, skills, comandos `/spec-*`, bloques delimitados en harnesses, hooks `PreToolUse` (fusión JSON segura), `.graphifyignore`, migraciones desde `v0.x`, hook `pre-commit` y workflow CI gestionado (`# BACKEND-SPEC-CI-MANAGED`) **sin sobrescribir `docs/` vivas**. Con `--refresh-stack`, re-detecta el manifiesto y sincroniza `.spec/config.yaml` + `docs/technical/tech-stack.md`. |
| `spec bootstrap` | `--dir DIR`, `--mode {auto,full,progressive}`, `--reset` | Escanea un proyecto existente (*Brownfield*), pre-pobla `tech-stack.md`, dominios en `.spec/config.yaml`, `api-contracts.md`, crea `audit-proposals.md` y genera `.spec/bootstrap-report.md` preservando casillas `- [x]`. |
| `spec req:new [titulo]` | `--dir DIR`, `--domain DOMAIN`, `--priority {P1,P2,P3}`, `--impact {MAJOR,MINOR,PATCH}`, `--version TARGET_VERSION`, `--uc UC_REF`, `--fast-track`, `--with-change-spec`, `--from-audit FROM_AUDIT`, `--per-file` / `--multi-file` | Registra un requerimiento `REQ-*` en `docs/backlog/pending.md` (modo `single-file` por defecto) o en `docs/backlog/items/<REQ-ID>.md` (`--per-file` o `backlog.mode: multi-file` en `.spec/config.yaml`), promueve un hallazgo `AUDIT-*` de `audit-proposals.md`, selecciona el patrón de artefactos según el ecosistema y sincroniza índices y `<!-- SYNC:ITEMS:START/END -->`. |
| `spec sync` | `--dir DIR` | Reconstruye de forma determinista `<!-- SYNC:ITEMS:START/END -->` en `docs/backlog/pending.md` (agrupado por `## Milestone vX.Y.Z` con el impacto máximo agregado `MAJOR > MINOR > PATCH` para determinar el próximo bump SemVer) y las tablas `SYNC:BACKLOG_TABLE`, `SYNC:FUNCTIONAL_CATALOG` y `SYNC:PENDING_DOMAINS` en `docs/backlog/index.md` y `docs/functional/index.md`. |
| `spec check` | `--dir DIR`, `--staged`, `--security`, `--strict-backlog`, `--guard-path PATH`, `--hook-mode {deny,ask,off}` | Valida enlaces relativos físicos, existencia de los 5 documentos técnicos y `artifact_type`, esquemas Draft-07 de `UC-*` y `REQ-*` (tanto inline en `pending.md` como en `docs/backlog/items/*.md`), desincronización de `<!-- SYNC:ITEMS:START/END -->` (`[WARN]` por defecto, `[ERROR]` con `--strict-backlog`), fronteras `[MODIFY]`/`[DELETE]`, consistencia de `Referencia Funcional` en no-`PATCH`, sintaxis Mermaid, Rolling Window (`<= 3` filas), commits staged (`--staged`), alertas abiertas de Dependabot en GitHub vía `gh` CLI (`--security`, bloqueante ante `critical`/`high`), trazabilidad inversa (`--strict-backlog`) y evaluación JSON camelCase para hooks `PreToolUse` (`--guard-path` / `--hook-mode`). |
| `spec resolve <REQ-ID>` | `--dir DIR`, `--bump`, `--force-version` | Retira el requerimiento desde `docs/backlog/items/<REQ-ID>.md` o `pending.md`, lo archiva en `docs/backlog/changelog.md`, sincroniza `SYNC:ITEMS` e índices y, con `--bump`, actualiza la versión en el manifiesto y `.spec/config.yaml` con protección anti-downgrade (salvo `--force-version`). Ejecuta `graphify update` si existe `graphify-out/`. |

---

## 3. Estructura del Repositorio y del Proyecto Consumidor

### Estructura del Framework (`backend-spec`)

```text
backend-spec/
├── CHANGELOG.md                     # Historial SemVer 2.0.0 del framework
├── README.md                        # Portada ejecutiva y navegación (Hub & Spoke)
├── pyproject.toml                   # Empaquetado Hatchling (Python >=3.9, cero dependencias)
├── spec / spec.ps1                  # Wrappers CLI locales POSIX y PowerShell
│
├── guides/                          # Guías operativas modulares por escenario
│   ├── 01-new-projects-greenfield.md
│   ├── 02-existing-projects-brownfield.md
│   ├── 03-daily-workflow-two-speeds.md
│   └── 04-cli-harnesses-and-contracts.md
│
├── cli/                             # Motor CLI en biblioteca estándar Python
│   ├── main.py                      # Punto de entrada CLI UTF-8
│   ├── tests/                       # Suites unitarias, de integración y E2E
│   └── backend_spec/
│       ├── commands/                # 7 subcomandos: init, update, bootstrap, req:new, sync, check, resolve
│       ├── detector/                # ecosystem_detector (9 stacks + scaffold heuristic) y version_extractor
│       └── validator/               # Parser YAML Frontmatter, validador Draft-07, enlaces y --staged
│
├── schemas/                         # 7 JSON Schemas Draft-07 (sin dependencias)
├── harnesses/                       # Reglas y hooks gestionados por harness (antigravity, claude, cursor, windsurf, grok)
├── templates/                       # Activos distribuibles (.spec/, hooks pre-commit, comandos/workflows)
├── examples/
│   └── sample-payment-api/          # Proyecto piloto validado con backend-spec check
└── agent-prompts/                   # Protocolo agnóstico AGENTS.md y prompts modulares
```

### Estructura Generada en un Proyecto Consumidor

```text
mi-servicio-backend/
├── .spec/
│   ├── config.yaml                  # Ecosistema, version_file, patrones de test, dominios y harnesses
│   ├── bootstrap-report.md          # Checklist GPS Brownfield (generado por spec bootstrap)
│   ├── hooks/
│   │   ├── spec_backlog_guard.py    # Script guardia PreToolUse compartido (claude, cursor, grok)
│   │   └── spec_stop_check.py       # Script hook Stop compartido (claude, cursor, grok)
│   └── templates/                   # 9 blueprints y ocl-guidelines.md de consulta para el agente
├── docs/
│   ├── functional/
│   │   ├── index.md                 # Catálogo de UC-* y Módulos Legados Detectados (Just-In-Time)
│   │   └── use-cases/               # Casos de uso con YAML Frontmatter + Mermaid + OCL heurístico
│   ├── technical/
│   │   ├── index.md                 # Índice técnico O(1)
│   │   ├── database-model.md        # Modelo ER Mermaid, diccionario e índices
│   │   ├── component-design.md      # Capas Clean/Hexagonal, secuencias e invariantes
│   │   ├── api-contracts.md         # HTTP/gRPC, AsyncAPI, idempotencia, concurrencia y RBAC
│   │   ├── tech-stack.md            # Núcleo tecnológico sincronizable, RFC 7807 y logging JSON
│   │   └── deployment-strategy.md   # CI/CD, contenedores, health probes y rollback
│   └── backlog/
│       ├── index.md                 # Resumen del milestone activo
│       ├── versioning-strategy.md   # Gobernanza SemVer / CalVer / Sequential + Fast-Track
│       ├── pending.md               # Requerimientos activos con Fronteras y Artefactos
│       ├── audit-proposals.md       # Buzón aislado de deuda técnica (solo lectura hasta promoción)
│       └── changelog.md             # Historial inmutable de requerimientos resueltos
├── .gitignore / .graphifyignore     # Exclusiones combinadas del repositorio
├── .git/hooks/pre-commit            # Guardrail Git (backend-spec check --staged)
├── .agents/hooks.json               # Guardrails PreToolUse y Stop Antigravity (fusion segura por clave)
├── .agents/hooks/
│   ├── spec_backlog_guard.py        # Script guardia PreToolUse agnostico de harness (--guard-path)
│   └── spec_stop_check.py           # Script hook Stop agnostico de harness (backend-spec check)
├── .github/workflows/
│   └── backend-spec-check.yml       # Guardrail CI opt-in (--ci github, gestionado con marcador)
└── [Adaptadores de harness]         # .agents/, CLAUDE.md + .claude/settings.json, .cursor/hooks.json, .windsurfrules, .grok/hooks/ (incl. skill backend-deploy)
```

---

## 4. Coexistencia en Monorepos, Bloques Gestionados y Defensa en Profundidad

Cuando un monorepo utiliza simultáneamente `backend-spec` y `frontend-spec`:
- Las instrucciones compartidas en `CLAUDE.md` y `.windsurfrules` se encapsulan entre `<!-- BACKEND-SPEC:START -->` y `<!-- BACKEND-SPEC:END -->`.
- El hook `.git/hooks/pre-commit` encapsula el guardrail backend entre `# BACKEND-SPEC:START` y `# BACKEND-SPEC:END`.
- En `.agents/hooks.json`, `backend-spec` gestiona exclusivamente la clave `"backend-spec-backlog-guard"`, preservando otros hooks de usuario y cualquier propiedad `"enabled": false` explícita (y omitiendo la sobrescritura si el JSON es inválido).
- En `.claude/settings.json`, `backend-spec` fusiona únicamente las entradas gestionadas de `hooks.PreToolUse` (`spec_backlog_guard.py`) y `hooks.Stop` (`spec_stop_check.py`), preservando `permissions`, `env`, MCPs y hooks ajenos.
- En `.cursor/hooks.json`, `backend-spec` garantiza `"version": 1` y fusiona únicamente las entradas gestionadas de `hooks.preToolUse` (`spec_backlog_guard.py`) y `hooks.stop` (`spec_stop_check.py`), preservando hooks ajenos.
- En `.grok/hooks/backend-spec-backlog-guard.json`, `backend-spec` escribe un archivo dedicado con `PreToolUse` y `Stop`; en Grok Build ejecuta `/hooks-trust` para aprobar y activar los hooks.
- Al ejecutar `backend-spec update`, solo se reemplaza el bloque gestionado correspondiente, preservando intactos los bloques de `FRONTEND-SPEC` y cualquier regla personalizada del equipo fuera de los marcadores.

La protección opera en **3 capas de defensa en profundidad**: hooks en sesión `PreToolUse` (antes de editar código fuente, configurable con `hooks.pre_tool_use_mode: deny | ask | off`) + `Stop` (al cerrar el turno ejecuta `backend-spec check --dir <project_root>` sin `--strict-backlog`, configurable con `hooks.stop_check_enabled: true | false`, con guardia anti-bucle de máximo 1 auto-continuación y comportamiento *fail-open*) -> `pre-commit` (`backend-spec check --staged`) -> CI en servidor (`backend-spec check` vía `--ci github`).

| Harness | Configuración de Hook | `PreToolUse` (`deny`) | `Stop` (cuando `check` falla) |
| :--- | :--- | :--- | :--- |
| **Antigravity** | `.agents/hooks.json` | `spec_backlog_guard.py` -> exit `0`, `{"decision": "deny", "reason": "..."}` | `spec_stop_check.py --format antigravity` -> exit `0`, `{"decision": "continue", "reason": "..."}` |
| **Claude Code** | `.claude/settings.json` | `spec_backlog_guard.py --format claude` -> exit `0`, `hookSpecificOutput` | `spec_stop_check.py --format claude` -> exit `0`, `{"decision": "block", "reason": "..."}` |
| **Cursor** | `.cursor/hooks.json` | `spec_backlog_guard.py --format cursor` -> exit `0`, `permission: "deny"` | `spec_stop_check.py --format cursor` -> exit `0`, `{"followup_message": "..."}` |
| **Grok Build** | `.grok/hooks/backend-spec-backlog-guard.json` | `spec_backlog_guard.py --format grok` -> exit **`2`**, razón en `stderr` | `spec_stop_check.py --format grok` -> exit **`2`**, resumen en `stderr` |

Guardias anti-bucle del hook `Stop` (devuelve exit `0` + `{}` inmediatamente):
- **Antigravity:** `continuationActive == true` o `terminationReason` distinto de `None`, `""` o `"NO_TOOL_CALL"`.
- **Claude Code / Grok Build:** `stop_hook_active == true` o `continuationActive == true`.
- **Cursor:** `status` en `("aborted", "error")`, `loop_count >= 1` o `stop_hook_active == true`.

---

## 5. Catálogo de JSON Schemas Draft-07

El validador interno ([schema_validator.py](../cli/backend_spec/validator/schema_validator.py)) verifica la estructura de artefactos y metadatos contra los 7 esquemas formales bajo [`schemas/`](../schemas/):

| Esquema | Artefacto / Propósito Validado |
| :--- | :--- |
| [`schemas/requirement.schema.json`](../schemas/requirement.schema.json) | Bloques `### [REQ-...]` en `docs/backlog/pending.md` (`id`, prioridad, impacto, referencias, fronteras y criterios de aceptación). |
| [`schemas/use-case.schema.json`](../schemas/use-case.schema.json) | Casos de uso en `docs/functional/use-cases/UC-*.md` (frontmatter, trigger, diagrama Mermaid, entradas/salidas y reglas de negocio con OCL opcional). |
| [`schemas/technical/api-contracts.schema.json`](../schemas/technical/api-contracts.schema.json) | Contrato estructural para endpoints HTTP/gRPC, eventos asíncronos, idempotencia y garantías operativas. |
| [`schemas/technical/component-design.schema.json`](../schemas/technical/component-design.schema.json) | Contrato estructural para diseño de componentes, fronteras e invariantes. |
| [`schemas/technical/database-model.schema.json`](../schemas/technical/database-model.schema.json) | Contrato estructural para modelo entidad-relación, tablas e índices. |
| [`schemas/technical/deployment-strategy.schema.json`](../schemas/technical/deployment-strategy.schema.json) | Contrato estructural para pipeline CI/CD, runtime, probes y rollout. |
| [`schemas/technical/tech-stack.schema.json`](../schemas/technical/tech-stack.schema.json) | Contrato estructural para runtime, frameworks, ORM y políticas transversales. |

---

- Vuelve al índice principal en [README.md](../README.md).
