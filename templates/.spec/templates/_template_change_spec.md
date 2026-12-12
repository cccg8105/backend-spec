---
id: CHG-REQ-[DOMINIO]-[NUM]
requirement: "REQ-[DOMINIO]-[NUM]"
impact_type: "[MAJOR | MINOR | PATCH]"
status: Borrador
date: YYYY-MM-DD
---

# Detalle de Cambio: REQ-[DOMINIO]-[NUM] - [Titulo del Requerimiento]

> Documento tactico efimero de Capa 3 (Cambio). Registra el contexto, el delta esperado en Documentos Vivos y el plan paso a paso antes de codificar. Al concluir la implementacion, consolida los cambios permanentes en `docs/functional/` y `docs/technical/`.

## 1. Contexto y Objetivo / Diagnostico (/diagnose)

- **Contexto / Problema:** [Describe la necesidad de negocio o el diagnostico `/diagnose` (reproduccion, causa raiz, aislamiento).]
- **Restricciones Clave:** [Limites de arquitectura, compatibilidad hacia atras, concurrencia o seguridad.]
- **Resultado Esperado:** [Criterio verificable que confirma el cierre del requerimiento.]

---

## 2. Impacto en Documentos Vivos (Delta)

| Documento Vivo | Tipo (`UC`/`Technical`) | Accion (`Enriquecer`/`Crear`/`Sin impacto`) | Detalle del Delta |
| :--- | :--- | :--- | :--- |
| `docs/functional/use-cases/UC-[DOMINIO]-[NUM]-[slug].md` | `UC` | `Enriquecer` / `Crear` / `Sin impacto` | [Reglas `[BR-XX]`, excepciones `[EX-XX]`, entradas/salidas o diagrama.] |
| `docs/technical/api-contracts.md` | `Technical` | `Enriquecer` / `Sin impacto` | [Endpoints, eventos, idempotencia, RBAC o SLA afectados.] |
| `docs/technical/database-model.md` | `Technical` | `Enriquecer` / `Sin impacto` | [Tablas, indices, restricciones o migraciones.] |
| `docs/technical/component-design.md` | `Technical` | `Enriquecer` / `Sin impacto` | [Puertos, servicios de dominio, invariantes o modulos.] |

---

## 3. Diseno Tactico y Plan Paso a Paso

```mermaid
flowchart TD
    A["1. Definir Contratos y Test Seams"] --> B["2. Pruebas Spec-First / Regresion (Red)"]
    B --> C["3. Implementacion dentro de Fronteras"]
    C --> D["4. Consolidar Documentos Vivos y Check"]
```

1. **Contratos e Interfaces (Test Seams):** [Interfaces, DTOs y tipos desacoplados a crear o ajustar.]
2. **Implementacion Acotada a Fronteras:** [Pasos ordenados sobre los artefactos declarados en `docs/backlog/pending.md`.]
3. **Consolidacion Pre-Resolve:** [Actualizar los Documentos Vivos listados en la Seccion 2 manteniendo `Historial de Revisiones` <= 3 filas.]

---

## 4. Plan de Pruebas y Riesgos

- **Plan de Pruebas:**
  - *Unitarias / Spec-First:* [Casos que validan `[BR-XX]`, contratos OCL `@pre`/`@post` y casos borde.]
  - *Integracion / Regresion:* [Escenarios criticos y prueba de regresion automatizada si aplica.]
- **Riesgos y Mitigaciones:**
  - [Riesgo detectado -> estrategia de mitigacion o rollback.]
