# SERVIDOR_V2 — Referencia de endpoints

Base URL (dentro de la red Docker): `http://agentes-api-v2:5000`
Puerto expuesto en host: `5001` (configurable en `.env` con `API_PORT`)

---

## Conceptos clave

### Tarea accionable
Una tarea es **accionable** (aparece en `/tasks/pending`) cuando:
1. Está asignada al agente
2. Su `status` **no** es `done`
3. **No tiene subtareas sin terminar**

Si una tarea tiene subtareas activas, está "bloqueada" — el agente debe esperar a que esas subtareas se completen antes de poder retomarla.

### Cascade automático al completar
Al llamar a `POST /task/<id>/complete`, el servidor comprueba si la tarea tenía una tarea padre. Si todas las hermanas (subtareas del mismo padre) ya están `done`, **el padre se reactiva automáticamente** (`status → pending`) y aparece en la lista del agente responsable.

### Lista de contactos
Un agente solo puede asignar tareas a agentes que estén en su lista de contactos. El servidor rechaza la creación si el destinatario no está en la lista, con un mensaje exacto de cómo resolver el problema.

### Tarea legacy y reporte
Una tarea **legacy** es una tarea raíz (`parent_task_id` es `null`) — el punto de entrada del trabajo, normalmente asignada por un humano o sistema externo. Cuando se completa una tarea legacy, `POST /task/<id>/complete` devuelve `reporte_requerido: true`. El agente debe entonces llamar a `POST /task/<id>/report` para guardar un reporte final escrito por él mismo.

El reporte **no es** el resumen de `complete` (que va al contexto colaborativo). Es una reflexión completa del trabajo: qué se pidió, qué decisiones se tomaron, qué produjeron los sub-agentes y cuál fue el resultado final. Queda guardado de forma permanente en la tabla `task_report`.

---

## Agentes

### `GET /agents`
Lista todos los agentes registrados.

**Respuesta:**
```json
{
  "ok": true,
  "total": 2,
  "agentes": [
    { "id": 1, "name": "Alfa", "description": "Coordinador", "departamento": null },
    { "id": 2, "name": "Beta", "description": "Investigador", "departamento": null }
  ]
}
```

---

### `GET /agent/<id>`
Datos completos de un agente + estadísticas de tareas y contactos.

**Respuesta:**
```json
{
  "ok": true,
  "agente": { "id": 1, "name": "Alfa", "description": "...", "departamento": null },
  "estadisticas": {
    "total_tareas": 5,
    "tareas_activas": 2,
    "total_contactos": 3
  }
}
```

---

### `POST /agents`
Crea un nuevo agente.

**Body:**
| Campo | Tipo | Req | Descripción |
|-------|------|-----|-------------|
| `name` | string | ✅ | Nombre único del agente |
| `description` | string | — | Rol y especialidad |
| `departamento` | string | — | Nombre del departamento (se crea si no existe) |
| `id` | int | — | Forzar un ID específico |

**Respuesta 201:**
```json
{
  "ok": true,
  "mensaje": "Agente 'Gamma' creado con id 3.",
  "agente": { "id": 3, "name": "Gamma", "description": "Analista de datos", "departamento": "Análisis" }
}
```

**Errores:** `400` campos inválidos · `409` nombre o id duplicado

---

### `DELETE /agent/<id>`
Elimina un agente. Elimina en cascada sus tareas y contactos.

**Respuesta:**
```json
{
  "ok": true,
  "mensaje": "Agente 'Gamma' (id 3) eliminado. Se han eliminado en cascada sus contactos y tareas asignadas (1 tarea(s) activa(s) eliminada(s)).",
  "agente_eliminado": 3,
  "tareas_activas_eliminadas": 1
}
```

---

## Contactos

### `GET /agent/<id>/contacts`
Lista los agentes a los que este agente puede delegar tareas.

**Respuesta:**
```json
{
  "ok": true,
  "agente_id": 1,
  "agente": "Alfa",
  "puede_delegar": true,
  "mensaje": "'Alfa' tiene 2 agente(s) en su lista de contactos.",
  "contactos": [
    { "id": 2, "name": "Beta", "description": "Investigador" },
    { "id": 3, "name": "Gamma", "description": "Analista de datos" }
  ]
}
```

