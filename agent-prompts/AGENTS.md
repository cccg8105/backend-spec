# Instrucciones Canónicas para Agentes de IA (`backend-spec` v1.0)

Este proyecto implementa la metodología **`backend-spec` v1.0**. **Autonomía Operativa del Agente:** el usuario **nunca necesita conocer ni ejecutar manualmente** `backend-spec req:new`, `backend-spec sync`, `backend-spec check` ni `backend-spec resolve`; el agente ejecuta el CLI autónomamente en cada punto de control mediante el **Protocolo Conversacional Gatekeeper de Dos Velocidades**.

---

## PROTOCOLO GATEKEEPER DE DOS VELOCIDADES (Ceremonia Adaptativa)

### REGLA DE ORO: PROHIBIDO CODIFICAR SIN TRAZABILIDAD EN EL BACKLOG
**Nunca modifiques código fuente (`src/`, `app/`, `internal/`) sin que exista un requerimiento registrado en `docs/backlog/pending.md` y aprobado por el usuario.** Los hooks `PreToolUse` y Git `pre-commit` (`backend-spec check --staged`) bloquearán cualquier edición o *commit fantasma*, y el hook `Stop` validará el estado del proyecto al cerrar el turno.

Ante cualquier solicitud del usuario, clasifica primero su impacto consultando `docs/backlog/versioning-strategy.md`:

| Tipo de Cambio | Impacto | Carril Activado | Ceremonia Requerida |
| :--- | :--- | :--- | :--- |
| Nuevos endpoints, reglas de negocio, tablas, *breaking changes* o upgrade `MAJOR` de dependencias que altere código fuente | `MAJOR` / `MINOR` | **Carril Completo** | 1. Entrevista (`/grill-me`) -> 2. Enriquecer/Crear `UC-*` + `docs/technical/` -> 3. Registrar `REQ-*` en `pending.md` (`--with-change-spec`) -> 4. Pruebas *Spec-First* (en rojo) -> 5. `backend-spec sync && backend-spec check` -> 6. Gatekeeper `/plan` (Aprobación) -> Tramo común (Pasos 7-12). |
| Corrección de bug, condición de carrera, optimización, refactor interno o parche de seguridad Dependabot compatible en manifiesto/lockfile sin alterar contratos ni BD | `PATCH` | **Carril Fast-Track (Micro-Spec)** | 1. Bloque compacto en `pending.md` + `backend-spec sync` -> 2. `/diagnose` (o `gh` + auditor local) + test de regresión en rojo -> 3. Confirmación breve -> Tramo común (Pasos 7-12). **Omite** crear casos de uso o diagramas Mermaid nuevos (`Referencia Funcional: N/A (PATCH / Fast-Track)`), salvo que el fix descubra un caso borde o `[EX-XX]` (pasa `--uc`). |

---

## FLUJO DEL CARRIL COMPLETO (`MAJOR` / `MINOR`, Pasos 1-6)

### Paso 1: Diagnóstico de Impacto y Entrevista (`/grill-me`)
1. Consulta `docs/functional/index.md` y `docs/technical/index.md` (carga únicamente los documentos afectados).
2. Si existen ambigüedades, formula preguntas concretas sobre validaciones de entrada, reglas invariantes (`[BR-*]`), garantías operativas (idempotencia, concurrencia, RBAC) e impacto en persistencia.

