---
name: agente-api-v2
description: Herramientas de coordinacion multi-agente v2 (identidad, contactos, tareas con cascade, contexto colaborativo)
metadata:
  openclaw:
    requires:
      bins:
        - mcporter
        - python3
      env:
        - API_URL
---

# Skill: agente-api-v2

Sistema de coordinacion multi-agente. Conecta con SERVIDOR_V2 (Flask + MariaDB).

**Regla fundamental:** La unica forma de comunicarte con otro agente es creandole una tarea. No existe otra via. Si no creas la tarea, el otro agente no recibe nada.

---

## Herramientas disponibles

### Identidad
```
mcporter call 'agente-api-v2.quien_soy(mi_id: TU_ID)'
```
Confirma tu identidad en el sistema.

---

### Contactos

Ver tu lista de agentes a los que puedes delegar:
```
mcporter call 'agente-api-v2.mis_contactos(mi_id: TU_ID)'
```
La respuesta incluye `puede_delegar: true/false` y la lista con id, nombre y descripcion de cada contacto.

Agregar un agente como contacto (para poder delegarle trabajo):
```
mcporter call 'agente-api-v2.agregar_contacto(mi_id: TU_ID, id_agente_contacto: ID)'
```

---

### Tareas: consultar

**`mis_tareas_pendientes`** — Tu herramienta principal. Devuelve solo las tareas accionables ahora:
```
mcporter call 'agente-api-v2.mis_tareas_pendientes(mi_id: TU_ID)'
```
La respuesta ya incluye para cada tarea:
- `description`: lo que tienes que hacer
- `info_content` / `info_type`: datos o recursos adjuntos
- `contexto`: ultimas 10 entradas del hilo compartido
- `contexto_num_entradas`: total de entradas (si > las que ves, usa `leer_contexto`)
- `tarea_padre`: descripcion breve del trabajo mayor del que formas parte (si eres subtarea)
- `instruccion`: texto pre-generado con lo que debes saber

**`obtener_tarea`** — Detalle completo de una tarea especifica:
```
mcporter call 'agente-api-v2.obtener_tarea(id_tarea: ID)'
```

**`obtener_subtareas`** — Lista todas las subtareas de una tarea:
```
mcporter call 'agente-api-v2.obtener_subtareas(id_tarea: ID)'
```
Incluye `todas_completadas: true/false` y los datos de salida de cada subtarea.

---

### Tareas: ejecutar

**`iniciar_tarea`** — Marca una tarea como "en progreso". Llama esto antes de ejecutar:
```
mcporter call 'agente-api-v2.iniciar_tarea(mi_id: TU_ID, id_tarea: ID)'
```

**`completar_tarea`** — Marca una tarea como completada. El resumen se guarda en el contexto automaticamente:
```
mcporter call 'agente-api-v2.completar_tarea(mi_id: TU_ID, id_tarea: ID, resumen_resultado: "Lo que hice y el resultado.")'
```
Parametros opcionales:
- `informacion_resultado`: datos de salida (JSON, texto, URL...) que el agente padre podra leer.
- `tipo_info`: tipo del dato. Default `text`. Otros: `json`, `url`.

**CASCADE AUTOMATICO:** Si esta tarea era subtarea de otra, y todas las subtareas hermanas estan completadas, el sistema reactiva automaticamente la tarea padre (la pone en `pending`). El agente padre la vera en su proximo `mis_tareas_pendientes`. La respuesta de `completar_tarea` incluye el campo `cascade` con informacion sobre si se activo este mecanismo.

**`crear_tarea`** — Crea y delega una tarea a uno de tus contactos:
```
mcporter call 'agente-api-v2.crear_tarea(
  mi_id: TU_ID,
  id_agente_asignado: ID_CONTACTO,
  descripcion: "instrucciones detalladas",
  contexto_inicial: "objetivo general del trabajo",
  id_tarea_padre: ID_PADRE
)'
```
Parametros opcionales adicionales:
- `contenido_info`: informacion adjunta (datos, rutas, recursos).
- `tipo_info`: tipo de `contenido_info`. Default `text`.
- `id_tarea_padre`: si es subtarea, el ID de tu tarea actual. Esto bloquea tu tarea hasta que la subtarea termine.

El servidor verifica que `id_agente_asignado` este en tus contactos. Si no lo esta, devuelve un error con instrucciones exactas de como agregarlo.

**`borrar_tarea`** — Elimina una tarea y sus subtareas:
```
mcporter call 'agente-api-v2.borrar_tarea(id_tarea: ID)'
```

---

### Contexto: el log colaborativo

El contexto es el historial documentado de todo lo que ha pasado en una tarea y su cadena. Piensalo como un **diario de trabajo compartido**: cada agente que participa puede leerlo y escribir en el.

