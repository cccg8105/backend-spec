# Historial de Requerimientos y Releases (Changelog) — backend-spec

> Este documento contiene el registro inmutable de requerimientos completados del backlog interno de `backend-spec`.
> Se actualiza automáticamente mediante `backend-spec resolve <REQ-ID> [--bump]`.

---

## Release v1.2.0 - Línea Base del Backlog Interno
*Fecha de inicialización: 2027-01-01*

- **`[INIT]` Adopción de backlog unificado en `backend-spec`**
  - Configuración inicial de `docs/backlog/` (`pending.md`, `index.md`, `changelog.md`) con soporte `single-file`, `--per-file` (`items/`) y bloque consolidado `SYNC:ITEMS`.

---

## Release v1.3.0 (Actualizado: 2027-01-01)

### [REQ-BACK-CORE-001] Sugerencia de tags y GitHub Releases al cerrar hitos
- **Fecha de Resolución:** `2027-01-01`
- **Prioridad:** P2
- **Tipo:** Feature (MINOR)
- **Versión Objetivo:** `v1.3.0`
- **Referencia Funcional:** `N/A`
- **Referencia Técnica:** `N/A`

#### Fronteras y Artefactos:
- **Artefactos a Modificar / Crear:**
  - `cli/backend_spec/commands/resolve_cmd.py` [MODIFY]
  - `agent-prompts/AGENTS.md` [MODIFY]
  - `agent-prompts/commands/04_execute_requirement.md` [MODIFY]
  - `guides/03-daily-workflow-two-speeds.md` [MODIFY]
  - `cli/tests/test_release_hint.py` [NEW]
  - `CHANGELOG.md` [MODIFY]
- **Restricciones:**
  - Mantener compatibilidad con flujos existentes de `backend-spec resolve` y no crear ni hacer push de tags de forma silenciosa.

#### Criterios de Aceptación:
- [x] Emitir `[RELEASE-HINT]` en `resolve_cmd.py` cuando `--bump` se pasa o cuando no quedan requerimientos activos en el milestone `vX.Y.Z`, e imprimir `[INFO]` con el conteo restante cuando aún quedan requerimientos.
- [x] Actualizar `agent-prompts/AGENTS.md`, `agent-prompts/commands/04_execute_requirement.md` y `guides/03-daily-workflow-two-speeds.md` indicando proponer tag y GitHub Release tras merge a `main` sin crear ni hacer push de tags silenciosamente.
- [x] Cubrir los tres escenarios en `cli/tests/test_release_hint.py` y verificar la suite completa y `bump_version.py --check`.