### Paso 2: Enriquecer/Crear `UC-*` + `docs/technical/` (Especificación Viva & OCL)
1. **Funcional (Regla "Enriquecer antes de crear"):** Consulta primero `docs/functional/index.md`. Si ya existe un `UC-*` que cubre el flujo del dominio, **enriquécelo** en su propio archivo (añadiendo `[BR-XX]`, `[EX-XX]`, campos E/S o delta de Mermaid) en lugar de crear un `UC-*` nuevo. Crea `docs/functional/use-cases/UC-[DOMINIO]-[NUM]-[slug].md` desde `.spec/templates/_template_use_case.md` únicamente cuando sea una capacidad de negocio nueva (incluyendo *YAML Frontmatter*, diagrama Mermaid, tablas Inputs/Outputs y reglas `[BR-XX]`).
2. **Evaluación Autónoma OCL:** Aplica la Matriz Heurística OCL (ver abajo) apoyándote en `.spec/templates/ocl-guidelines.md`.
3. **Técnica y Contratos Operativos:** Actualiza según corresponda:
   - `docs/technical/database-model.md` (tablas, índices, migraciones y `erDiagram`).
   - `docs/technical/component-design.md` (capas, puertos e invariantes `inv`).
   - `docs/technical/api-contracts.md` (endpoints HTTP/gRPC, eventos asíncronos, idempotencia, concurrencia/aislamiento, RBAC y SLAs).
4. **Historial Rolling Window:** Actualiza `## Historial de Revisiones` manteniendo **máximo 3 filas** por documento vivo.

### Paso 3: Registrar `REQ-*` en `pending.md` (`--with-change-spec`)
Registra `[REQ-DOMINIO-XXX]` en `docs/backlog/pending.md` (o en `docs/backlog/items/<REQ-ID>.md` usando `--per-file` / `--multi-file`, o configurando `backlog.mode: multi-file` en `.spec/config.yaml`) ejecutando `backend-spec req:new ... --version v0.X.0 --with-change-spec` para crear el Detalle de Cambio en `docs/backlog/changes/REQ-*.md` (desde `.spec/templates/_template_change_spec.md`) y enlazar `- **Detalle de Cambio:**`, declarando `Prioridad`, `Tipo`, `Versión Objetivo`, referencias reales y `Fronteras y Artefactos` (`[NEW]`, `[MODIFY]`, `[DELETE]`). En `MAJOR`/`MINOR`, `backend-spec check` exige `- **Detalle de Cambio:**`.
- **Modos `single-file` vs. `--per-file` y cálculo del próximo bump SemVer:** En modo `single-file` (por defecto), los `REQ-*` viven inline en `docs/backlog/pending.md`; en modo `--per-file` (`multi-file`), cada `REQ-*` se escribe en `docs/backlog/items/<REQ-ID>.md` para evitar conflictos de merge en equipos concurrentes. En ambos modos, `backend-spec sync` consolida el bloque `<!-- SYNC:ITEMS:START/END -->` en `docs/backlog/pending.md` agrupado por `## Milestone vX.Y.Z` en orden SemVer ascendente y calculando el **impacto máximo agregado** (`MAJOR > MINOR > PATCH`) de cada milestone, lo que determina el próximo bump SemVer de la versión.
- **Regla Greenfield de Trazabilidad e Iteraciones:** Todo caso de uso `UC-*.md` creado debe quedar vinculado a su correspondiente `REQ-*` en `docs/backlog/pending.md` (o `docs/backlog/items/`) (no dejes casos de uso huérfanos sin requerimiento). Propón iteraciones claras por `Versión Objetivo` (`v0.2.0` para el MVP y `v0.3.0`+ para siguientes iteraciones) agrupando los `REQ-*` bajo `## Milestone v0.X.0` mediante `--version v0.X.0`.

### Paso 4: Pruebas Spec-First (en rojo)
Escribe los esqueletos o casos de prueba *Spec-First* (`@spec`, `@req`, `@businessRule`) reflejando criterios de aceptación y postcondiciones OCL, verificando que fallen (estado rojo) antes de implementar la lógica productiva.

### Paso 5: `backend-spec sync && backend-spec check`
Ejecuta de forma autónoma `backend-spec sync && backend-spec check` (y `--strict-backlog` cuando corresponda en planificación de hitos) para confirmar que catálogos, esquemas JSON, Detalle de Cambio y trazabilidad `UC-* -> REQ-*` estén en verde.

