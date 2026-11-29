# Guía 01: Proyectos Nuevos (Con Scaffold vs. Repositorio Vacío)

En ingeniería backend existen dos formas válidas de comenzar un proyecto nuevo con `backend-spec`. Elegir el flujo correcto según el estado inicial de tu carpeta evita bloqueos del hook `pre-commit` y falsos diagnósticos de sistema legado (*Brownfield*).

| Aspecto | Escenario A: Nuevo con Scaffold *(Recomendado)* | Escenario B: Totalmente Vacío (*Zero-File Spec-First*) |
| :--- | :--- | :--- |
| **Punto de partida** | Acabas de crear la base con `nest new`, `uv init`, `cargo init`, `go mod init`, Spring Initializr o `dotnet new`. | Carpeta vacía (`0` archivos o solo `.git`), sin manifiesto del lenguaje. |
| **Detección del CLI** | Detecta ecosistema, manifiesto (`package.json`, `pyproject.toml`, `go.mod`, `Cargo.toml`, `pom.xml`, `build.gradle*`, `*.csproj`) y clasifica `project_state = "scaffold"`. | Detecta `project_state = "empty"`; permite fijar el stack con `--ecosystem <perfil>` o modo interactivo `-i`. |
| **¿Se usa `spec bootstrap`?** | **No.** El proyecto solo contiene boilerplate inicial sin módulos ni reglas de negocio reales. | **No.** No existe código previo que inventariar. |
| **Primer paso documental** | Ceremonia de Fundación (Día 0): `docs/technical/` y primer requerimiento `REQ-CORE-001`. | Diseño *To-Be* en `docs/` antes de instalar dependencias o generar código. |

---

<a id="escenario-a-repositorio-nuevo-con-scaffold"></a>
## Escenario A: Proyecto Nuevo con Scaffold de Framework

Este es el camino **recomendado** para iniciar proyectos desde cero porque permite que los generadores oficiales del lenguaje actúen sobre un directorio limpio y que `backend-spec init` detecte automáticamente el manifiesto real del proyecto.

### Paso 1: Crear el scaffold y fijar el commit base en Git

Antes de iniciar, verifica en tu terminal los prerrequisitos (`git --version`, `python --version` y, si tu repositorio vivirá en GitHub con monitoreo de Dependabot, `gh auth status`). Luego genera la estructura base con tu framework favorito, inicializa Git y guarda ese boilerplate inicial **antes** de instalar `backend-spec`:

```bash
# Ejemplo con Python (uv) o Node.js (NestJS)
uv init mi-servicio-api && cd mi-servicio-api
# o: npx @nestjs/cli new mi-servicio-api --skip-git && cd mi-servicio-api

git init
git add .
git commit -m "chore: initial framework scaffold"
```

> **Por qué este orden importa en Git:** `backend-spec init` instala `.git/hooks/pre-commit`, el cual ejecuta `backend-spec check --staged` en cada commit. Si ya realizaste el commit del boilerplate de fábrica antes de inicializar el framework (o si incluyes la especificación inicial y `spec sync` en ese primer commit conjunto), el hook no bloqueará los archivos iniciales del scaffold por falta de un `REQ-*`.

### Paso 2: Inicializar `backend-spec` sobre el scaffold

Con el manifiesto ya presente en disco (`package.json`, `pyproject.toml`, `pom.xml`, `build.gradle*`, `Cargo.toml`, `go.mod` o `*.csproj`), ejecuta:

```bash
backend-spec init --dir . --harness all --versioning semver
# Opcional: añadir guardrail CI en GitHub Actions (.github/workflows/backend-spec-check.yml)
# backend-spec init --dir . --harness all --versioning semver --ci github
# Equivalente usando el alias corto:
# spec init --dir . --harness all --versioning semver --ci github
```

El CLI creará `.spec/`, `docs/`, las reglas y skills (`backend-spec`, `backend-spec-bootstrap`, `backend-deploy` y `spec-grill` según harness) y el hook `.git/hooks/pre-commit`, pre-configurando `version_file` y `docs/technical/tech-stack.md` con tu ecosistema. Si pasaste `--ci github`, también instalará el guardrail `.github/workflows/backend-spec-check.yml`.

> **Detección inteligente de Scaffold (`v1.2.0+`):** Cuando existe un manifiesto con boilerplate mínimo (`<= 2` archivos fuente reales, `0` subdirectorios de dominio como `modules/`, `controllers/`, `services/`, `repositories/` y `0` suites propias de prueba), `spec init` clasifica automáticamente el directorio como `scaffold` y te orienta hacia la Ceremonia de Fundación en lugar de enviarte a `spec bootstrap`. Si añadiste algunos archivos de arranque extra y deseas forzar el flujo nuevo, usa `--mode greenfield`.

### Paso 3: Ceremonia de Fundación (Día 0)

Antes de implementar endpoints o entidades de dominio, acuerda la base arquitectónica con tu agente de IA:

