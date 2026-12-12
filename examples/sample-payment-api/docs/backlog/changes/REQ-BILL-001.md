---
id: CHG-REQ-BILL-001
requirement: "REQ-BILL-001"
impact_type: "MINOR"
status: Borrador
date: 2026-10-31
---

# Detalle de Cambio: REQ-BILL-001 - Procesar cobro con idempotencia

> Documento tactico efimero de Capa 3 (Cambio). Describe el delta de arquitectura y el plan paso a paso para implementar el cobro transaccional con idempotencia definido en `UC-BILL-001`.

## 1. Contexto y Objetivo / Diagnostico (/diagnose)

- **Contexto / Problema:** Garantizar que `POST /api/v1/charges` procese cobros de forma atomica y deduplicada mediante cabecera `Idempotency-Key` por 24 horas, evitando dobles debitos ante reintentos de red.
- **Restricciones Clave:** Respetar invariante de suficiencia de fondos (`[BR-01]`), bloqueo pesimista `FOR UPDATE` sobre la cuenta activa y exactitud decimal sin punto flotante.
- **Resultado Esperado:** Respuesta `201 Created` idempotente (o `409 Conflict` si cambia el payload con la misma clave, `422` por fondos insuficientes) con pruebas unitarias *Spec-First* al 100%.

---

## 2. Impacto en Documentos Vivos (Delta)

| Documento Vivo | Tipo (`UC`/`Technical`) | Accion (`Enriquecer`/`Crear`/`Sin impacto`) | Detalle del Delta |
| :--- | :--- | :--- | :--- |
| `docs/functional/use-cases/UC-BILL-001-process-charge.md` | `UC` | `Enriquecer` | Confirmar contratos OCL `[BR-01]` y excepciones `[EX-01]` / `[EX-02]`. |
| `docs/technical/api-contracts.md` | `Technical` | `Enriquecer` | Confirmar contrato `POST /api/v1/charges`, `Idempotency-Key` y evento `billing.charge.completed.v1`. |
| `docs/technical/component-design.md` | `Technical` | `Enriquecer` | Confirmar puerto de repositorio transaccional y caso de uso de cobro. |
| `docs/technical/database-model.md` | `Technical` | `Sin impacto` | Esquema de tablas `accounts`, `charges` e `idempotency_keys` ya modelado. |

---

## 3. Diseno Tactico y Plan Paso a Paso

```mermaid
flowchart TD
    A["1. Definir Puertos AccountRepository e IdempotencyStore"] --> B["2. Escribir Spec-First Tests (BR-01, EX-01, EX-02)"]
    B --> C["3. Implementar ProcessChargeUseCase con bloqueo atomico"]
    C --> D["4. Confirmar Documentos Vivos y ejecutar backend-spec check"]
```

1. **Contratos e Interfaces (Test Seams):** Definir interfaces de repositorio transaccional y almacen de idempotencia desacoplados del ORM.
2. **Implementacion Acotada a Fronteras:** Implementar `src/application/use-cases/procesar-cobro-con-idempotencia.use-case.ts` validando payload, clave de idempotencia, saldo y emision del evento de dominio.
3. **Consolidacion Pre-Resolve:** Confirmar en `UC-BILL-001`, `api-contracts.md` y `component-design.md` la alineacion final de excepciones y puertos antes de `backend-spec resolve REQ-BILL-001`.

---

## 4. Plan de Pruebas y Riesgos

- **Plan de Pruebas:**
  - *Unitarias / Spec-First:* Validar debito exacto (`amount > 0`, `balance >= amount`), reintento con misma `Idempotency-Key` (respuesta cacheada sin doble cargo), conflicto `409` con distinto payload y rechazo `422` por saldo insuficiente.
  - *Integracion / Regresion:* Verificar concurrencia bajo solicitudes simultaneas con misma cuenta.
- **Riesgos y Mitigaciones:**
  - Condicion de carrera en debitos concurrentes -> mitigar mediante transaccion serializable / `SELECT ... FOR UPDATE` y restriccion unica en clave de idempotencia.
