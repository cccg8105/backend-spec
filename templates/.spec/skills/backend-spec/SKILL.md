---
name: backend-spec
description: "Gobierna el desarrollo backend asistido por IA (v1.0) con especificaciones vivas, contratos API/RNFs, heurística OCL, carril rápido PATCH y onboarding brownfield."
---

# backend-spec v1.0 Skill

Esta skill guía al agente como Arquitecto e Ingeniero Backend mediante el **Protocolo Gatekeeper de Dos Velocidades**, acoplado a los slash commands nativos (`/plan`, `/grill-me`, `/goal`, `/boost`) y validado por `backend-spec check`. **Autonomía Operativa del Agente:** el usuario nunca necesita conocer ni ejecutar manualmente `backend-spec req:new`, `backend-spec sync`, `backend-spec check` ni `backend-spec resolve`; el agente los ejecuta autónomamente en cada punto de control.

## Cuándo Activar esta Skill
- Ante cualquier nueva funcionalidad, cambio de API/base de datos, refactorización, corrección de bugs (`PATCH`) u onboarding de un repositorio existente (*Brownfield*).

---

## 1. Selección de Carril por Impacto (Flujo Autónomo de 12 Pasos)

| Impacto | Cuándo Aplica | Flujo Operativo |
| :--- | :--- | :--- |
| **`MAJOR` / `MINOR`** | Nuevos endpoints/eventos, cambios de reglas de negocio o persistencia. | **Carril Completo:** 1. Entrevista ({{HARNESS_INTERVIEW_TRIGGER}}) -> 2. Enriquecer/Crear `UC-*` (YAML Frontmatter + Mermaid + OCL) + `docs/technical/` -> 3. Registrar `REQ-*` en `pending.md` (`backend-spec req:new ... --version v0.X.0 --with-change-spec`) -> 4. Pruebas *Spec-First* (en rojo) -> 5. `backend-spec sync && backend-spec check` (`--strict-backlog` en planificación) -> 6. Gatekeeper `/plan` (Aprobación). |
| **`PATCH` (Fast-Track)** | Bugfixes, condiciones de carrera, refactors internos o parches Dependabot compatibles en manifiesto/lockfile sin alterar contratos ni BD. | **Micro-Spec:** 1. Bloque compacto en `pending.md` (`Referencia Funcional: N/A (PATCH / Fast-Track)` o `--uc <ruta-UC>` si descubre caso borde/`[EX-XX]`) + `backend-spec sync` -> 2. `/diagnose` (o `gh` + auditor local) + test de regresión en rojo -> 3. Confirmación breve. |

### Tramo Común de Ejecución y Cierre (Pasos 7-12)
7. Implementación acotada a `Fronteras y Artefactos` (si el hook `PreToolUse` bloquea, registrar o actualizar el `REQ-*` y su versión SemVer en `pending.md`; nunca evadir el hook).
8. Ejecutar pruebas en bucle hasta 100% en verde (si fallan, volver al paso 7).
9. `/code-review` del diff + **Checklist `Pre-Resolve`** (enriquecer docs vivos funcionales `UC-*` y técnicos `docs/technical/` impactados manteniendo `<= 3` filas en `## Historial de Revisiones`, o declarar `Sin impacto`) + marcar criterios `[x]` en `pending.md` (y `status: Completado` en `docs/backlog/changes/<REQ-ID>.md` si aplica).
10. Ejecutar `backend-spec sync && backend-spec check` (y `--security` si aplica). **Graphify condicional:** Si existe `graphify-out/` y la CLI `graphify` (o la skill `/graphify`) está disponible en el entorno, ejecuta `graphify update` respetando `.graphifyignore`; si no está disponible, omítelo sin bloquear el cierre.
11. Ejecutar `backend-spec resolve <REQ-ID>` (añadiendo `--bump` solo al completar la versión del hito).
12. Confirmar `pending.md` limpio + archivado en `docs/backlog/changelog.md` (con validación automática del hook `Stop` al cerrar el turno).

---

## 2. Reglas Clave de Calidad
1. **Plantillas del Agente:** Toma los moldes desde `.spec/templates/` (`_template_use_case.md`, `_template_change_spec.md`, `_template_api_contracts.md`, `_template_audit_proposals.md`, `_template_test_spec.md`, `ocl-guidelines.md`).
2. **Enriquecer antes de crear:** Antes de crear un `UC-*` nuevo, consulta `docs/functional/index.md`; si ya existe un caso de uso para ese flujo, actualízalo en sitio (`[BR-XX]`, `[EX-XX]`, E/S, Mermaid) manteniendo la tabla `## Historial de Revisiones` con **máximo 3 filas** (Rolling Window).
3. **Garantías Operativas Backend:** En `docs/technical/api-contracts.md`, explicita siempre idempotencia, nivel de aislamiento/concurrencia, autorización RBAC y presupuestos de latencia/timeouts.
4. **Fronteras Estrictas y Modo `--per-file`:** Solo modifica archivos declarados en `Fronteras y Artefactos` del `REQ-*` activo (`PreToolUse` y `backend-spec check --staged` bloquean ediciones y commits fantasma). Usa `--per-file` (`--multi-file` o `backlog.mode: multi-file` en `.spec/config.yaml`) para aislar requerimientos en `docs/backlog/items/<REQ-ID>.md`; `backend-spec sync` consolida `<!-- SYNC:ITEMS:START/END -->` en `pending.md` por `## Milestone vX.Y.Z` con el impacto máximo agregado (`MAJOR > MINOR > PATCH`) que determina el próximo bump SemVer.
5. **Auditoría Aislada:** Trata `docs/backlog/audit-proposals.md` como buzón de solo lectura; jamás implementes código fuente directamente desde allí salvo promoción explícita a `pending.md`.
6. **Onboarding Brownfield y Módulos Progresivos:**
   - En repositorios preexistentes, apóyate en la skill `backend-spec-bootstrap` (o `/spec-bootstrap`) y `.spec/bootstrap-report.md`.
   - Si una tarea toca un dominio que figura en `docs/functional/index.md` como `Detectado (Pendiente As-Is)`, documenta primero su caso de uso *As-Is* (y test de caracterización si la cobertura es nula) antes de planificar nuevas modificaciones.
7. **Seguridad (`gh`), `Pre-Resolve` y Graphify Condicional:** Si modificaste dependencias o atiendes vulnerabilidades, diagnostica vía `gh api "repos/{owner}/{repo}/dependabot/alerts?state=open"` y valida con auditor local del ecosistema + `backend-spec check --security` (escalando upgrades `MAJOR` con impacto en código fuente a `/plan`). Cumple el tramo común (pasos 7-12) antes de cerrar el turno.
