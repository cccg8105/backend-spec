# Guía 03: Flujo de Trabajo Diario (Dos Velocidades y Multi-Harness)

En un proyecto gobernado por `backend-spec`, todo cambio sobre código fuente se ejecuta siguiendo el **Protocolo Gatekeeper de Dos Velocidades** y es verificado automáticamente en cada commit por `.git/hooks/pre-commit` (`backend-spec check --staged`).

> **Regla de Oro:** Ningún archivo en `src/`, `app/`, `internal/`, `cmd/` o paquetes equivalentes puede modificarse sin estar declarado dentro de las **Fronteras y Artefactos** de un `REQ-*` activo en `docs/backlog/pending.md`.

---

## Modelo de 3 Capas (Documentos Vivos + Backlog + Detalle de Cambio)

`backend-spec` separa el conocimiento permanente del sistema de los artefactos tácticos de ejecución mediante **3 capas trazables**:

```mermaid
flowchart LR
    subgraph L1["Capa 1: Documentos Vivos (Fuente de Verdad)"]
        UC["docs/functional/ (UC-* + index.md)"]
        TECH["docs/technical/ (API, BD, Componentes, Stack, Deploy)"]
    end
    subgraph L2["Capa 2: Backlog (Gobernanza y Fronteras)"]
        PEND["docs/backlog/pending.md (REQ-*)"]
        CHLOG["docs/backlog/changelog.md"]
    end
    subgraph L3["Capa 3: Detalle de Cambio (Diseno Tactico)"]
        CS["docs/backlog/changes/REQ-*.md (--with-change-spec)"]
    end

    UC -->|"Enriquecer antes de crear"| PEND
    TECH --> PEND
    PEND -->|"MAJOR / MINOR (obligatorio) o PATCH (opcional)"| CS
    CS -->|"Checklist Pre-Resolve: consolida delta y Rolling Window <= 3"| L1
    PEND -->|"backend-spec resolve"| CHLOG
```

- **Regla "Enriquecer antes de crear":** Antes de abrir un nuevo archivo `UC-*`, consulta `docs/functional/index.md`. Si ya existe un caso de uso para el flujo del dominio, actualízalo en sitio (reglas `[BR-XX]`, excepciones `[EX-XX]`, entradas/salidas o Mermaid) manteniendo `Historial de Revisiones` con máximo **3 filas** (Rolling Window).
- **Capa 3 (`docs/backlog/changes/REQ-*.md`):** Creada con `--with-change-spec` desde `.spec/templates/_template_change_spec.md` (obligatoria en `MAJOR`/`MINOR` y validada por `backend-spec check`). Al finalizar, sus deltas se consolidan en la Capa 1 durante el **Checklist Pre-Resolve** y el enlace `- **Detalle de Cambio:**` se conserva en `changelog.md`.

---

## Flujo Autónomo de 12 Pasos (Dos Velocidades, `PreToolUse` y `Stop`)

```mermaid
flowchart TD
    S["Solicitud de Cambio Backend"] --> Q{"Altera reglas de negocio, esquema de BD, endpoints o eventos?"}
    Q -->|"Si (MAJOR / MINOR)"| F1["1. Entrevista (/spec-grill o /grill-me)"]
    F1 --> F2["2. Enriquecer/Crear UC-* + docs/technical/"]
    F2 --> F3["3. Registrar REQ-* en pending.md (--with-change-spec)"]
    F3 --> F4["4. Pruebas Spec-First (en rojo)"]
    F4 --> F5["5. backend-spec sync && backend-spec check"]
    F5 --> F6["6. Gatekeeper /plan (Aprobacion Humana)"]
    F6 --> S7["7. Implementacion acotada a Fronteras y Artefactos (guardia PreToolUse)"]
    Q -->|"No (PATCH / Hotfix)"| P1["1. Bloque compacto en pending.md + backend-spec sync"]
    P1 --> P2["2. /diagnose (o gh + auditor local) + test de regresion en rojo"]
    P2 --> P3["3. Confirmacion breve"]
    P3 --> S7
    S7 --> S8["8. Ejecutar pruebas en bucle hasta 100% en verde"]
    S8 -->|"Fallan"| S7
    S8 -->|"Verde"| S9["9. /code-review + Checklist Pre-Resolve (<= 3 filas) + criterios [x]"]
    S9 --> S10["10. backend-spec sync && backend-spec check (+ graphify update condicional)"]
    S10 --> S11["11. backend-spec resolve REQ-ID [--bump]"]
    S11 --> S12["12. Confirmar pending.md limpio + changelog.md (hook Stop)"]
```

