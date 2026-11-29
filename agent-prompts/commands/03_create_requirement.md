# Comando: 03_create_requirement

> **Propósito:** Sintetizar las especificaciones en un requerimiento atómico del backlog (`docs/backlog/pending.md`) con fronteras estrictas de archivos, validado contra `schemas/requirement.schema.json`.

## Instrucciones para el Agente:
1. Consulta `docs/backlog/versioning-strategy.md` para clasificar el impacto y el carril:
   - `MAJOR` / `MINOR` → **Carril Completo** (exige caso de uso funcional y referencias técnicas existentes).
   - `PATCH` → **Carril Fast-Track** (permite `Referencia Funcional: N/A (PATCH / Fast-Track)` si no cambia comportamiento contratado).
2. Asigna un ID único `REQ-[DOMINIO]-[NUMERO]` verificando tanto `pending.md` como `changelog.md` (o ejecuta `backend-spec req:new ... --version v0.X.0`).
   - En proyectos Greenfield, todo `UC-*.md` creado debe quedar vinculado a su `REQ-*` en `docs/backlog/pending.md` agrupado por iteración (`v0.2.0` MVP, `v0.3.0`+ siguientes iteraciones).
3. Declara obligatoriamente:
   - **Prioridad:** `P1`, `P2` o `P3`.
   - **Tipo:** `Feature (MAJOR|MINOR)` o `Hotfix / Fix (PATCH - Fast-Track)`.
   - **Versión Objetivo:** Milestone de la iteración (ej. `v0.2.0` MVP, `v0.3.0`, `v1.1.0`).
   - **Referencias:** Rutas reales en `docs/` (incluyendo `docs/technical/api-contracts.md` si toca transporte o RNFs).
   - **Fronteras y Artefactos:** Archivos exactos (`[NEW]`, `[MODIFY]`, `[DELETE]`) coherentes con la extensión del proyecto configurada en `.spec/config.yaml`.
   - **Criterios de Aceptación:** Casillas `- [ ]` verificables mediante tests automatizados.
4. **Scaffolding BDD / Protocolo de Diagnóstico y Regresión:**
   - En `MAJOR`/`MINOR`: genera el esqueleto *Spec-First* basándote en `.spec/templates/_template_test_spec.md` con anotaciones `@spec`, `@req` y `@businessRule`.
   - En `PATCH` (Fast-Track): aplica el protocolo formal de depuración (`/diagnose`):
     1. Reproducción determinista del error.
     2. Aislamiento del caso mínimo reproducible.
     3. Formulación explícita de hipótesis de causa raíz.
     4. Preparación de la prueba de regresión automatizada permanente (que capture el fallo en fase Red antes de aplicar la solución).
5. Ejecuta `backend-spec sync` y `backend-spec check --strict-backlog` (o `backend-spec check`) para validar integridad de enlaces, esquemas y cobertura `UC-* -> REQ-*`.
6. **Gatekeeper:** Presenta el plan (`/plan` en modo completo o resumen de diagnóstico y test de regresión en `PATCH`) y espera aprobación del usuario antes de tocar código fuente.