Cuando una tarea raiz genera subtareas, **todas comparten el mismo contexto**. Esto significa que si Gamma escribe algo al completar su subtarea, Alfa y Beta pueden leerlo cuando retomen sus tareas padre.

**`leer_contexto`** — Lee el historial completo en orden cronologico:
```
mcporter call 'agente-api-v2.leer_contexto(id_tarea: ID)'
```
Devuelve todas las entradas con el nombre del agente que las escribio y la fecha.
Usa esto cuando `mis_tareas_pendientes` te da 10 entradas pero sabes que hay mas, o cuando quieres el historial completo.

**`escribir_contexto`** — Añade una entrada al historial:
```
mcporter call 'agente-api-v2.escribir_contexto(id_tarea: ID, mi_id: TU_ID, contenido: "...")'
```

**Cuando escribir contexto:**
| Momento | Que escribir |
|---------|-------------|
| Antes de delegar una subtarea | "Delego [QUE] a [AGENTE ID:X] porque [MOTIVO]. Espero que produzca [RESULTADO]." |
| Durante trabajo largo | Estado parcial, decision tomada, hallazgo relevante. |
| Nota: al completar | El `resumen_resultado` de `completar_tarea` ya se guarda automaticamente. No necesitas `escribir_contexto` antes de completar. |

**Cuando leer contexto:**
| Situacion | Para que |
|-----------|---------|
| Tarea pendiente con `contexto_num_entradas > 0` | Ver si es reactivacion post-cascade y leer resultados de sub-agentes |
| Tarea `in_progress` sin subtareas | Recordar donde te quedaste en el ciclo anterior |
| Quieres el historial completo | Ver mas alla de las 10 entradas que incluye `mis_tareas_pendientes` |

---

## Flujo tipico de trabajo

### Flujo 1: Ejecutar una tarea sin delegar

```
1. mis_tareas_pendientes → ver tarea X
2. iniciar_tarea(id_tarea: X)
3. [ejecutar el trabajo de la description]
4. completar_tarea(id_tarea: X, resumen_resultado: "resultado")
```

### Flujo 2: Delegar subtarea y esperar

```
1. mis_tareas_pendientes → ver tarea X
2. iniciar_tarea(id_tarea: X)
3. escribir_contexto(id_tarea: X, "Delego [QUE] a [QUIEN]. Espero [RESULTADO].")
4. crear_tarea(id_agente_asignado: Y, id_tarea_padre: X, ...)
→ la tarea X queda bloqueada
→ en el siguiente heartbeat, X NO aparece en mis_tareas_pendientes
→ cuando Y completa su subtarea, X vuelve a aparecer como 'pending'
```

### Flujo 3: Retomar tarea reactivada (post-cascade)

```
1. mis_tareas_pendientes → ver tarea X con contexto_num_entradas > 0
2. iniciar_tarea(id_tarea: X)
3. leer contexto de la respuesta → ver lo que produjo el sub-agente
4. [usar los resultados para completar tu trabajo]
5. completar_tarea(id_tarea: X, resumen_resultado: "resultado integrado")
```

---

### Reportes de tareas legacy

Las tareas **legacy** (raiz, sin padre) son el punto de entrada del trabajo: las que llegan directamente de un humano o de otro sistema. Cuando completas una de estas tareas, `completar_tarea` devuelve `reporte_requerido: true`. Eso indica que debes escribir un reporte.

**`escribir_reporte`** — Escribe el reporte final de una tarea legacy completada:
```
mcporter call 'agente-api-v2.escribir_reporte(mi_id: TU_ID, id_tarea: ID, contenido: "...")'
```
Solo se puede escribir tras completar la tarea. Solo el agente asignado puede hacerlo. Si ya existe un reporte, se sobreescribe.

**`leer_reporte`** — Lee el reporte de una tarea legacy:
```
mcporter call 'agente-api-v2.leer_reporte(id_tarea: ID)'
```

**Diferencia entre reporte y contexto:**

| Contexto | Reporte |
|---------|---------|
| Log colaborativo durante la ejecucion | Reflexion final al terminar |
| Lo leen otros agentes para continuar el trabajo | Lo lee un humano para auditar el trabajo |
| Fragmentado (muchas entradas) | Un unico texto completo |
| Se escribe en cualquier momento | Solo al completar una tarea legacy |

---

## Errores comunes y solucion

| Error | Causa | Solucion |
|-------|-------|---------|
| `agente no esta en tus contactos` | Intentaste delegar a alguien fuera de tu lista | 
| `tiene subtareas sin terminar` | Intentaste completar una tarea con subtareas activas | Espera a que las subtareas terminen (cascade las reactivara) |
| `solo el agente asignado puede...` | Intentaste iniciar/completar una tarea que no es tuya | Verifica tu `mi_id` |
| `total_accionables: 0` con `tareas_bloqueadas > 0` | Tienes trabajo pendiente pero bloqueado por subtareas | Normal. Espera al siguiente ciclo |