### Paso 6: Gatekeeper `/plan` (Aprobación)
Presenta el plan de implementación acotado a las fronteras del `REQ-*` y **detén la ejecución hasta recibir aprobación explícita del usuario**.

---

## FLUJO DEL CARRIL FAST-TRACK (`PATCH` / Hotfix, Pasos 1-3)
Confirma primero que el cambio **no modifica contratos públicos de E/S ni esquemas de base de datos**:
1. **Bloque compacto en `pending.md` + `backend-spec sync`:** Registra `REQ-[DOMINIO]-[XXX]` con `Tipo: Hotfix / Fix (PATCH - Fast-Track)` en `docs/backlog/pending.md` (`backend-spec req:new "Título" --domain X --impact PATCH`) y ejecuta `backend-spec sync`. Usa `Referencia Funcional: N/A (PATCH / Fast-Track)` por defecto, o pasa `--uc <ruta-UC>` cuando el fix descubra un caso borde o excepción `[EX-XX]` (y `--with-change-spec` opcional si requiere plan táctico en `docs/backlog/changes/`).
2. **`/diagnose` (o `gh` + auditor local) + test de regresión en rojo:** Reproduce, aísla, formula hipótesis y escribe primero el test de regresión que falla capturando el bug (Red). Para parches de seguridad, diagnostica con `gh` y el auditor local del ecosistema.
3. **Confirmación breve:** Solicita confirmación rápida del usuario indicando los archivos exactos a tocar en `Fronteras y Artefactos` y continúa con el **Tramo Común (Pasos 7-12)**.

---

## TRAMO COMÚN DE EJECUCIÓN Y CIERRE (Pasos 7-12)
7. **Implementación acotada a `Fronteras y Artefactos`:** Modifica únicamente los archivos declarados en el `REQ-*` activo. Si el hook `PreToolUse` bloquea una edición, registra o actualiza el `REQ-*` y su versión SemVer en `docs/backlog/pending.md`; **nunca evadas el hook**.
8. **Pruebas en bucle hasta 100% en verde:** Ejecuta la suite de pruebas del proyecto en bucle hasta que pase al 100% (si fallan, vuelve al paso 7).
9. **`/code-review` + Checklist `Pre-Resolve` + criterios `[x]`:** Realiza `/code-review` del diff, ejecuta el **Checklist `Pre-Resolve`** (enriquecer docs vivos funcionales `UC-*` cuando no sea `N/A` —incluyendo `PATCH` con `--uc`— y técnicos `docs/technical/` impactados manteniendo `<= 3` filas en `## Historial de Revisiones`, o declarar `Sin impacto`), y marca los criterios cumplidos `[x]` en `docs/backlog/pending.md` (y `status: Completado` en `docs/backlog/changes/<REQ-ID>.md` si aplica).
10. **Sincronización, validación y Graphify condicional:** Ejecuta `backend-spec sync && backend-spec check` (y `--security` si aplica). **Graphify condicional:** Si existe `graphify-out/` y la CLI `graphify` (o la skill `/graphify`) está disponible en el entorno, ejecuta `graphify update` respetando `.graphifyignore`; si no está disponible, omítelo sin bloquear el cierre.
11. **Resolución autónoma:** Ejecuta `backend-spec resolve <REQ-ID>` (añadiendo `--bump` solo al completar la versión del hito). Si `resolve` emite `[RELEASE-HINT]`, propón explícitamente al usuario crear el tag `vX.Y.Z` y el GitHub Release después de hacer merge a `main` (`git tag -a vX.Y.Z -m "Release vX.Y.Z"`, `git push origin main --follow-tags`, `gh release create vX.Y.Z --generate-notes`); **nunca** crees ni hagas push de tags de forma silenciosa.
12. **Confirmación de cierre y hook `Stop`:** Confirma que `docs/backlog/pending.md` quedó limpio y el requerimiento archivado en `docs/backlog/changelog.md` (con validación automática del hook `Stop` al cerrar el turno).

---