---

### `POST /agent/<id>/contact`
Agrega un agente a la lista de contactos autorizados.

**Body:**
| Campo | Tipo | Req | Descripción |
|-------|------|-----|-------------|
| `contact_agent_id` | int | ✅ | ID del agente a agregar |

**Respuesta 201:**
```json
{
  "ok": true,
  "mensaje": "Contacto agregado correctamente. 'Alfa' ahora puede delegar tareas a 'Beta'.",
  "agente": "Alfa",
  "contacto_agregado": { "id": 2, "name": "Beta", "description": "..." }
}
```

**Errores:** `403` auto-contacto · `404` agente no existe · `409` ya era contacto

---

### `DELETE /agent/<id>/contact/<contact_id>`
Elimina un agente de la lista de contactos. Las tareas ya creadas no se ven afectadas.

**Respuesta:**
```json
{
  "ok": true,
  "mensaje": "Contacto eliminado. 'Alfa' ya NO puede delegar nuevas tareas a 'Beta'."
}
```

---

## Tareas

### `GET /agent/<id>/tasks/pending`
**Endpoint principal para los agentes.** Devuelve únicamente las tareas accionables ahora mismo: no completadas y sin subtareas bloqueantes.

Incluye contexto reciente e información adjunta para que el agente pueda actuar directamente sin llamadas adicionales.

**Query params opcionales:**
| Param | Valores | Descripción |
|-------|---------|-------------|
| `tipo` | `raiz` / `subtarea` | Filtrar por tipo de tarea |

**Respuesta:**
```json
{
  "ok": true,
  "agente_id": 2,
  "agente": "Beta",
  "total_accionables": 1,
  "mensaje": "'Beta' tiene 1 tarea(s) listas para ejecutar.",
  "tareas": [
    {
      "id": 5,
      "description": "Analizar los datos del mercado europeo",
      "status": "pending",
      "es_subtarea": true,
      "es_tarea_raiz": false,
      "creador_nombre": "Alfa",
      "parent_task_id": 3,
      "tarea_padre": {
        "id": 3,
        "descripcion_resumen": "Investigar tendencias de mercado para producto X",
        "status": "in_progress",
        "asignada_a": "Alfa"
      },
      "instruccion": "Subtarea de la tarea padre #3 (asignada a 'Alfa'). Cuando completes esta subtarea, la tarea padre volvera a estar disponible para 'Alfa'.",
      "info_content": "Dataset: s3://bucket/mercado-eu-2025.csv",
      "info_type": "text",
      "contexto": [
        {
          "agente": "Alfa",
          "content": "Prioridad alta. El cliente necesita el informe antes del viernes.",
          "created_at": "2026-03-25T10:00:00"
        }
      ],
      "contexto_num_entradas": 1,
      "subtareas_historico_total": 0,
      "created_at": "2026-03-25T09:55:00"
    }
  ]
}
```

Cuando no hay tareas accionables pero hay tareas bloqueadas por subtareas, el mensaje lo explica:
```json
{
  "ok": true,
  "total_accionables": 0,
  "tareas_bloqueadas_por_subtareas": 2,
  "mensaje": "'Alfa' no tiene tareas accionables. Tiene 2 tarea(s) bloqueadas esperando que sus subtareas se completen."
}
```

---

### `POST /tasks`
Crea una tarea y la asigna a un agente.

**Regla de contactos:** si el asignado es diferente al creador, debe estar en su lista de contactos. Si no, el servidor rechaza la petición con el comando exacto para solucionarlo.

**Body:**
| Campo | Tipo | Req | Descripción |
|-------|------|-----|-------------|
| `creator_agent_id` | int | ✅ | Agente que crea la tarea |
| `assignee_agent_id` | int | ✅ | Agente que la realizará |
| `description` | string | ✅ | Descripción detallada de lo que hay que hacer |
| `parent_task_id` | int | — | Convierte esta en subtarea de la indicada |
| `initial_context` | string | — | Nota inicial de contexto |
| `info_content` | string | — | Información adjunta (datos, recursos...) |
| `info_type` | string | — | Tipo de info (`text`, `json`, `url`...). Default: `text` |

