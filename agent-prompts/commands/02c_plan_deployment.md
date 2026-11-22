# Comando: 02c_plan_deployment

> **Propósito:** Especificar el impacto del cambio en infraestructura, CI/CD, variables de entorno y estrategia de despliegue (Etapa 2C).

## Instrucciones para el Agente:
1. Activa la skill bajo demanda `backend-deploy` (`.<harness>/skills/backend-deploy/SKILL.md` o equivalente) y abre `docs/technical/deployment-strategy.md` junto con `.spec/templates/_template_deployment.md`.
2. Revisa si el requerimiento implica:
   - Nuevas variables de entorno requeridas (clasificar `vars.*` vs. `secrets.*`/Vault y ambientes `local`/`staging`/`production`; sincronizar `deployment-strategy.md` + `.env.example` + `.github/workflows/*.yml`).
   - Ajustes en el pipeline de CI/CD siguiendo por defecto `PR -> CI`, `main -> Staging`, `tag vX.Y.Z -> Producción` (o adaptación Brownfield/monorepo).
   - Auditoría previa de ambientes mediante `gh variable list --env <env>` y `gh secret list --env <env>`.
   - Modificación en endpoints de observabilidad o health checks (`/health/live`, `/health/ready`).
   - Requisitos especiales de rollout (canary, rolling update) y migraciones *expand-and-contract*.
3. Si el pipeline se modifica, actualiza el diagrama de flujo en Mermaid (`flowchart LR`).