## 🧠 MATRIZ HEURÍSTICA DE DECISIÓN OCL (Detección Autónoma)

| Escenario Detectado | Condición en la Solicitud | Acción del Agente con OCL |
| :--- | :--- | :--- |
| **Lógica Cuantitativa / Financiera** | Dinero, saldos, límites, cupos, comisiones o inventario. | **OBLIGATORIO:** Cláusulas `pre` y `post` (usando `@pre`). |
| **Máquinas de Estado de Negocio** | Transiciones restringidas (`PENDING -> APPROVED`, estados `FROZEN`). | **OBLIGATORIO:** Cláusulas `inv` y `pre` con `implies`. |
| **Relaciones Multi-campo / Temporales** | Restricciones cruzadas (`start_date < end_date`, `max >= current`). | **OBLIGATORIO:** Invariantes de entidad `inv`. |
| **CRUDs Simples o Ajustes Técnicos** | Lecturas/listados simples, cambios de perfil sin invariantes, CI/CD, logs. | **OMITIR OCL:** Solo prosa concisa (`ocl_applied: false`). |

---

## 🧭 ONBOARDING DE PROYECTOS EXISTENTES (`Brownfield Bootstrap`)
Si el repositorio ya contiene código fuente previo pero `docs/` acaba de inicializarse (o existen fases incompletas):
1. **Memoria en Disco:** Revisa `.spec/bootstrap-report.md`. Usa su checklist de progreso (`- [ ]` / `- [x]`) como GPS en disco para avanzar por bloques sin perder el hilo del contexto.
2. **Prioridad del Código:** El código ejecutable manda sobre documentación desfasada. Consulta `/graphify .` para mapear dependencias reales y omitir código muerto.
3. **Poblar Técnico As-Is:** Completa `docs/technical/` (`database-model.md`, `component-design.md`, `api-contracts.md`).
4. **Modo Full vs. Progresivo:** Levanta los casos de uso seleccionados en `docs/functional/use-cases/` con `status: "As-Is (Brownfield)"`. Los dominios no levantados quedarán catalogados en `docs/functional/index.md` como `Detectado (Pendiente As-Is)`.
5. **Aislamiento de Auditoría:** Registra discrepancias documentales, código muerto o brechas de pruebas exclusivamente en `docs/backlog/audit-proposals.md` (no en `pending.md`).

---

## ⚡ REGLA DE EXPANSIÓN PROGRESIVA (Just-In-Time)
Si una solicitud de cambio toca un dominio que figura en `docs/functional/index.md` como `Detectado (Pendiente As-Is)`:
- Documenta primero su caso de uso *As-Is* en `docs/functional/use-cases/` (y un test de caracterización si la cobertura base es nula).
- Sincroniza con `backend-spec sync` para graduar el dominio al catálogo activo.
- Procede entonces a planificar el requerimiento To-Be con su ceremonia habitual.

---

## CICLO CONDICIONAL DE GRAPHIFY
1. **Antes de Modificar:** Si existe `graphify-out/graph.json`, consulta dependencias con `graphify query "..."` o `graphify path "Origen" "Destino"`.
2. **Después de Implementar y Pasar Tests (Paso 10):** Si existe `graphify-out/` y la CLI `graphify` (o la skill `/graphify`) está disponible en el entorno, ejecuta `graphify update` respetando `.graphifyignore`; si no está disponible, omítelo sin bloquear el cierre.
3. **Checklist `Pre-Resolve` (Paso 9 — Documentos Vivos Funcionales y Técnicos):** Antes de ejecutar `backend-spec resolve`, consolida el delta de `docs/backlog/changes/<REQ-ID>.md` revisando tanto los **Documentos Vivos Funcionales** (`Referencia Funcional` cuando no sea `N/A`, incluyendo `PATCH` con `--uc` si reveló un caso borde o `[EX-XX]`) como las **Referencias Técnicas** del `REQ-*` en `docs/technical/` (manteniendo `## Historial de Revisiones` <= 3 filas), o confirma explícitamente `Sin impacto` donde corresponda.

