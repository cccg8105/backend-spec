# Guía 02: Adopción en Repositorios Existentes (*Brownfield*)

Cuando adoptas `backend-spec` en un servicio backend en desarrollo o producción, el objetivo inicial es levantar una fotografía fiel de **cómo funciona el código real hoy (*As-Is*)** y aislar la deuda técnica antes de diseñar nuevas capacidades (*To-Be*). El flujo combina escaneo determinista del CLI con levantamiento agéntico por bloques sin saturar la ventana de contexto.

---

## Paso 1: Inicialización No Destructiva (`spec init`)

Desde la raíz de tu repositorio existente:

```bash
backend-spec init --dir . --harness all --versioning semver
```

### Qué respeta y preserva `spec init`
- **Autodetección de ecosistema y versión:** Lee `package.json`, `pyproject.toml`, `setup.cfg`, `pom.xml`, `build.gradle`, `build.gradle.kts`, `Cargo.toml`, `go.mod` o `*.csproj` y extrae la versión vigente (en Go utiliza o inicializa `VERSION` sin corromper `go.mod`).
- **Bloques delimitados en reglas compartidas:** En archivos existentes como `CLAUDE.md` o `.windsurfrules`, inserta y actualiza únicamente la sección entre `<!-- BACKEND-SPEC:START -->` y `<!-- BACKEND-SPEC:END -->`, preservando directivas del equipo o reglas de `frontend-spec` en monorepos.
- **Hook `pre-commit` aditivo:** Si `.git/hooks/pre-commit` ya existe (por ejemplo, Husky, pre-commit o linters propios), inyecta el bloque `# BACKEND-SPEC:START`..`# BACKEND-SPEC:END` sin eliminar tus validaciones previas.
- **Protección de `.gitignore`:** Nunca sobrescribe un `.gitignore` existente.

---

## Paso 2: Inventario Automático y Memoria GPS (`spec bootstrap`)

Ejecuta el escáner estático para inventariar controladores/rutas/handlers, modelos ORM/SQL y migraciones, contratos OpenAPI/AsyncAPI/Protobuf, documentación previa con posible desfase (*doc drift*) y línea base de pruebas (`none`, `partial` o `solid`):

```bash
# Modo recomendado para servicios medianos o grandes (expansion Strangler / Just-In-Time)
backend-spec bootstrap --dir . --mode progressive

# Alternativa para microservicios pequenos donde deseas levantar todos los dominios de una vez
backend-spec bootstrap --dir . --mode full
```

Si deseas reiniciar todas las casillas de seguimiento del onboarding desde cero, ejecuta `backend-spec bootstrap --dir . --reset`.

### Qué genera `spec bootstrap` en disco
1. Actualiza la tabla gestionada (`<!-- SYNC:TECH_STACK:START/END -->`) en `docs/technical/tech-stack.md` con el framework HTTP/RPC, ORM/migraciones y librería de testing detectados en el manifiesto.
2. Registra los dominios candidatos en `.spec/config.yaml` y enlaza automáticamente contratos `openapi.*` / `asyncapi.*` / `*.proto` encontrados en `docs/technical/api-contracts.md`.
3. Crea `docs/backlog/audit-proposals.md` como buzón aislado para deuda técnica y código muerto.
4. Genera `.spec/bootstrap-report.md` con una checklist persistente GPS (`- [ ]` / `- [x]`) dividida en 4 fases (preservando el progreso ya marcado en ejecuciones posteriores sin `--reset`). Si existe `graphify-out/graph.json`, adjunta el resumen de nodos centrales (*God Nodes*).
5. Sincroniza `docs/functional/index.md` registrando los dominios aún no documentados en la tabla `Módulos Legados Detectados` (`<!-- SYNC:PENDING_DOMAINS:START/END -->`).

---

## Paso 3: Protocolo Agéntico `/spec-bootstrap` en 4 Fases

Con `.spec/bootstrap-report.md` generado, invoca `/spec-bootstrap` (en **Claude Code**, **Cursor** o **Windsurf**) o la skill `backend-spec-bootstrap` (en **Antigravity**). El agente trabaja por bloques aplicando el principio **el código fuente ejecutable es la verdad**, marcando `[x]` en `.spec/bootstrap-report.md` tras completar cada entrega:

1. **Fase 1 — Línea Base e Infraestructura:** Valida dependencias en `docs/technical/tech-stack.md`, grafo estructural (`graphify-out/` si existe), línea base de pruebas (`test_baseline`) y configuración de despliegue/CI en `docs/technical/deployment-strategy.md`.
2. **Fase 2 — Modelo de Datos y Contratos API (*As-Is*):**
   - Puebla `docs/technical/database-model.md` inspeccionando modelos ORM, SQL y migraciones reales.
   - Puebla `docs/technical/component-design.md` filtrando código muerto y reflejando la arquitectura en capas real.
   - Puebla `docs/technical/api-contracts.md` con rutas, DTOs, autorización RBAC, manejo de idempotencia y concurrencia observados.
3. **Fase 3 — Reglas de Negocio y Casos de Uso (`UC-*`):**
   - En **modo `progressive`**, documenta los 1 o 2 flujos críticos principales con `status: "As-Is (Brownfield)"` y mantiene el resto en `docs/functional/index.md` bajo la directiva *Just-In-Time*.
   - En **modo `full`**, documenta todos los dominios activos.
   - Si el código presenta comportamientos defectuosos pero vigentes, documenta el hecho real etiquetado como `[LEGACY-DEFECT]` en el caso de uso y registra el hallazgo para corrección futura.
4. **Fase 4 — Auditoría y Consolidación:**
   - Registra deuda técnica, código muerto y desfases documentales **exclusivamente** en `docs/backlog/audit-proposals.md` con evidencia `archivo:linea` (sin editar código fuente en `src/` ni ensuciar `docs/backlog/pending.md`).
   - Ejecuta `backend-spec sync` y `backend-spec check` dejando el repositorio en verde.

---

## Paso 4: Expansión *Just-In-Time* y Promoción de Deuda Técnica

Una vez concluido el onboarding inicial, el equipo evita el costo de documentar módulos estáticos de baja rotación:

- **Expansión *Just-In-Time*:** Cuando una solicitud nueva impacta un dominio que figura como `Pendiente de formalización As-Is` en `docs/functional/index.md`, el agente levanta primero su `UC-*.md` *As-Is* y sus pruebas de caracterización antes de diseñar el cambio *To-Be*. Al sincronizar con `backend-spec sync`, ese dominio se gradúa automáticamente al catálogo principal y sale de la tabla de legados pendientes.
- **Promoción desde Auditoría (`--from-audit`):** `docs/backlog/audit-proposals.md` funciona como buzón de solo lectura hasta que el equipo prioriza un hallazgo. Para convertir una propuesta en requerimiento activo:

```bash
backend-spec req:new --from-audit AUDIT-CORE-001 --impact PATCH
```

El CLI lee el dominio, prioridad, impacto y archivo de evidencia de `audit-proposals.md`, genera el `REQ-*` delimitado en `docs/backlog/pending.md`, actualiza el estado de la propuesta a `Promovido a REQ-...` y sincroniza `docs/backlog/index.md`.

---

## Siguiente Paso

- Aprende la operación diaria en [Guía 03: Flujo de Trabajo Diario (Dos Velocidades y Multi-Harness)](03-daily-workflow-two-speeds.md).
- Revisa todas las banderas del CLI y JSON Schemas en [Guía 04: Referencia de CLI, Harnesses, Estructura y Contratos](04-cli-harnesses-and-contracts.md).
- Vuelve al índice en [README.md](../README.md).