- **Autonomía Operativa del Agente:** El usuario nunca necesita conocer ni ejecutar manualmente `backend-spec req:new`, `backend-spec sync`, `backend-spec check` ni `backend-spec resolve`; el agente los ejecuta autónomamente en cada punto de control.
- **Graphify condicional (Paso 10):** Si existe `graphify-out/` y la CLI `graphify` (o la skill `/graphify`) está disponible en el entorno, ejecuta `graphify update` respetando `.graphifyignore`; si no está disponible, omítelo sin bloquear el cierre.

---

## 1. Carril Completo (`MAJOR` / `MINOR`)

Aplica para nuevas capacidades de negocio, nuevos endpoints, cambios en tablas/migraciones, cambios de seguridad/RBAC o alteraciones en contratos de eventos:

1. **Contexto primero (`index.md`):** El agente inspecciona `docs/functional/index.md` y `docs/technical/index.md` (y `graphify-out/` si existe) antes de preguntar. Si el cambio toca un módulo pendiente de onboarding (`Pendiente de formalización As-Is`), levanta primero su especificación *As-Is*.
2. **Entrevista Socrática (`/spec-grill` o `/grill-me`):** Resuelve ambigüedades en reglas de negocio `[BR-*]`, idempotencia (`Idempotency-Key`), concurrencia (`FOR UPDATE` vs. *optimistic locking*), permisos RBAC/anti-IDOR y timeouts. En cambios `MAJOR` o críticos, combina con `/boost`.
3. **Caso de Uso e Invariantes OCL (`docs/functional/use-cases/`):** Aplica la regla **"Enriquecer antes de crear"** sobre `docs/functional/index.md`: actualiza el `UC-*` existente si el flujo ya existe, o crea `UC-[DOMINIO]-[NUM]-[slug].md` siguiendo `.spec/templates/_template_use_case.md` (YAML Frontmatter + diagrama Mermaid + reglas `[BR-XX]`). Aplica expresiones OCL (`pre`, `post` con `@pre`, `inv`) cuando hay cálculos financieros, inventario/cupos o máquinas de estado (`ocl_applied: true`); omítelas en CRUDs triviales.
4. **Arquitectura Selectiva (`docs/technical/`):** Actualiza solo los pilares afectados (`database-model.md`, `api-contracts.md`, `component-design.md`, `deployment-strategy.md`), respetando el límite de ventana deslizante (*Rolling Window* máximo de 3 filas en Historial de Revisiones).
5. **Registro en Backlog, Detalle de Cambio (`--with-change-spec`), Plan y Tests *Spec-First*:**
   ```bash
   backend-spec req:new "Procesar cobro idempotente" --domain billing --impact MINOR --uc docs/functional/use-cases/UC-BILL-001-process-charge.md --with-change-spec
   ```
   *(Para equipos concurrentes o evitar conflictos en `pending.md`, añade `--per-file` / `--multi-file` o configura `backlog.mode: multi-file` en `.spec/config.yaml`: escribirá `docs/backlog/items/REQ-BILL-001.md` y actualizará automáticamente el bloque `<!-- SYNC:ITEMS:START/END -->` en `docs/backlog/pending.md`, agrupado por `## Milestone vX.Y.Z` SemVer ascendente con el impacto máximo agregado `MAJOR > MINOR > PATCH` que determina el próximo bump SemVer).*
   Esto genera `docs/backlog/changes/REQ-BILL-001.md` desde `.spec/templates/_template_change_spec.md` y enlaza `- **Detalle de Cambio:**` en `docs/backlog/pending.md` (exigido por `backend-spec check` en `MAJOR`/`MINOR`). El agente completa el delta táctico, escribe los esqueletos de prueba *Spec-First* y presenta el plan (`/spec-plan` en Claude/Cursor/Windsurf o `/plan` en Antigravity). **No implementa código productivo hasta recibir tu aprobación explícita.**