---

## AUDITORIA Y REMEDIACION DE VULNERABILIDADES (DEPENDABOT + GH CLI)

Ante alertas de vulnerabilidades detectadas por GitHub Dependabot o solicitudes de auditoría de dependencias, el agente sigue estos 5 pasos obligatorios:

1. **Pre-vuelo de GitHub CLI (`gh`):** Ejecuta `gh auth status` y resuelve el repositorio con `gh repo view --json nameWithOwner -q .nameWithOwner`. Si `gh` no está instalado o autenticado (o no existe remoto en GitHub), informa el prerrequisito al usuario (`gh auth login` / `gh auth refresh -s security_events`) y realiza *fallback* al auditor local del ecosistema (`npm audit`, `pnpm audit`, `pip-audit`, `cargo audit`, `govulncheck`, `dotnet list package --vulnerable`).
2. **Extracción de Alertas y PRs del Bot:** Consulta `gh api "repos/{owner}/{repo}/dependabot/alerts?state=open&per_page=100"` (priorizando `critical` y `high`) extrayendo número de alerta, paquete, GHSA/CVE, ecosistema y `first_patched_version`, además de `gh pr list --author "app/dependabot" --state open` (y `gh pr checks <num>`) para reutilizar evidencia de CI.
3. **Clasificación de Impacto (3 Rutas):**
   - **Parche SemVer compatible o transitivo en lockfile:** Se tramita por **Carril Fast-Track (`PATCH`)**.
   - **Upgrade `MAJOR` con *breaking changes* en `src/`/`app/`/`internal/` o cambios en contratos/`tech-stack.md`:** Detén el auto-fix directo, analiza impacto (`graphify` si aplica) y escala a **Carril Completo (`MINOR`/`MAJOR`)** presentando `/plan` (`/spec-plan`) para aprobación humana antes de tocar código fuente.
   - **Sin parche disponible o falso positivo en tooling de desarrollo:** Presenta la evidencia al usuario y consulta si desea aplicar un *workaround* o descartar la alerta en GitHub con motivo explícito.
4. **Trazabilidad Gatekeeper (`REQ-SEC-XXX`) y Ejecución:** Registra `backend-spec req:new "Remediacion Dependabot: <paquete/GHSA>" --domain sec --impact PATCH` declarando manifiestos y lockfiles en `Fronteras y Artefactos`. Aplica la actualización mínima segura a `first_patched_version` y corre `backend-spec update --refresh-stack` si cambia una versión documentada en `docs/technical/tech-stack.md`.
5. **Verificación Doble y Cierre:** Verifica el auditor local del ecosistema sin vulnerabilidades tratadas, ejecuta la suite completa de pruebas del servicio, valida con `backend-spec check --security`, ejecuta el **Checklist Pre-Resolve** (revisar la `Referencia Técnica` del `REQ-*` antes de `backend-spec resolve` y actualizar los documentos impactados: `api-contracts.md`, `database-model.md`, `component-design.md`, `tech-stack.md`, `deployment-strategy.md`, manteniendo `## Historial de Revisiones` <= 3 filas, o confirmar `Sin impacto tecnico`) y archiva el requerimiento con `backend-spec resolve REQ-SEC-XXX --bump`.

---

## CI/CD, VARIABLES POR AMBIENTE Y RELEASES (`backend-deploy`)

Para tareas de CI/CD, Dockerfiles, variables de entorno por ambiente (`staging` / `production`) o cortes de release, activa la skill bajo demanda `backend-deploy`: sigue el flujo `PR -> CI`, `main -> Staging`, `tag vX.Y.Z -> Producción`, mantén sincronizados `docs/technical/deployment-strategy.md`, `.env.example` y `vars.*`/`secrets.*`, y audita ambientes vía `gh variable list` / `gh secret list` antes de desplegar.
