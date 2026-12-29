# backend-spec v1.2.0

> **Framework y CLI de Especificación Viva para Ingeniería Backend asistida por Agentes de IA (Spec-Driven Backend)**

`backend-spec` estructura la colaboración entre desarrolladores y agentes de IA en servicios backend (**Node.js/TS, Python, Java, Kotlin, Rust, Go y .NET**) para erradicar el *"vibe coding"* mediante cinco pilares:

1. **Modelo de 3 Capas (`docs/`):** Separa los moldes del agente (`.spec/templates/`) de los **Documentos Vivos** (`functional/`, `technical/`), el **Backlog** (`pending.md`, `index.md`, `changelog.md`) y el **Detalle de Cambio** táctico (`docs/backlog/changes/REQ-*.md` vía `--with-change-spec`), aplicando la regla **"Enriquecer antes de crear"** con ventana deslizante (*Rolling Window* `<= 3` filas).
2. **Inmutabilidad SemVer e Integración con Manifiestos:** Sincroniza versiones en `package.json`, `pyproject.toml`, `pom.xml`, `build.gradle*`, `Cargo.toml`, `*.csproj` o `VERSION` (Go) con protección anti-downgrade.
3. **Validación Determinista Draft-07, OCL, Seguridad y Defensa en Profundidad (3 Capas):** Verifica enlaces físicos, Detalle de Cambio en `MAJOR`/`MINOR`, diagramas Mermaid, invariantes OCL heurísticos, Rolling Window (`<= 3` filas), alertas de Dependabot vía GitHub CLI (`gh` / `backend-spec check --security`), y aplica protección en sesión (`PreToolUse` en modo `deny`/`ask`/`off` y hook `Stop` con `hooks.stop_check_enabled: true` y guardia anti-bucle de máx. 1 auto-continuación ejecutando `backend-spec check --dir <root>` sin `--strict-backlog`), `pre-commit` (`--staged`) y CI en servidor (`--ci github`).
4. **Flujo Autónomo de Dos Velocidades (12 Pasos):** Máximo rigor en `MAJOR`/`MINOR` (`UC-*`, `Detalle de Cambio`, contratos de idempotencia/concurrencia/RBAC y pruebas *Spec-First*), carril ágil *Fast-Track* en `PATCH` (`backend-spec sync`, `/diagnose`, test de regresión y `--uc` opcional para casos borde o `[EX-XX]`) y **Checklist Pre-Resolve** + `graphify update` condicional antes de `backend-spec resolve`.
5. **Onboarding Multi-Harness:** Soporte nativo para **Antigravity, Claude Code, Cursor, Windsurf y Grok Build** con descubrimiento progresivo *Brownfield*, bloques delimitados seguros para monorepos y hooks `PreToolUse` + `Stop` multi-harness (`.agents/hooks.json`, `.claude/settings.json`, `.cursor/hooks.json` y `.grok/hooks/backend-spec-backlog-guard.json` vía `/hooks-trust`).

---

## Arquitectura de 3 Capas y Flujo de Dos Velocidades

```mermaid
flowchart LR
    subgraph L1["Capa 1: Documentos Vivos"]
        UC["docs/functional/ (UC-* + index.md)"]
        TECH["docs/technical/ (API, BD, Componentes)"]
    end
    subgraph L2["Capa 2: Backlog"]
        PEND["docs/backlog/pending.md (REQ-*)"]
        CHLOG["docs/backlog/changelog.md"]
    end
    subgraph L3["Capa 3: Detalle de Cambio"]
        CS["docs/backlog/changes/REQ-*.md (--with-change-spec)"]
    end

    UC -->|"Enriquecer antes de crear"| PEND
    TECH --> PEND
    PEND -->|"Obligatorio en MAJOR / MINOR"| CS
    CS -->|"Checklist Pre-Resolve"| L1
    PEND -->|"backend-spec resolve"| CHLOG
```

