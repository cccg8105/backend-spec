# Comando: 04_execute_requirement

> **Propósito:** Ejecutar de forma autónoma el Tramo Común (Pasos 7-12) de un requerimiento aprobado dentro de sus fronteras autorizadas, validar con CLI, actualizar Graphify si está disponible y archivar en `changelog.md`. El usuario nunca necesita ejecutar manualmente `backend-spec req:new`, `backend-spec sync`, `backend-spec check` ni `backend-spec resolve`.

## Instrucciones para el Agente (Tramo Común: Pasos 7-12):
Lee el bloque `REQ-*` activo en `docs/backlog/pending.md` y carga únicamente su `Detalle de Cambio` (`docs/backlog/changes/<REQ-ID>.md`, si existe) y sus documentos vivos referenciados.

- **7. Implementación acotada a `Fronteras y Artefactos`:**
  - Si el requerimiento involucra múltiples archivos o componentes, traza un mini-grafo de ejecución interna (apoyándote en `Detalle de Cambio`): implementa primero contratos, tipos e interfaces desacopladas (*test seams*) antes de los componentes dependientes.
  - Modifica **únicamente** los archivos listados en `Fronteras y Artefactos`. Si el hook `PreToolUse` bloquea una edición, registra o actualiza el `REQ-*` y su versión SemVer en `docs/backlog/pending.md`; **nunca evadas el hook**.
  - Respeta invariantes OCL (`pre` -> guardias de dominio, `inv` -> invariantes de entidad, `post` -> aserciones de prueba) y garantías operativas de `docs/technical/api-contracts.md`.
- **8. Pruebas en bucle hasta 100% en verde:**
  - Ejecuta la suite de pruebas del proyecto en bucle hasta que pase al 100% (incluyendo la prueba de regresión o *Spec-First*). Si fallan, vuelve al paso 7.
- **9. `/code-review` + Checklist `Pre-Resolve` + criterios `[x]`:**
  - Realiza `/code-review` del diff verificando que no se introduzcan *code smells* (*Primitive Obsession*, *Shotgun Surgery*, *Feature Envy*) ni fugas de abstracción.
  - Ejecuta el **Checklist `Pre-Resolve`** consolidando deltas de `docs/backlog/changes/<REQ-ID>.md` en los **Documentos Vivos** declarados en el `REQ-*`:
    * **Documentos Vivos Funcionales (`Referencia Funcional` cuando no sea `N/A`):** confirma o enriquece el `UC-*` (incluyendo `PATCH` con `--uc` si reveló un caso borde o `[EX-XX]`) manteniendo `## Historial de Revisiones` <= 3 filas, o declara `Sin impacto`.
    * **Referencias Técnicas:** actualiza los documentos impactados (`api-contracts.md`, `database-model.md`, `component-design.md`, `tech-stack.md`, `deployment-strategy.md`, manteniendo `## Historial de Revisiones` <= 3 filas), o declara `Sin impacto`.
  - Marca con `[x]` los criterios cumplidos en `docs/backlog/pending.md` (y `status: Completado` en `docs/backlog/changes/<REQ-ID>.md` si aplica).
- **10. Validación CLI y Graphify condicional:**
  - Ejecuta `backend-spec sync && backend-spec check` (y `--security` si aplica para dependencias o alertas `REQ-SEC-*`).
  - **Graphify condicional:** Si existe `graphify-out/` y la CLI `graphify` (o la skill `/graphify`) está disponible en el entorno, ejecuta `graphify update` respetando `.graphifyignore`; si no está disponible, omítelo sin bloquear el cierre.
- **11. Resolución autónoma:**
  - Ejecuta `backend-spec resolve <REQ-ID>` (añadiendo `--bump` solo al completar la versión del hito), conservando la referencia a `Detalle de Cambio` en `changelog.md`.
  - Si `resolve` emite `[RELEASE-HINT]`, propón al usuario crear el tag `vX.Y.Z` y el GitHub Release tras hacer merge a `main` (nunca crees ni hagas push de tags de forma silenciosa).
- **12. Confirmación de cierre y hook `Stop`:**
  - Confirma `docs/backlog/pending.md` limpio y el requerimiento archivado en `docs/backlog/changelog.md` (con validación automática del hook `Stop` al cerrar el turno).
