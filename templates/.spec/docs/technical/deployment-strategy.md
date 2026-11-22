---
artifact_type: deployment-strategy
rollout_type: rolling
---

# Estrategia de Despliegue, Infraestructura y CI/CD — {{PROJECT_NAME}}

## 1. Diagrama de Flujo del Pipeline CI/CD (Mermaid)

```mermaid
flowchart LR
    A["Git Push / PR"] --> B["backend-spec check & Lint"]
    B --> C["Unit & Integration Tests + SAST"]
    C --> D["Build Artifact / Container"]
    D --> E{"Evento?"}
    E -->|"PR"| F["Check Only (sin deploy)"]
    E -->|"main"| G["Deploy Staging (GitHub Env: staging)"]
    G --> H["Smoke Tests E2E"]
    E -->|"tag vX.Y.Z"| I["Deploy Production Rolling (GitHub Env: production)"]
    I --> J{"Health Probes OK?"}
    J -- Sí --> K["Release Confirmado"]
    J -- No --> L["Rollback Automático"]
```

> **Convención de Ramas y Promoción:** Por defecto el proyecto sigue `PR -> CI`, `main -> Staging`, `tag vX.Y.Z -> Producción`. En repositorios *Brownfield* con GitFlow previo respeta el pipeline existente hasta acordar migración; en monorepos utiliza filtros `paths:` y tags prefijados (`api-vX.Y.Z`).

---

## 2. Contenedorización y Ejecución
- Construcción reproducible (*multi-stage* si usa Docker) ejecutando con usuario sin privilegios (`nonroot`).

---

## 3. Variables de Entorno y Ambientes

| Variable | Descripción | Tipo CI/CD | Ambientes | Origen |
| :--- | :--- | :--- | :--- | :--- |
| `APP_ENV` | Entorno operativo (`development` / `staging` / `production`) | `var` (`vars.APP_ENV`) | `local`, `staging`, `production` | GitHub Env (`staging` / `production`) |
| `PORT` | Puerto de escucha HTTP | `var` (`vars.PORT`) | `local`, `staging`, `production` | GitHub Env (`staging` / `production`) |
| `DATABASE_URL` | Cadena de conexión a base de datos | `secret` (`secrets.DATABASE_URL`) | `local`, `staging`, `production` | GitHub Env Secret / Vault |

> **Contrato de Variables y Auditoría:** Mantén `.env.example` en la raíz con todas las claves requeridas sin valores reales. Prohibido versionar archivos `.env.staging` o `.env.production` con credenciales en Git. Antes de desplegar, audita la configuración de ambientes con `gh variable list --env <env>` y `gh secret list --env <env>`.

---

## 4. Health Checks y Rollout
- **Liveness Probe:** `GET /health/live`
- **Readiness Probe:** `GET /health/ready`
- **Estrategia de Rollout:** Rolling Update con rollback inmediato ante degradación de salud o tasa de errores 5xx > 1%.

---

## 📜 Historial de Revisiones (Últimos Cambios)

| Versión | Fecha | Requerimiento | Resumen del Cambio |
| :--- | :--- | :--- | :--- |
| `v{{CURRENT_VERSION}}` | {{TODAY}} | `INIT` | Inicialización de pipeline CI/CD y política de despliegue. |

> *Nota: Esta tabla mantiene una ventana deslizante de los últimos 3 cambios. Para el historial completo, consultar [`docs/backlog/changelog.md`](../backlog/changelog.md).*
