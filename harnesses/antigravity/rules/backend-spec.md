<!-- BACKEND-SPEC:START -->
# Regla de Trabajo: backend-spec v1.0 (Google Antigravity)

Este proyecto opera bajo **`backend-spec` v1.0**. **Autonomía Operativa del Agente:** el usuario nunca necesita conocer ni ejecutar manualmente `backend-spec req:new`, `backend-spec sync`, `backend-spec check` ni `backend-spec resolve`; el agente los ejecuta autónomamente en cada punto de control integrando los Slash Commands nativos de Antigravity con el **Protocolo Gatekeeper de Dos Velocidades**.

---

## Integración con Slash Commands Nativos de Antigravity

| Slash Command | Momento de Activación | Acción Obligatoria |
| :--- | :--- | :--- |
| **`/grill-me`** | **Entrevista (`MAJOR`/`MINOR`)** | Formula preguntas estructuradas ante ambigüedades en reglas de negocio, contratos API o RNFs (idempotencia, concurrencia, RBAC). |
| **`/boost`** | **Impacto `MAJOR`** | Activa razonamiento profundo ante *breaking changes*, migraciones delicadas o concurrencia financiera. |
| **`/plan`** | **Gatekeeper (`MAJOR`/`MINOR`)** | Genera el artefacto de plan (`RequestFeedback: true`) heredando las fronteras del `REQ-*`. Espera aprobación antes de tocar código fuente. |
| **`/goal`** | **Ejecución de Milestones** | Ejecuta secuencialmente múltiples `REQ-*` verificando pruebas, `backend-spec check` y `backend-spec resolve`. |
| **`/compact`** | **Gestión de Contexto** | Compacta sesiones largas preservando el `REQ-*` activo y los enlaces a `docs/`. |

---

## Protocolo de Dos Velocidades (Flujo Autónomo de 12 Pasos)

### 1. Carril Completo (`MAJOR` / `MINOR` — Pasos 1-6)
1. **Entrevista (`/grill-me`):** Revisa `docs/functional/index.md` y `docs/technical/index.md`, y aclara reglas `[BR-*]`, excepciones y garantías operativas.
2. **Enriquecer/Crear `UC-*` + `docs/technical/`:**
   - Crea o enriquece el caso de uso en `docs/functional/use-cases/` desde `.spec/templates/_template_use_case.md` (YAML Frontmatter + Mermaid + OCL heurístico en lógica financiera/cupos/estados).
   - Actualiza `docs/technical/` (`database-model.md`, `component-design.md`, `api-contracts.md`) manteniendo `<= 3` filas en `## Historial de Revisiones`.
3. **Registrar `REQ-*` en `pending.md` (`--with-change-spec`):** Ejecuta `backend-spec req:new ... --version v0.X.0 --with-change-spec` declarando fronteras exactas.
4. **Pruebas Spec-First (en rojo):** Genera esqueletos/pruebas BDD (`@spec`, `@req`, `@businessRule`) que fallen antes de implementar.
5. **`backend-spec sync && backend-spec check`:** Sincroniza catálogos y valida esquemas, enlaces y `Detalle de Cambio`.
6. **Gatekeeper `/plan` (Aprobación):** Presenta el plan interactivo y espera confirmación antes de modificar código fuente.

### 2. Carril Fast-Track (`PATCH` / Hotfix — Pasos 1-3)
1. **Bloque compacto en `pending.md` + `backend-spec sync`:** Omite crear casos de uso o Mermaid nuevos (`Referencia Funcional: N/A (PATCH / Fast-Track)` o `--uc <ruta-UC>` si descubre caso borde/`[EX-XX]`), registra `REQ-* (PATCH)` y ejecuta `backend-spec sync`.
2. **`/diagnose` (o `gh` + auditor local) + test de regresión en rojo:** Aísla el defecto y crea el test de regresión que falla antes de editar código.
3. **Confirmación breve:** Confirma con el usuario los archivos exactos a modificar y continúa con el Tramo Común.

### 3. Tramo Común de Ejecución y Cierre (Pasos 7-12)
7. **Implementación acotada a `Fronteras y Artefactos`:** Si el hook `PreToolUse` bloquea, registra o actualiza el `REQ-*` y su versión SemVer en `pending.md`; nunca evadas el hook.
8. **Pruebas en bucle hasta 100% en verde:** Si alguna prueba falla, vuelve al paso 7.
9. **`/code-review` + Checklist `Pre-Resolve` + criterios `[x]`:** Revisa el diff, enriquece docs vivos funcionales `UC-*` y técnicos `docs/technical/` impactados manteniendo `<= 3` filas en `## Historial de Revisiones` (o declara `Sin impacto`), y marca criterios `[x]` en `pending.md` (y `status: Completado` en `docs/backlog/changes/<REQ-ID>.md` si aplica).
10. **Validación CLI y Graphify condicional:** Ejecuta `backend-spec sync && backend-spec check` (y `--security` si aplica). Si existe `graphify-out/` y la CLI `graphify` (o la skill `/graphify`) está disponible en el entorno, ejecuta `graphify update` respetando `.graphifyignore`; si no está disponible, omítelo sin bloquear el cierre.
11. **Resolución autónoma:** Ejecuta `backend-spec resolve <REQ-ID>` (añadiendo `--bump` solo al completar la versión del hito).
12. **Confirmación y hook `Stop`:** Confirma `pending.md` limpio + archivado en `docs/backlog/changelog.md` (con validación automática del hook `Stop` al cerrar el turno).

### 4. Gobernanza Brownfield y Expansión Progresiva
- En repositorios existentes, consulta `.spec/bootstrap-report.md` para continuar la checklist de progreso de la skill `backend-spec-bootstrap`.
- Si un requerimiento toca un módulo listado como `Detectado (Pendiente As-Is)` en `docs/functional/index.md`, documenta primero su caso de uso *As-Is* antes de planificar los cambios nuevos.
- Trata `docs/backlog/audit-proposals.md` como solo lectura (no ejecutes sus propuestas salvo promoción explícita a `pending.md`).

### 5. Seguridad y Dependabot (`gh` CLI)
- Ante alertas de vulnerabilidades en paquetes, verifica `gh auth status`, diagnostica con `gh api "repos/{owner}/{repo}/dependabot/alerts?state=open"`, `gh pr list --author "app/dependabot"` y el auditor local del ecosistema (`pip-audit`, `npm/pnpm audit`, `cargo audit`, `govulncheck`, `dotnet list package --vulnerable`).
- Tramita parches compatibles o actualizaciones de lockfile por **Fast-Track (`PATCH`)** bajo `REQ-SEC-*` y valida con `backend-spec check --security`; si exige un upgrade `MAJOR` con cambios en código fuente o contratos, escala a planificación (`/plan`).

### 6. CI/CD, Variables por Ambiente y Releases (`backend-deploy`)
- Para configurar pipelines (`.github/workflows/`), `Dockerfile`, variables de entorno por ambiente o preparar un tag de release, activa la skill `.agents/skills/backend-deploy/SKILL.md` (`PR -> CI`, `main -> Staging`, `tag vX.Y.Z -> Producción`, `.env.example` sin secretos y auditoría previa con `gh variable/secret list`).
<!-- BACKEND-SPEC:END -->
