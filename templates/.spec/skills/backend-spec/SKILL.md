---
name: backend-spec
description: "Gobierna el desarrollo backend asistido por IA (v1.0) con especificaciones vivas, contratos API/RNFs, heurística OCL, carril rápido PATCH y onboarding brownfield."
---

# backend-spec v1.0 Skill

Esta skill guía al agente como Arquitecto e Ingeniero Backend mediante el **Protocolo Gatekeeper de Dos Velocidades**, acoplado a los slash commands nativos (`/plan`, `/grill-me`, `/goal`, `/boost`) y validado por `backend-spec check`.

## Cuándo Activar esta Skill
- Ante cualquier nueva funcionalidad, cambio de API/base de datos, refactorización, corrección de bugs (`PATCH`) u onboarding de un repositorio existente (*Brownfield*).

---

## 1. Selección de Carril por Impacto

| Impacto | Cuándo Aplica | Flujo Operativo |
| :--- | :--- | :--- |
| **`MAJOR` / `MINOR`** | Nuevos endpoints/eventos, cambios de reglas de negocio o persistencia. | **Carril Completo:** {{HARNESS_INTERVIEW_TRIGGER}} -> Consultar `docs/functional/index.md` (**Enriquecer antes de crear** `UC-*` con YAML Frontmatter + Mermaid + OCL heurístico) -> `docs/technical/` (`api-contracts.md`, `database-model.md`, `component-design.md`) -> Test *Spec-First* -> `pending.md` + Detalle de Cambio (`spec req:new ... --version v0.X.0 --with-change-spec`) -> `backend-spec sync` & `check --strict-backlog` -> Gatekeeper `/plan` -> `Checklist Pre-Resolve`. |
| **`PATCH` (Fast-Track)** | Bugfixes, condiciones de carrera, refactors internos o parches Dependabot compatibles en manifiesto/lockfile sin alterar contratos ni BD. | **Micro-Spec:** Sin caso de uso ni Mermaid nuevos (`Referencia Funcional: N/A (PATCH / Fast-Track)`), salvo que el fix descubra un caso borde o `[EX-XX]` (pasa `--uc <ruta-UC>` para enriquecer el `UC-*` existente). Registra `REQ-* (PATCH)` (`REQ-SEC-*` si es seguridad) en `pending.md` -> `backend-spec sync` -> Diagnóstico (`/diagnose` o `gh` + auditor local) + test de regresión -> Confirmación breve -> Fix -> `Checklist Pre-Resolve`. |

---

## 2. Reglas Clave de Calidad
1. **Plantillas del Agente:** Toma los moldes desde `.spec/templates/` (`_template_use_case.md`, `_template_change_spec.md`, `_template_api_contracts.md`, `_template_audit_proposals.md`, `_template_test_spec.md`, `ocl-guidelines.md`).
2. **Enriquecer antes de crear:** Antes de crear un `UC-*` nuevo, consulta `docs/functional/index.md`; si ya existe un caso de uso para ese flujo, actualízalo en sitio (`[BR-XX]`, `[EX-XX]`, E/S, Mermaid) manteniendo la tabla `## Historial de Revisiones` con **máximo 3 filas** (Rolling Window).
3. **Garantías Operativas Backend:** En `docs/technical/api-contracts.md`, explicita siempre idempotencia, nivel de aislamiento/concurrencia, autorización RBAC y presupuestos de latencia/timeouts.
4. **Fronteras Estrictas:** Solo modifica archivos declarados en `Fronteras y Artefactos` del `REQ-*` activo (`backend-spec check --staged` bloquea commits fantasma).
5. **Auditoría Aislada:** Trata `docs/backlog/audit-proposals.md` como buzón de solo lectura; jamás implementes código fuente directamente desde allí salvo promoción explícita a `pending.md`.
6. **Onboarding Brownfield y Módulos Progresivos:**
   - En repositorios preexistentes, apóyate en la skill `backend-spec-bootstrap` (o `/spec-bootstrap`) y `.spec/bootstrap-report.md`.
   - Si una tarea toca un dominio que figura en `docs/functional/index.md` como `Detectado (Pendiente As-Is)`, documenta primero su caso de uso *As-Is* (y test de caracterización si la cobertura es nula) antes de planificar nuevas modificaciones.
7. **Cierre (`Checklist Pre-Resolve`), Seguridad (`gh`) y Graphify:** Si modificaste dependencias o atiendes vulnerabilidades, diagnostica vía `gh api "repos/{owner}/{repo}/dependabot/alerts?state=open"` y valida con auditor local del ecosistema + `backend-spec check --security` (escalando upgrades `MAJOR` con impacto en código fuente a `/plan`). Al pasar los tests al 100%, ejecuta `graphify update` en consola (o `/graphify . --update` si existe `graphify-out/`), ejecuta el **Checklist Pre-Resolve** consolidando el delta de `docs/backlog/changes/<REQ-ID>.md` tanto en la `Referencia Funcional` (cuando no sea `N/A`, incluyendo `PATCH` con `--uc`) como en la `Referencia Técnica` (`api-contracts.md`, `database-model.md`, `component-design.md`, `tech-stack.md`, `deployment-strategy.md`, manteniendo `## Historial de Revisiones` <= 3 filas), y archiva con `backend-spec resolve <REQ-ID> [--bump]`.