6. **Cierre (`Checklist Pre-Resolve`), Integración (`Staging`) y Release (`Producción`):** Tras implementar dentro de las fronteras declaradas, pasar la suite de pruebas y auditar con `/code-review`, ejecuta el **Checklist Pre-Resolve**: consolida los deltas de `docs/backlog/changes/<REQ-ID>.md` tanto en los **Documentos Vivos Funcionales** (`Referencia Funcional` cuando no sea `N/A`) como en las **Referencias Técnicas** (`api-contracts.md`, `database-model.md`, `component-design.md`, `tech-stack.md`, `deployment-strategy.md`), manteniendo `## Historial de Revisiones` <= 3 filas en cada documento modificado:
   ```bash
   backend-spec sync
   backend-spec check
   # Integración en main -> despliega a Staging (sin subir versión de manifiesto aún):
   backend-spec resolve REQ-BILL-001

   # Promoción a Producción -> actualiza versión del manifiesto y corta el tag anotado:
   backend-spec resolve REQ-BILL-001 --bump
   git tag -a v1.1.0 -m "Release v1.1.0"
   ```
   *(Cuando `backend-spec resolve` emite `[RELEASE-HINT]` —ya sea por usar `--bump` o al cerrar el último requerimiento activo del hito— el agente debe proponer al usuario crear el tag `vX.Y.Z` y el GitHub Release tras integrar los cambios en `main`, sin crear ni hacer push de tags de forma silenciosa. Para pipelines, sincronización de `.env.example` + GitHub Environments `vars.*`/`secrets.*` y pre-vuelo con `gh variable/secret list`, apoya la operación en la skill `backend-deploy`).*

---

## 2. Carril Fast-Track (`PATCH` / Hotfix)

Aplica cuando corriges un defecto interno, manejo de errores o ajuste de rendimiento/logging **sin modificar contratos HTTP/gRPC, eventos asíncronos ni esquema de base de datos**:

1. Omite crear casos de uso o diagramas Mermaid nuevos. Registra un Micro-Spec compacto directamente en modo Fast-Track:
   ```bash
   backend-spec req:new "Corregir desfase de reloj en validacion JWT" --domain auth --impact PATCH
   ```
   *(El CLI asigna `Referencia Funcional: N/A (PATCH / Fast-Track)` por defecto. Sin embargo, si el diagnóstico revela un **caso borde no documentado o una nueva excepción `[EX-XX]`**, pasa `--uc docs/functional/use-cases/UC-*.md` para conservar esa referencia y enriquecer el `UC-*` existente; opcionalmente añade `--with-change-spec` si el fix requiere documento táctico).*
2. El agente aplica el protocolo de depuración `/diagnose` (reproduce, aísla, formula hipótesis, instrumenta), crea o ejecuta primero el test de regresión en rojo y solicita confirmación breve sobre el archivo exacto a tocar.
3. Tras verificar el fix en verde y pasar `/code-review`, confirma el **Checklist Pre-Resolve** (enriqueciendo el `UC-*` si se vinculó `--uc`, manteniendo Rolling Window <= 3 filas):
   ```bash
   backend-spec sync
   backend-spec check
   backend-spec resolve REQ-AUTH-001 --bump
   ```

---

## 3. Defensa en Profundidad (3 Capas: `PreToolUse` -> `pre-commit` -> CI)

`backend-spec` protege el flujo *spec-first* en tres momentos complementarios:

1. **Capa 1 — Hook `PreToolUse` multi-harness (`.agents/hooks/spec_backlog_guard.py` y `.spec/hooks/spec_backlog_guard.py`):** Antes de editar código fuente, invoca `backend-spec check --guard-path <ruta>` y exige: (a) al menos un `REQ-*` activo en `docs/backlog/pending.md`, (b) que el archivo figure en sus `Fronteras y Artefactos`, y (c) que al menos un `REQ-*` coincidente tenga una `Versión Objetivo` SemVer válida (`vX.Y.Z`). Archivos de documentación o configuración (`docs/`, `.agents/`, `.claude/`, `.cursor/`, `.grok/`, `README.md`, etc.) se permiten sin fricción.