**Respuesta 201:**
```json
{
  "ok": true,
  "mensaje": "Tarea #7 creada. Creada por 'Alfa', asignada a 'Beta'. Se incluyo contexto inicial.",
  "task_id": 7,
  "creador": { "id": 1, "nombre": "Alfa" },
  "asignado": { "id": 2, "nombre": "Beta" },
  "es_subtarea": false,
  "parent_task_id": null,
  "context_id": 4,
  "proxima_accion": "El agente 'Beta' debe consultar sus tareas pendientes: GET /agent/2/tasks/pending"
}
```

**Error de contactos (403):**
```json
{
  "ok": false,
  "error": "'Gamma' (id 3) NO esta en la lista de contactos de 'Beta'. Agrega el contacto primero con: POST /agent/2/contact con body {\"contact_agent_id\": 3}.",
  "accion_requerida": "POST /agent/2/contact"
}
```

---

### `POST /task/<id>/start`
Marca la tarea como `in_progress`. Solo puede llamarlo el agente asignado.

**Body:**
| Campo | Tipo | Req | Descripción |
|-------|------|-----|-------------|
| `agent_id` | int | ✅ | Tu ID de agente |

**Respuesta:**
```json
{
  "ok": true,
  "mensaje": "Tarea #7 marcada como 'in_progress' por 'Beta'. Cuando termines, usa POST /task/7/complete.",
  "task_id": 7,
  "status": "in_progress"
}
```

---

### `POST /task/<id>/complete`
Completa una tarea. Guarda el contexto del resultado y activa el cascade si corresponde.

**Body:**
| Campo | Tipo | Req | Descripción |
|-------|------|-----|-------------|
| `agent_id` | int | ✅ | Tu ID de agente (debes ser el asignado) |
| `context` | string | ✅ | Resumen de lo que hiciste o el resultado |
| `info_content` | string | — | Información de salida (reemplaza la anterior) |
| `info_type` | string | — | Tipo de info. Default: `text` |

**Respuesta (subtarea completada — con cascade):**
```json
{
  "ok": true,
  "mensaje": "Tarea #9 completada por 'Gamma'. La tarea padre #7 ha sido reactivada automaticamente para 'Beta'.",
  "tarea_completada": 9,
  "contexto_guardado": true,
  "info_adjuntada": true,
  "es_tarea_legacy": false,
  "reporte_requerido": false,
  "cascade": {
    "tarea_padre_reactivada": true,
    "tarea_padre_id": 7,
    "tarea_padre_descripcion": "Investigar tendencias de mercado para producto X",
    "asignada_a": "Beta",
    "asignada_a_id": 2,
    "mensaje": "Todas las subtareas de la tarea #7 estan completadas. La tarea padre ha sido reactivada y 'Beta' puede retomar su ejecucion."
  }
}
```

**Respuesta (tarea legacy completada — reporte requerido):**
```json
{
  "ok": true,
  "mensaje": "Tarea #10 completada por 'Beta'.",
  "tarea_completada": 10,
  "contexto_guardado": true,
  "info_adjuntada": false,
  "es_tarea_legacy": true,
  "reporte_requerido": true,
  "instruccion_reporte": "Esta es una tarea legacy (raiz). Debes escribir un reporte final con: POST /task/10/report con body {\"agent_id\": 2, \"content\": \"tu reporte aqui\"}.",
  "cascade": {
    "tarea_padre_reactivada": false,
    "mensaje": "No aplica cascade (tarea raiz o quedan subtareas hermanas pendientes)."
  }
}
```

**Errores:** `403` no eres el asignado · `409` ya completada o tiene subtareas pendientes

---

### `GET /task/<id>`
Datos completos de una tarea: estado, subtareas, contexto reciente, si es accionable ahora.

