# Windsurf Cascade Workflow: /spec-execute

**Autonomia Operativa del Agente:** el usuario nunca necesita conocer ni ejecutar manualmente `backend-spec req:new`, `backend-spec sync`, `backend-spec check` ni `backend-spec resolve`; el agente los ejecuta autonomamente siguiendo los Pasos 7-12.

1. Read the highest-priority active `REQ-*` in `docs/backlog/pending.md` (and only its referenced `docs/functional/`, `docs/technical/`, and `docs/backlog/changes/<REQ-ID>.md` specs).
2. Confirm Red tests exist first (`@spec`, `@req`, `@businessRule` for `MAJOR`/`MINOR`, or regression test via `/diagnose` for `PATCH` Fast-Track). For `PATCH`, ensure the compact block was registered with `backend-spec sync`.
3. **Step 7 — Implementation bounded to `Fronteras y Artefactos`:** Modify ONLY the declared files. If `PreToolUse` blocks, register or update the `REQ-*` and its SemVer target version in `pending.md`; never bypass the hook.
4. **Step 8 — Test loop:** Run automated tests in a loop until 100% green (if any fail, return to Step 7).
5. **Step 9 — `/code-review` + `Pre-Resolve` + `[x]`:** Review the diff with `/code-review`, run the **Checklist `Pre-Resolve`** (enrich impacted functional `UC-*` and technical `docs/technical/` living docs keeping `<= 3` filas en `## Historial de Revisiones`, or declare `Sin impacto`), and mark acceptance criteria `[x]` in `docs/backlog/pending.md` (and `status: Completado` in `docs/backlog/changes/<REQ-ID>.md` if applicable).
6. **Step 10 — `backend-spec sync && backend-spec check` + conditional Graphify:** Run `backend-spec sync && backend-spec check` (and `--security` + local package auditor if resolving `REQ-SEC-*` / dependency updates). Si existe `graphify-out/` y la CLI `graphify` (o la skill `/graphify`) esta disponible en el entorno, ejecuta `graphify update` respetando `.graphifyignore`; si no esta disponible, omitelo sin bloquear el cierre.
7. **Step 11 — Resolve:** Run `backend-spec resolve <REQ-ID>` (add `--bump` only when completing the milestone version).
8. **Step 12 — Confirm closure:** Verify `docs/backlog/pending.md` is clean and the requirement is archived in `docs/backlog/changelog.md` (with automatic `Stop` hook validation when closing the turn).
