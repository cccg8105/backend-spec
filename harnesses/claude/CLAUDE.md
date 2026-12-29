<!-- BACKEND-SPEC:START -->
# Instrucciones del Proyecto: backend-spec v1.0 (Claude Code)

Este repositorio opera bajo **`backend-spec` v1.0** con validación `PreToolUse`, `pre-commit` (`backend-spec check --staged`) y hook `Stop`. **Autonomía Operativa del Agente:** el usuario nunca necesita conocer ni ejecutar manualmente `backend-spec req:new`, `backend-spec sync`, `backend-spec check` ni `backend-spec resolve`; el agente los ejecuta autónomamente en cada punto de control.

## Slash Commands Integrados
- **`/plan`**: Gatekeeper obligatorio antes de implementar cambios `MAJOR` o `MINOR`.
- **`/diff`**: Audita que los archivos modificados coincidan exactamente con las fronteras del `REQ-*`.
- **`/compact`**: Compacta contexto preservando el `REQ-*` activo y enlaces a `docs/`.
- **Comandos en `.claude/commands/`**:
  - `/spec-plan`: Flujo guiado de dos velocidades (`MAJOR`/`MINOR` completo vs `PATCH` Fast-Track).
  - `/spec-grill`: Entrevista técnica interactiva (con `AskUserQuestion`) para destrabar reglas de negocio y contratos.
  - `/spec-bootstrap`: Onboarding de repositorios existentes (*Brownfield*) con checklist persistente en `.spec/bootstrap-report.md`.
  - `/spec-resolve`: Cierre y archivado seguro con `backend-spec resolve <REQ-ID> [--bump]`.

## Protocolo Gatekeeper de Dos Velocidades (Flujo Autónomo de 12 Pasos)
1. **Prohibido codificar sin backlog:** Ningún archivo de código fuente puede modificarse sin estar listado en las fronteras de un `REQ-*` activo en `docs/backlog/pending.md`.
2. **Carril Completo (`MAJOR` / `MINOR`, Pasos 1-6):**
   - `1.` Entrevista (`/spec-grill`). Si el cambio toca un módulo `Detectado (Pendiente As-Is)` en `docs/functional/index.md`, levanta primero su caso de uso *As-Is*.
   - `2.` Enriquecer/Crear `UC-*` en `docs/functional/use-cases/` (YAML Frontmatter + Mermaid + OCL heurístico) + `docs/technical/` (`<= 3` filas en `## Historial de Revisiones`).
   - `3.` Registrar `REQ-*` en `pending.md` (`backend-spec req:new ... --version v0.X.0 --with-change-spec`).
   - `4.` Pruebas *Spec-First* (en rojo).
   - `5.` Ejecutar `backend-spec sync && backend-spec check`.
   - `6.` Gatekeeper `/plan` (Aprobación antes de tocar código fuente).
3. **Carril Fast-Track (`PATCH` / Hotfix, Pasos 1-3):**
   - `1.` Bloque compacto `REQ-* (PATCH)` en `pending.md` (`Referencia Funcional: N/A (PATCH / Fast-Track)` o `--uc <ruta-UC>` si descubre caso borde/`[EX-XX]`) + `backend-spec sync`.
   - `2.` `/diagnose` (o `gh` + auditor local) + test de regresión en rojo.
   - `3.` Confirmación breve con los archivos exactos a modificar.
4. **Tramo Común de Ejecución y Cierre (Pasos 7-12):**
   - `7.` Implementación acotada a `Fronteras y Artefactos` (si el hook `PreToolUse` bloquea, registrar o actualizar el `REQ-*` y su versión SemVer en `pending.md`; nunca evadir el hook).
   - `8.` Ejecutar pruebas en bucle hasta 100% en verde (si fallan, volver al paso 7).
   - `9.` `/code-review` del diff + **Checklist `Pre-Resolve`** (enriquecer docs vivos funcionales `UC-*` y técnicos `docs/technical/` impactados manteniendo `<= 3` filas en `## Historial de Revisiones`, o declarar `Sin impacto`) + marcar criterios `[x]` en `pending.md` (y `status: Completado` en `docs/backlog/changes/<REQ-ID>.md` si aplica).
   - `10.` Ejecutar `backend-spec sync && backend-spec check` (y `--security` si aplica). **Graphify condicional:** Si existe `graphify-out/` y la CLI `graphify` (o la skill `/graphify`) está disponible en el entorno, ejecuta `graphify update` respetando `.graphifyignore`; si no está disponible, omítelo sin bloquear el cierre.
   - `11.` Ejecutar `backend-spec resolve <REQ-ID>` (añadiendo `--bump` solo al completar la versión del hito).
   - `12.` Confirmar `pending.md` limpio + archivado en `docs/backlog/changelog.md` (con validación automática del hook `Stop` al cerrar el turno).
5. **Gobernanza Brownfield y Auditoría:**
   - Trata `docs/backlog/audit-proposals.md` como solo lectura; nunca implementes código directamente desde allí salvo promoción explícita a `pending.md`.
6. **Seguridad y Dependabot (`gh` CLI):**
   - Ante alertas de vulnerabilidades en paquetes, verifica `gh auth status`, diagnostica con `gh api "repos/{owner}/{repo}/dependabot/alerts?state=open"`, `gh pr list --author "app/dependabot"` y el auditor local del ecosistema. Tramita parches compatibles por **Fast-Track (`PATCH`)** bajo `REQ-SEC-*` y valida con `backend-spec check --security`; si exige un upgrade `MAJOR` con impacto en código fuente o contratos, escala a `/spec-plan`.
7. **CI/CD y Releases (`backend-deploy`):** Para pipelines, variables por ambiente (`.env.example` + `vars.*`/`secrets.*`) o cortes `tag vX.Y.Z`, activa `.claude/skills/backend-deploy/SKILL.md` (`PR -> CI`, `main -> Staging`, `tag -> Producción` y auditoría con `gh variable/secret list`).
<!-- BACKEND-SPEC:END -->