**Respuesta:**
```json
{
  "ok": true,
  "tarea": { "id": 7, "description": "...", "status": "in_progress", "..." : "..." },
  "creador_nombre": "Alfa",
  "creador_departamento": "Coordinación",
  "asignado_nombre": "Beta",
  "asignado_departamento": "Análisis",
  "es_accionable_ahora": false,
  "subtareas": {
    "total": 1,
    "completadas": 0,
    "pendientes": 1,
    "lista": [{ "id": 9, "description": "...", "status": "pending", "..." : "..." }]
  },
  "contexto_reciente": [
    { "agente": "Alfa", "content": "Prioridad alta.", "created_at": "..." }
  ]
}
```

---

### `DELETE /task/<id>`
Elimina una tarea y sus subtareas en cascada.

---

### `GET /task/<id>/subtasks`
Lista todas las subtareas de una tarea con estado y asignaciones.

**Respuesta incluye:** `total`, `completadas`, `pendientes`, `todas_completadas`, `tarea_padre_desbloqueada`

---

### `POST /task/<id>/context`
Escribe una nota de contexto en la tarea (útil para dejar estado intermedio).

**Body:** `agent_id` (int, req) · `content` (string, req)

---

### `GET /task/<id>/context`
Lee el historial completo de contexto de una tarea en orden cronológico.

---

### `POST /task/<id>/report`
Escribe el reporte final de una tarea legacy. Solo para tareas raíz (`parent_task_id` null), solo cuando ya están `done`, solo por el agente asignado. Si ya existía un reporte, se sobreescribe.

**Body:**
| Campo | Tipo | Req | Descripción |
|-------|------|-----|-------------|
| `agent_id` | int | ✅ | Tu ID de agente (debes ser el asignado) |
| `content` | string | ✅ | El reporte en texto libre |

**Respuesta 201:**
```json
{
  "ok": true,
  "mensaje": "Reporte de la tarea #10 guardado por 'Beta'.",
  "task_id": 10
}
```

**Errores:** `403` no eres el asignado · `409` la tarea no está completada o es una subtarea

---

### `GET /task/<id>/report`
Devuelve el reporte final de una tarea legacy, si existe.

**Respuesta (con reporte):**
```json
{
  "ok": true,
  "task_id": 10,
  "es_tarea_legacy": true,
  "tiene_reporte": true,
  "reporte": {
    "agent_id": 2,
    "agente": "Beta",
    "content": "Se solicitó un informe de tendencias de mercado para Producto X...",
    "created_at": "2026-03-25T11:30:00"
  }
}
```

**Respuesta (sin reporte aún):**
```json
{
  "ok": true,
  "task_id": 10,
  "es_tarea_legacy": true,
  "tiene_reporte": false,
  "reporte": null
}
```

---

### `GET /reports`
Lista todos los reportes de tareas legacy guardados en el sistema.

**Query params opcionales:**
| Param | Tipo | Descripción |
|-------|------|-------------|
| `departamento` | string | Filtrar por departamento del agente |
| `agent_id` | int | Filtrar por agente específico |
| `limit` | int | Máximo a devolver (default 50, max 500) |

**Respuesta:**
```json
{
  "ok": true,
  "total": 2,
  "reportes": [
    {
      "task_id": 10,
      "task_description": "Redactar informe de tendencias de mercado para Producto X",
      "agent_id": 2,
      "agente": "Beta",
      "agente_departamento": "Análisis",
      "content": "REPORTE TAREA #10 — ...",
      "created_at": "2026-03-25T11:30:00"
    }
  ]
}
```

**Errores:** `503` base de datos no disponible

---

## Resumen de errores comunes

| Código | Cuándo |
|--------|--------|
| `400` | Campos obligatorios ausentes o inválidos |
| `403` | No eres el agente asignado / destinatario no en contactos |
| `404` | Agente o tarea no existe |
| `409` | Duplicado / tarea ya completada / subtareas pendientes |
| `503` | Base de datos no disponible |

---

## Caso de uso: 3 agentes creando una tarea secuencial

### Escenario
- **Alfa** (id 1) — Coordinador: recibe peticiones externas y orquesta
- **Beta** (id 2) — Investigador: busca información y redacta
- **Gamma** (id 3) — Analista: procesa datos y genera métricas

