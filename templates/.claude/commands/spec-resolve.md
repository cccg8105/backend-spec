# Comando Claude Code: /spec-resolve

Resuelve y cierra de forma autónoma el requerimiento completado en `backend-spec` v1.0 siguiendo el tramo de cierre (Pasos 7-12). El usuario nunca necesita conocer ni ejecutar manualmente `backend-spec req:new`, `backend-spec sync`, `backend-spec check` ni `backend-spec resolve`.

- **Prerrequisito (Pasos 7-8):** La implementación está acotada a `Fronteras y Artefactos` (sin evadir `PreToolUse`; si bloqueó, registra o actualiza el `REQ-*` y su versión SemVer en `pending.md`) y todas las pruebas pasan al 100% en verde.
- **Paso 9 (`/code-review` + Checklist `Pre-Resolve` + criterios `[x]`):**
  - Ejecuta `/code-review` sobre el diff verificando calidad y ausencia de *code smells*.
  - Completa el **Checklist `Pre-Resolve`**: enriquece los documentos vivos funcionales `UC-*` (cuando no sea `N/A`, incluyendo `PATCH` con `--uc`) y técnicos `docs/technical/` impactados manteniendo `<= 3` filas en `## Historial de Revisiones`, o declara `Sin impacto`.
  - Marca los criterios cumplidos `[x]` en `docs/backlog/pending.md` (y `status: Completado` en `docs/backlog/changes/<REQ-ID>.md` si aplica).
- **Paso 10 (Validación CLI + Graphify condicional):**
  - Ejecuta `backend-spec sync && backend-spec check` (y `--security` + auditor local del ecosistema si aplica para dependencias o alertas `REQ-SEC-*`).
  - **Graphify condicional:** Si existe `graphify-out/` y la CLI `graphify` (o la skill `/graphify`) está disponible en el entorno, ejecuta `graphify update` respetando `.graphifyignore`; si no está disponible, omítelo sin bloquear el cierre.
- **Paso 11 (Resolución):**
  - Ejecuta `backend-spec resolve <REQ-ID>` (añadiendo `--bump` solo al completar la versión del hito).
- **Paso 12 (Confirmación y hook `Stop`):**
  - Confirma `docs/backlog/pending.md` limpio y el requerimiento archivado en `docs/backlog/changelog.md` (con validación automática del hook `Stop` al cerrar el turno).