1. **Stack tecnológico y políticas transversales (`docs/technical/tech-stack.md`):** Documenta runtime, framework HTTP/RPC, ORM/cliente SQL, librería de validación, manejo de errores RFC 7807 y formato de logs JSON.
2. **Modelo de datos inicial (`docs/technical/database-model.md`):** Define el diagrama `erDiagram`, convenciones de claves primarias, trazabilidad (`created_at`, `updated_at`), índices y estrategia de migraciones.
3. **Contratos API y diseño modular (`docs/technical/api-contracts.md` y `docs/technical/component-design.md`):** Fija versionamiento de rutas, autenticación/RBAC, cabeceras de idempotencia (`Idempotency-Key`), timeouts y estructura de capas (*Clean* / Hexagonal / Modular).
4. **Estrategia CI/CD y contrato de variables (`docs/technical/deployment-strategy.md` + `.env.example`):** Activa la skill `backend-deploy` para alinear el flujo `PR -> CI`, `main -> Staging`, `tag vX.Y.Z -> Producción`, declarar variables/secretos por ambiente sin credenciales reales en Git y generar los workflows `ci.yml`/`cd.yml` a medida de tu infraestructura.
4. **Primer requerimiento fundacional (`REQ-CORE-001`) y planificación por iteraciones:**
   - Todo caso de uso `UC-*.md` creado en Greenfield debe quedar vinculado a su correspondiente `REQ-*` en `docs/backlog/pending.md` para evitar especificaciones huérfanas.
   - Propón iteraciones por `Versión Objetivo` (`v0.2.0` para el MVP, `v0.3.0`+ para siguientes iteraciones) y crea cada requerimiento con `--version v0.X.0`:
     ```bash
     # Ejemplo iteracion MVP (v0.2.0):
     spec req:new "Arquitectura Base y Dominio Inicial" --domain core --impact MINOR --version v0.2.0 --uc docs/functional/use-cases/UC-CORE-001-base-domain.md
     ```
5. **Sincronización, implementación y verificación:**
   - Revisa el plan (`/spec-plan` en Claude/Cursor/Windsurf o `/plan` en Antigravity) e implementa el núcleo base con pruebas automatizadas.
   - Ejecuta la sincronización, validación estricta de backlog y cierre inicial:
     ```bash
     spec sync
     spec check --strict-backlog
     spec resolve REQ-CORE-001 --bump
     ```

---

<a id="escenario-b-repositorio-totalmente-vacio"></a>
## Escenario B: Repositorio Totalmente Vacío (*Zero-File Spec-First*)

Utiliza este flujo cuando quieras diseñar el modelo de datos, casos de uso y contratos OpenAPI/HTTP desde cero en un repositorio sin código previo antes de instalar dependencias del lenguaje.

### Paso 1: Inicialización explícita con `--ecosystem` o interactiva (`-i`)

Dentro del directorio vacío (o recién inicializado con `git init`), fija el ecosistema backend objetivo mediante `--ecosystem` y `--mode greenfield` (por defecto sin flags usaría `node`):

```bash
mkdir mi-servicio-api && cd mi-servicio-api
git init

# Ecosistemas soportados:
# node | python | python_legacy | java_maven | kotlin_gradle | java_gradle | rust | go | dotnet
spec init --dir . --ecosystem python --mode greenfield --harness all --versioning semver

# Alternativa interactiva guiada:
# spec init --dir . -i --harness all
```

### Paso 2: Especificación *To-Be* antes de generar el código

1. Trabaja con tu agente (`/spec-grill` o `/grill-me`) para modelar las entidades en `docs/technical/database-model.md`, los endpoints e invariantes de concurrencia en `docs/technical/api-contracts.md` y los casos de uso iniciales en `docs/functional/use-cases/UC-*.md`.
2. Vincula cada `UC-*.md` a su `REQ-*` en `docs/backlog/pending.md` organizando las iteraciones por `Versión Objetivo` (`v0.2.0` MVP, `v0.3.0`+ siguientes iteraciones) con `spec req:new ... --version v0.X.0`, delimitando en **Fronteras y Artefactos** los archivos del proyecto y pruebas iniciales a crear, y ejecuta `spec sync` y `spec check --strict-backlog`.

### Paso 3: Creación posterior del manifiesto y sincronización del stack

1. Una vez aprobado el diseño, crea el manifiesto del proyecto (`pyproject.toml`, `package.json`, `go.mod`, `Cargo.toml`, `pom.xml`, `*.csproj`) y el código base del scaffold (si usas un generador interactivo, ejecútalo en un subdirectorio temporal y traslada los archivos respetando `.spec/`, `docs/` y `.gitignore`).
2. Re-detecta automáticamente el manifiesto recién creado y actualiza `.spec/config.yaml` junto con la tabla `SYNC:TECH_STACK` de `docs/technical/tech-stack.md` sin alterar tus especificaciones vivas:
   ```bash
   # Previsualiza primero si lo deseas:
   spec update --dir . --refresh-stack --dry-run

   # Aplica la deteccion real del manifiesto:
   spec update --dir . --refresh-stack
   ```
3. Sincroniza y verifica antes de confirmar el commit:
   ```bash
   spec sync
   spec check --staged
   ```

---

## Siguiente Paso

- Continúa la operación diaria en [Guía 03: Flujo de Trabajo Diario (Dos Velocidades y Multi-Harness)](03-daily-workflow-two-speeds.md).
- Consulta las banderas completas del CLI en [Guía 04: Referencia de CLI, Harnesses, Estructura y Contratos](04-cli-harnesses-and-contracts.md).
- Vuelve a la portada en [README.md](../README.md).