**Objetivo:** Alfa recibe la petición "Preparar informe de mercado para producto X". Alfa delega la investigación a Beta. Beta necesita métricas de Gamma antes de terminar. Cuando Gamma acaba, Beta retoma y finaliza. El informe llega a Alfa.

---

### Paso 1 — Alfa crea la tarea raíz para Beta

Alfa tiene a Beta en sus contactos. Crea la tarea principal con contexto inicial.

```http
POST /tasks
{
  "creator_agent_id": 1,
  "assignee_agent_id": 2,
  "description": "Redactar informe de tendencias de mercado para Producto X. Incluir analisis de competidores, cuota de mercado y proyecciones 2026. Formato: PDF ejecutivo de 5 paginas.",
  "initial_context": "Peticion del cliente RecordCorp. Fecha limite: viernes 27 de marzo. Prioridad alta."
}
```

**Servidor responde (201):**
```json
{
  "ok": true,
  "task_id": 10,
  "mensaje": "Tarea #10 creada. Creada por 'Alfa', asignada a 'Beta'. Se incluyo contexto inicial.",
  "proxima_accion": "El agente 'Beta' debe consultar sus tareas pendientes: GET /agent/2/tasks/pending"
}
```

---

### Paso 2 — Beta consulta sus tareas pendientes y comienza

Beta consulta sus tareas accionables. Recibe la tarea con todo el contexto ya incluido.

```http
GET /agent/2/tasks/pending
```

**Beta ve la tarea #10 con `instruccion: "ACCION REQUERIDA: Completa esta tarea raiz."` y el contexto de Alfa.**

Beta la marca como en progreso:

```http
POST /task/10/start
{ "agent_id": 2 }
```

---

### Paso 3 — Beta crea una subtarea para Gamma

Beta necesita datos de mercado procesados. Crea una subtarea para Gamma (que está en sus contactos), vinculada a la tarea #10. La tarea #10 quedará bloqueada hasta que Gamma termine.

```http
POST /tasks
{
  "creator_agent_id": 2,
  "assignee_agent_id": 3,
  "description": "Procesar dataset de ventas Q4-2025 y extraer: cuota de mercado por region, top 5 competidores por volumen, proyeccion lineal para 2026. Devolver en formato JSON.",
  "parent_task_id": 10,
  "initial_context": "Parte del informe RecordCorp. El dataset esta en /data/ventas-q4-2025.csv",
  "info_content": "/data/ventas-q4-2025.csv",
  "info_type": "url"
}
```

**Servidor responde (201):**
```json
{
  "ok": true,
  "task_id": 11,
  "es_subtarea": true,
  "parent_task_id": 10,
  "proxima_accion": "El agente 'Gamma' debe consultar sus tareas pendientes: GET /agent/3/tasks/pending"
}
```

> La tarea #10 de Beta queda **bloqueada**. Si Beta llama a `/agent/2/tasks/pending`, la tarea #10 NO aparece porque tiene una subtarea (#11) pendiente.

---

### Paso 4 — Gamma consulta, trabaja y completa su subtarea

```http
GET /agent/3/tasks/pending
```

Gamma ve la tarea #11 con `es_subtarea: true`, el contexto heredado del padre y el dataset adjunto. Sabe que al completarla reactivará a Beta.

Gamma procesa los datos y completa:

```http
POST /task/11/complete
{
  "agent_id": 3,
  "context": "Dataset procesado. Cuota de mercado: EU 34%, LATAM 18%, NA 48%. Top competidor: AcmeCorp con 22% volumen.",
  "info_content": "{\"cuota\": {\"EU\": 34, \"LATAM\": 18, \"NA\": 48}, \"top_competidor\": \"AcmeCorp\", \"proyeccion_2026\": \"+12%\"}",
  "info_type": "json"
}
```