| Harness | Archivo de Configuración | Script Invocado y Formato | Particularidades |
| :--- | :--- | :--- | :--- |
| **Antigravity** | `.agents/hooks.json` (clave `backend-spec-backlog-guard`) | `python ./hooks/spec_backlog_guard.py` (`--format antigravity`) | Lee `toolCall.args`; devuelve `{"decision": "allow"|"deny"|"ask", "reason": "..."}` con exit `0`. |
| **Claude Code** | `.claude/settings.json` (`hooks.PreToolUse`) | `python .spec/hooks/spec_backlog_guard.py --format claude` | Matcher `Edit\|Write\|MultiEdit`; lee `tool_input` y `CLAUDE_PROJECT_DIR`; devuelve `{}` en `allow` o `hookSpecificOutput` en `deny`/`ask` (exit `0`). |
| **Cursor** | `.cursor/hooks.json` (`version: 1`, `hooks.preToolUse`) | `python .spec/hooks/spec_backlog_guard.py --format cursor` | Matcher `Edit\|Write`; devuelve `permission`, `user_message` y `agent_message` (exit `0`). |
| **Grok Build** | `.grok/hooks/backend-spec-backlog-guard.json` (`hooks.PreToolUse`) | `python .spec/hooks/spec_backlog_guard.py --format grok` | Matcher `Edit\|Write`; en `deny` escribe la razón a `stderr` y sale con código **`2`**. Requiere ejecutar `/hooks-trust` en Grok Build. |
2. **Capa 2 — Hook Git `pre-commit` (`.git/hooks/pre-commit`):** Invoca `backend-spec check --staged`:
   - Permite el commit sin fricción cuando solo modificas archivos fuera de código fuente (`docs/`, `tests/`, `.spec/`), o cuando el propio commit incluye cierre en `docs/backlog/changelog.md`.
   - Si modificas archivos de código fuente (`src/`, `app/`, `internal/`, etc.) sin que figuren en `Fronteras y Artefactos` de un `REQ-*` activo en `docs/backlog/pending.md`, bloquea el commit fantasma con código de salida `1`.
   - Ante una emergencia operativa real en producción existe la válvula de escape `git commit --no-verify`.
3. **Capa 3 — CI en Servidor (`.github/workflows/backend-spec-check.yml`, opt-in `--ci github`):** Revalida `backend-spec check` en cada Pull Request y push a `main`.

### Configuración de Hooks `PreToolUse` y `Stop`

Por defecto `PreToolUse` opera en modo **`deny`** y el hook **`Stop`** (`spec_stop_check.py`) está habilitado (`true`) en los 4 harnesses con soporte de hooks (**Antigravity**, **Claude Code**, **Cursor** y **Grok Build**). Al cerrar un turno, `Stop` ejecuta `backend-spec check --dir <project_root>` (sin `--strict-backlog` para evitar falsos positivos durante `/plan`) con guardias anti-bucle estrictas (máximo 1 auto-continuación por turno) y política *fail-open* ante errores de entorno o JSON inválido:

| Harness | Evento `Stop` | Salida cuando `backend-spec check` falla | Guardia Anti-Bucle |
| :--- | :--- | :--- | :--- |
| **Antigravity** | `.agents/hooks.json` (`Stop`) | Exit `0`, stdout `{"decision": "continue", "reason": "..."}` | `continuationActive == true` o `terminationReason` distinto de `NO_TOOL_CALL` |
| **Claude Code** | `.claude/settings.json` (`hooks.Stop`) | Exit `0`, stdout `{"decision": "block", "reason": "..."}` | `stop_hook_active == true` o `continuationActive == true` |
| **Cursor** | `.cursor/hooks.json` (`hooks.stop`) | Exit `0`, stdout `{"followup_message": "..."}` | `status` en `("aborted", "error")`, `loop_count >= 1` o `stop_hook_active == true` |
| **Grok Build** | `.grok/hooks/backend-spec-backlog-guard.json` (`hooks.Stop`) | Exit **`2`**, resumen en `stderr` | `stop_hook_active == true` o `continuationActive == true` |

Ambos hooks se configuran en `.spec/config.yaml`:

```yaml
hooks:
  pre_tool_use_mode: "deny" # deny | ask | off
  stop_check_enabled: true # true | false
```

- Por invocación puntual en CLI: `backend-spec check --guard-path <ruta> --hook-mode ask|deny|off`.
- En `.agents/hooks.json`: añadiendo `"enabled": false` bajo `"backend-spec-backlog-guard"` (valor preservado automáticamente por `backend-spec update`).

---

## 4. Diagnóstico y Remediación de Vulnerabilidades (Dependabot y `gh` CLI)

Cuando GitHub Dependabot detecta paquetes vulnerables en el repositorio, el framework estandariza un protocolo seguro para diagnosticar las alertas reales en terminal, clasificar su impacto y remediarlas sin romper contratos ni evadir el Gatekeeper.

### Prerrequisito Obligatorio y Comandos de Diagnóstico

