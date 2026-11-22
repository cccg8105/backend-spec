---
name: backend-deploy
description: "Gobierna pipelines CI/CD backend, GitHub Environments (staging/production), contrato de variables de entorno (.env.example + vars/secrets), Docker multi-stage y corte seguro de releases/tags."
---

# backend-deploy Skill

Activa esta skill bajo demanda cuando una tarea cree o modifique pipelines CI/CD (`.github/workflows/`), `Dockerfile`, variables de entorno por ambiente, migraciones de despliegue o prepare un release/tag.

---

## 1. Modelo de Ramas y Promoción
- **Estándar por defecto:** `PR -> CI (checks + tests)`, `main -> Staging (GitHub Env: staging)`, `tag vX.Y.Z -> Producción (GitHub Env: production)`.
- **Excepción Brownfield:** Si el repositorio ya opera un modelo GitFlow o CI corporativo previo (GitLab CI, Azure Pipelines, Jenkins), respeta ese pipeline en `docs/technical/deployment-strategy.md` salvo aprobación explícita para migrarlo.
- **Excepción Monorepo:** Configura filtros `paths:` por directorio del servicio y utiliza tags prefijados (`api-vX.Y.Z`) para no disparar despliegues cruzados.

---

## 2. Contrato de Variables de Entorno por Ambiente
1. **Separación estricta `vars` vs. `secrets`:**
   - Valores de configuración no sensibles (`APP_ENV`, `PORT`, `LOG_LEVEL`, timeouts, feature flags) -> **GitHub Environment Variables** (`${{ vars.NOMBRE }}`).
   - Credenciales, tokens, llaves privadas y cadenas con password (`DATABASE_URL`, `JWT_SECRET`) -> **GitHub Environment Secrets** (`${{ secrets.NOMBRE }}`) o Secret Manager / Vault vía OIDC.
   - **Prohibido** versionar archivos `.env.staging` o `.env.production` con credenciales reales en Git.
2. **Sincronización obligatoria de 3 puntos:** Cada variable añadida o modificada debe quedar registrada bajo un `REQ-*` activo simultáneamente en:
   - `docs/technical/deployment-strategy.md` (tabla de variables con tipo `var`/`secret`, ambientes y origen).
   - `.env.example` en la raíz del proyecto (claves requeridas con ejemplos sin secretos).
   - `.github/workflows/*.yml` (consumo coherente con `vars.*` / `secrets.*`).

---

## 3. Auditoría Pre-Despliegue con GitHub CLI (`gh`)
Antes de crear o ejecutar un despliegue hacia `staging` o `production`, verifica las claves declaradas en cada GitHub Environment sin exponer secretos:

```bash
gh auth status
gh variable list --env staging
gh secret list --env staging
gh variable list --env production
gh secret list --env production
```

Si falta alguna variable o secreto declarado en `docs/technical/deployment-strategy.md` / `.env.example`, detén el corte y repórtalo al usuario antes de desplegar.

---

## 4. Generación de CI/CD a Medida (Día 0 y Evolución)
Durante `REQ-CORE-001` (o al introducir infraestructura en `02c_plan_deployment`):
1. Genera workflows `ci.yml` / `cd.yml` adaptados al ecosistema real (`docs/technical/tech-stack.md`) y al proveedor elegido (no sobreescribas `backend-spec-check.yml` si tiene el marcador `# BACKEND-SPEC-CI-MANAGED`).
2. Asegura en contenedores: `Dockerfile` *multi-stage* con usuario sin privilegios (`nonroot`), sin secretos embebidos en capas `ENV`/`ARG` de build.
3. Asegura en rollout: probes `/health/live` y `/health/ready`, migraciones de BD compatibles hacia atrás (*expand-and-contract*) y *Environment protection rules* en GitHub para `production`.

---

## 5. Checklist de Corte de Release
- **Integración continua a `main` (`Staging`):** Cierra el requerimiento sin subir versión del manifiesto cuando aún se acumulan cambios en el hito:
  `backend-spec resolve <REQ-ID>`
- **Promoción a `Producción` (`tag vX.Y.Z`):**
  1. Verifica `backend-spec check` y la suite completa de pruebas en verde.
  2. Cierra el requerimiento final del hito subiendo versión: `backend-spec resolve <REQ-ID> --bump`.
  3. Audita variables/secretos con `gh variable list --env production` y `gh secret list --env production`.
  4. Crea tag anotado sobre `main`: `git tag -a vX.Y.Z -m "Release vX.Y.Z"` y publica con `git push origin main --follow-tags`.