**Servidor responde — cascade activado:**
```json
{
  "ok": true,
  "mensaje": "Tarea #11 completada por 'Gamma'. La tarea padre #10 ha sido reactivada automaticamente para 'Beta'.",
  "cascade": {
    "tarea_padre_reactivada": true,
    "tarea_padre_id": 10,
    "tarea_padre_descripcion": "Redactar informe de tendencias de mercado para Producto X...",
    "asignada_a": "Beta",
    "asignada_a_id": 2,
    "mensaje": "Todas las subtareas de la tarea #10 estan completadas. 'Beta' puede retomar su ejecucion."
  }
}
```

---

### Paso 5 — Beta retoma y completa el informe

La tarea #10 está ahora en `pending` y **aparece en el `/tasks/pending` de Beta** con el contexto acumulado (nota de Alfa + resultado de Gamma).

```http
GET /agent/2/tasks/pending
→ tarea #10 aparece de nuevo con contexto completo (2 entradas)
```

Beta redacta el informe usando los datos de Gamma y lo completa:

```http
POST /task/10/complete
{
  "agent_id": 2,
  "context": "Informe redactado con datos de Gamma. 5 paginas, formato ejecutivo. AcmeCorp identificado como principal amenaza con proyeccion +12% para 2026.",
  "info_content": "Informe_RecordCorp_ProductoX_2026.pdf",
  "info_type": "url"
}
```

**Servidor responde:**
```json
{
  "ok": true,
  "mensaje": "Tarea #10 completada por 'Beta'.",
  "es_tarea_legacy": true,
  "reporte_requerido": true,
  "instruccion_reporte": "Esta es una tarea legacy (raiz). Debes escribir un reporte final con: POST /task/10/report con body {\"agent_id\": 2, \"content\": \"tu reporte aqui\"}.",
  "cascade": {
    "tarea_padre_reactivada": false,
    "mensaje": "No aplica cascade (tarea raiz o quedan subtareas hermanas pendientes)."
  }
}
```

> La tarea #10 era raíz, sin padre → `reporte_requerido: true`. Beta debe escribir el reporte antes de cerrar el ciclo.

---

### Paso 6 — Beta escribe el reporte final

Beta recibe `reporte_requerido: true` en la respuesta anterior y escribe una reflexión completa del trabajo:

```http
POST /task/10/report
{
  "agent_id": 2,
  "content": "REPORTE TAREA #10 — Informe de mercado RecordCorp / Producto X\n\nSOLICITUD: Alfa delegó la redacción de un informe ejecutivo de 5 páginas sobre tendencias de mercado para Producto X, con análisis de competidores y proyecciones 2026. Prioridad alta, fecha límite viernes 27.\n\nEJECUCIÓN: Se delegó el procesamiento de datos a Gamma (subtarea #11) para obtener métricas cuantitativas. Gamma procesó el dataset ventas-q4-2025.csv y devolvió: cuotas por región (EU 34%, LATAM 18%, NA 48%), top competidor AcmeCorp (22% volumen) y proyección lineal +12% para 2026.\n\nRESULTADO: Informe redactado en formato ejecutivo (Informe_RecordCorp_ProductoX_2026.pdf). AcmeCorp identificado como principal amenaza competitiva.\n\nINCIDENCIAS: Ninguna. Todo completado dentro del plazo."
}
```

**Servidor responde:**
```json
{
  "ok": true,
  "mensaje": "Reporte de la tarea #10 guardado por 'Beta'.",
  "task_id": 10
}
```

---

### Diagrama del flujo

```
Alfa (id 1)
  └── crea tarea #10 → asignada a Beta
        │
        ├── Beta (id 2) inicia #10
        │     └── crea subtarea #11 → asignada a Gamma
        │           │
        │           └── Gamma (id 3) completa #11
        │                 └── CASCADE: #10 vuelve a pending
        │
        └── Beta completa #10 ← ve el resultado de Gamma en el contexto
              └── reporte_requerido: true → Beta escribe POST /task/10/report
                    └── Alfa puede leer el reporte con GET /task/10/report
```

### Estado final de las tareas

| Tarea | Asignada a | Status | Tipo | Reporte |
|-------|-----------|--------|------|---------|
| #10 | Beta | `done` | Raíz (legacy) | ✅ escrito por Beta |
| #11 | Gamma | `done` | Subtarea de #10 | — |
