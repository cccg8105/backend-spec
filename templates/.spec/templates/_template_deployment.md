---
artifact_type: deployment-strategy
rollout_type: rolling
---

# Estrategia de Despliegue, Infraestructura y CI/CD (Blueprint de Referencia)

## 1. Diagrama de Flujo del Pipeline CI/CD (Mermaid)

```mermaid
flowchart LR
    A["Git Push / PR"] --> B["Spec Check & Lint"]
    B --> C["Unit & Integration Tests"]
    C --> D["Security Scan & SAST"]
    D --> E["Build Docker Image Multi-Stage"]
    E --> F{"Evento?"}
    F -->|"PR"| G["Check Only (sin deploy)"]
    F -->|"main"| H["Deploy to Staging (GitHub Env: staging)"]
    H --> I["Smoke Tests E2E"]
    F -->|"tag vX.Y.Z"| J["Deploy Production Rolling / Canary (GitHub Env: production)"]
    J --> K{"Métricas Saludables?"}
    K -- Sí --> L["Promover a 100%"]
    K -- No --> M["Rollback Automático"]
```

> **Convención de Ramas y Excepciones:** Flujo estándar `PR -> CI`, `main -> Staging` (integración continua con `backend-spec resolve <REQ-ID>`) y `tag vX.Y.Z -> Producción` (`backend-spec resolve <REQ-ID> --bump` + tag anotado). En *Brownfield* con GitFlow previo adapta el diagrama al pipeline vigente; en monorepos agrega prefijos de servicio en tags (`api-vX.Y.Z`) y filtros `paths:`.

---

## 2. Contenedorización (Dockerfile Multi-Stage)
- Separación entre etapa de compilación (*builder*) y ejecución (*runtime*), corriendo con usuario sin privilegios (`nonroot`) sobre imagen ligera (`alpine` / `slim` / `distroless`).

---

## 3. Variables de Entorno y Configuración por Ambiente

| Variable | Descripción | Tipo CI/CD | Ambientes | Origen |
| :--- | :--- | :--- | :--- | :--- |
| `APP_ENV` | Entorno de ejecución (`development` / `staging` / `production`) | `var` (`vars.APP_ENV`) | `local`, `staging`, `production` | GitHub Env (`staging` / `production`) |
| `PORT` | Puerto de escucha HTTP (`8080`) | `var` (`vars.PORT`) | `local`, `staging`, `production` | GitHub Env (`staging` / `production`) |
| `DATABASE_URL` | Cadena de conexión a BD (`postgresql://user:pass@host:5432/db`) | `secret` (`secrets.DATABASE_URL`) | `local`, `staging`, `production` | GitHub Env Secret / Vault |

> **Contrato `.env.example` y Pre-vuelo:** Declara toda nueva variable en esta tabla, en `.env.example` (sin secretos reales) y en `.github/workflows/*.yml`. Prohibido subir `.env.staging` o `.env.production` con secretos al repositorio. Verifica variables/secretos remotos antes del release con `gh variable list --env <env>` y `gh secret list --env <env>`.

---

## 4. Health Checks y Estrategia de Rollout
- **Liveness Probe:** `GET /health/live` (`200 OK` si el proceso responde).
- **Readiness Probe:** `GET /health/ready` (`200 OK` solo si dependencias críticas están operativas).
- **Rollout y Aborto:** Rolling Update con rollback automático si HTTP 5xx > 1% o latencia p95 supera el umbral durante los primeros 5 minutos.

---

## 📜 Historial de Revisiones (Últimos Cambios)

| Versión | Fecha | Requerimiento | Resumen del Cambio |
| :--- | :--- | :--- | :--- |
| `v0.1.0` | YYYY-MM-DD | `REQ-CORE-001` | Configuración inicial de CI/CD, contenedorización y probes. |

> *Nota: Esta tabla mantiene una ventana deslizante de los últimos 3 cambios. Para el historial completo, consultar [`docs/backlog/changelog.md`](../backlog/changelog.md).*