El usuario debe tener instalado y autenticado **GitHub CLI (`gh`)** (ver [Guía 04 — Prerrequisitos](04-cli-harnesses-and-contracts.md#1-instalación-ejecución-local-y-actualización)). Con `gh` activo, el agente o el propio CLI ejecutan el pre-vuelo y consultan la API de Dependabot:

```bash
# 1. Pre-vuelo de sesión y remoto
gh auth status
gh repo view --json nameWithOwner -q .nameWithOwner

# 2. Listar alertas abiertas de Dependabot (severidad, CVE/GHSA y first_patched_version)
gh api "repos/{owner}/{repo}/dependabot/alerts?state=open&per_page=100"

# 3. Inspeccionar PRs abiertos por Dependabot y estado de checks CI
gh pr list --author "app/dependabot" --state open

# 4. Atajo automatizado desde el CLI de backend-spec
spec check --security
```

*(Si `gh` no está autenticado o no existe remoto en GitHub, el agente advierte del prerrequisito y recurre al auditor local del ecosistema: `npm audit` / `pnpm audit`, `pip-audit`, `cargo audit`, `govulncheck` o `dotnet list package --vulnerable`).*

### Tres Rutas de Decisión

1. **Ruta 1 — Parche SemVer compatible o dependencia transitiva (`PATCH` Fast-Track):**
   - `first_patched_version` pertenece al mismo rango mayor o puede fijarse mediante actualización de lockfile/`overrides` sin modificar lógica en `src/`, `app/`, `internal/` ni esquemas de BD.
   - Flujo del agente:
     ```bash
     spec req:new "Remediacion Dependabot: actualizar <paquete> a <version>" --domain sec --impact PATCH
     ```
     Declara el manifiesto y lockfile en `Fronteras y Artefactos`, aplica el ajuste mínimo, verifica con auditor local + suite de pruebas + `spec check --security` y cierra con `spec resolve REQ-SEC-001 --bump`.
2. **Ruta 2 — Actualización `MAJOR` con *breaking changes* (`MINOR` / `MAJOR` Carril Completo):**
   - El parche exige saltar de versión mayor en un framework HTTP, ORM o SDK de seguridad alterando archivos en `src/`/`app/`/`internal/`, contratos en `docs/technical/` o `docs/technical/tech-stack.md`.
   - Flujo del agente: detiene cualquier auto-fix directo en código fuente, analiza dependencias afectadas (`graphify` si existe), sincroniza versiones (`spec update --refresh-stack`) y presenta un plan formal (`/spec-plan` o `/plan`) solicitando tu aprobación explícita.
3. **Ruta 3 — Sin parche disponible o exclusivo de tooling de desarrollo:**
   - Reporta el detalle exacto (GHSA, cadena de dependencia y exposición en producción) y consulta al usuario si desea aplicar un *workaround* o descartar la alerta en GitHub con motivo justificado (`tolerable_risk` o `inaccurate`).

---

## 5. Equivalencia de Comandos por Harness

`backend-spec` adapta los disparadores conversacionales a la experiencia nativa de cada entorno de IA:

| Harness | Archivo de Regla Instalado | Comandos / Workflows Backend | Estrategia de Entrevista |
| :--- | :--- | :--- | :--- |
| **Antigravity** | `.agents/rules/backend-spec.md` | Slash nativos: `/grill-me`, `/plan`, `/boost`, `/goal`, `/diagnose`, `/code-review`, `/compact` + skills en `.agents/skills/` | `/grill-me` interactivo nativo |
| **Claude Code** | `CLAUDE.md` (bloque `BACKEND-SPEC`) | `/spec-bootstrap`, `/spec-grill`, `/spec-plan`, `/spec-resolve` en `.claude/commands/` | Herramienta `AskUserQuestion` (2-4 decisiones con `(Recommended)` primero) |
| **Cursor** | `.cursor/rules/backend-spec.mdc` | `/spec-bootstrap`, `/spec-grill`, `/spec-plan` en `.cursor/commands/` | Herramienta `AskQuestion` interactiva |
| **Windsurf** | `.windsurfrules` (bloque `BACKEND-SPEC`) | `/spec-bootstrap`, `/spec-grill`, `/spec-plan`, `/spec-execute` en `.windsurf/workflows/` | Pausa estructurada en chat (`A) (Recomendado) / B) / C)`) |
| **Grok Build** | `.grok/hooks/backend-spec-backlog-guard.json` | Hook `PreToolUse` compartido vía `.spec/hooks/spec_backlog_guard.py --format grok` (activar con `/hooks-trust`) | N/A (guardrail `PreToolUse`) |

---

## Siguiente Paso

- Consulta todos los subcomandos, estructura de archivos y los 7 JSON Schemas en [Guía 04: Referencia de CLI, Harnesses, Estructura y Contratos](04-cli-harnesses-and-contracts.md).
- Vuelve al índice en [README.md](../README.md).