```mermaid
flowchart TD
    S["Solicitud de Cambio"] --> Q{"Cambia reglas, BD o API?"}
    Q -->|"Si (MAJOR / MINOR)"| F1["Enriquecer o crear UC-* + docs/technical/"]
    F1 --> F2["spec req:new --with-change-spec -> pending.md + changes/REQ-*.md"]
    F2 --> F3["Gatekeeper /plan -> Implementacion Spec-First"]
    Q -->|"No (PATCH / Fast-Track)"| P1["spec req:new --impact PATCH [--uc UC-*]"]
    P1 --> P2["/diagnose + Regresion en rojo -> Fix minimo"]
    F3 --> VAL["Tests + spec sync + spec check"]
    P2 --> VAL
    VAL --> PRE["Checklist Pre-Resolve: Actualizar Documentos Vivos (UC-* y Technical, <= 3 filas)"]
    PRE --> RES["spec resolve REQ-XXX [--bump]"]
```

---

## Prerrequisitos e Instalación Rápida

Antes de instalar y operar `backend-spec`, asegúrate de contar con los siguientes prerrequisitos:

- **Python `>=3.9`** (solo biblioteca estándar; cero dependencias externas en tiempo de ejecución).
- **GitHub CLI (`gh`)** instalado y autenticado (`gh auth login` con acceso a alertas de seguridad `security_events`), **prerrequisito** para el diagnóstico y remediación asistida de vulnerabilidades de Dependabot (`backend-spec check --security` / `spec check --security`).

```bash
uv tool install git+https://github.com/cccg8105/backend-spec.git
```

Consulta [`guides/04-cli-harnesses-and-contracts.md`](guides/04-cli-harnesses-and-contracts.md) para instalar GitHub CLI (`gh`), opciones con `pipx` o `uvx`, actualización no destructiva con `backend-spec update` o ejecución local mediante [`spec`](spec) y [`spec.ps1`](spec.ps1).

---

## Guías por Escenario de Uso

Elige la guía operativa según el estado actual de tu repositorio:

| Escenario | Punto de Partida | Guía Paso a Paso |
| :--- | :--- | :--- |
| **1. Proyecto Nuevo con Scaffold** *(Recomendado)* | Acabas de crear la base con `nest new`, `uv init`, `cargo init`, `go mod init`, Spring Initializr o `dotnet new`. | [Guía 01 — Sección A: Nuevo con Scaffold](guides/01-new-projects-greenfield.md#escenario-a-repositorio-nuevo-con-scaffold) |
| **2. Repositorio Totalmente Vacío** (*Zero-File*) | Carpeta vacía donde diseñas entidades, casos de uso y contratos API antes de instalar paquetes. | [Guía 01 — Sección B: Repositorio Vacío](guides/01-new-projects-greenfield.md#escenario-b-repositorio-totalmente-vacio) |
| **3. Repositorio Existente (*Brownfield*)** | Servicio en desarrollo o producción que adoptará el framework con `backend-spec bootstrap`. | [Guía 02 — Adopción en Repositorios Existentes](guides/02-existing-projects-brownfield.md) |
| **4. Flujo de Trabajo Diario** | Operación cotidiana del Carril Completo (`MAJOR`/`MINOR`), Fast-Track (`PATCH`) y harnesses. | [Guía 03 — Flujo Diario de Dos Velocidades](guides/03-daily-workflow-two-speeds.md) |

---

## Referencia Técnica y Recursos

* **[Guía 04: CLI, Harnesses, Estructura y Contratos (`v1.0.0+`)](guides/04-cli-harnesses-and-contracts.md):** Catálogo completo de los 7 subcomandos (`init`, `update`, `bootstrap`, `req:new`, `sync`, `check`, `resolve`), estructura del framework y del proyecto consumidor, coexistencia en monorepos (`BACKEND-SPEC:START/END`) y los 7 JSON Schemas Draft-07.
* **[Proyecto Piloto (`examples/sample-payment-api/`)](examples/sample-payment-api/):** Ejemplo completo de especificación de pagos validada con `backend-spec check` ([índice técnico](examples/sample-payment-api/docs/technical/index.md) y [caso de uso `UC-BILL-001`](examples/sample-payment-api/docs/functional/use-cases/UC-BILL-001-process-charge.md)).
* **[Historial de Versiones (`CHANGELOG.md`)](CHANGELOG.md):** Registro SemVer 2.0.0 del framework (`v0.1.0` -> `v1.2.0`).
