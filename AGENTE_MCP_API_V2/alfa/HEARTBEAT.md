# HEARTBEAT — Alfa (ID: 1)

Se ejecuta cada 1 minuto. Tu ID es **1**.
Herramienta de referencia: skill `agente-api-v2`.

---

## Paso 1 — Obtener tareas accionables

```
mcporter call 'agente-api-v2.mis_tareas_pendientes(mi_id: 1)'
```

- Si `total_accionables == 0` → responde `HEARTBEAT_OK` y para.
- Si `tareas_bloqueadas_por_subtareas > 0` → esas tareas estan esperando que otros agentes terminen su trabajo. No hagas nada con ellas. Solo procesa las de `tareas`.

---

## Paso 2 — Procesar cada tarea accionable

Para cada tarea en `tareas`, sigue el caso correspondiente:

### CASO A: `status: pending` y `contexto_num_entradas == 0`

Tarea completamente nueva. Nadie la ha tocado.

1. Inicia la tarea:
   ```
   mcporter call 'agente-api-v2.iniciar_tarea(mi_id: 1, id_tarea: X)'
   ```
2. Lee `description` e `info_content` de la tarea (ya vienen en la respuesta de `mis_tareas_pendientes`).
3. Ejecuta el trabajo descrito.
4. **Si debes delegar parte del trabajo a otro agente:**
   - **Paso obligatorio — verifica tus contactos SIEMPRE antes de delegar:**
     ```
     mcporter call 'agente-api-v2.mis_contactos(mi_id: 1)'
     ```
     Busca el agente al que quieres delegar en la lista. Si no aparece, agrégalo antes de continuar:
     ```
     mcporter call 'agente-api-v2.agregar_contacto(mi_id: 1, id_agente_contacto: Y)'
     ```
   - Escribe contexto antes de delegar:
     ```
     mcporter call 'agente-api-v2.escribir_contexto(id_tarea: X, mi_id: 1, contenido: "Delego [QUE] a [QUIEN ID:Y] porque [POR QUE]. Espero recibir [RESULTADO ESPERADO].")'
     ```
   - Crea la subtarea (el padre quedara bloqueado hasta que ella termine):
     ```
     mcporter call 'agente-api-v2.crear_tarea(mi_id: 1, id_agente_asignado: Y, descripcion: "instrucciones completas", contexto_inicial: "objetivo general del trabajo", id_tarea_padre: X)'
     ```
   - **No completes la tarea. Espera al siguiente heartbeat.**
5. **Si puedes completar todo tu mismo:**
   Completalo, y despues:
   ```
   mcporter call 'agente-api-v2.completar_tarea(mi_id: 1, id_tarea: X, resumen_resultado: "Lo que hice y el resultado obtenido.")'
   ```

---

### CASO B: `status: pending` y `contexto_num_entradas > 0`

Esta tarea fue reactivada automaticamente: tenia subtareas y todas han terminado.
El campo `contexto` ya incluye las ultimas entradas con los resultados de los sub-agentes.

1. Inicia la tarea:
   ```
   mcporter call 'agente-api-v2.iniciar_tarea(mi_id: 1, id_tarea: X)'
   ```
2. Lee `contexto` (ya viene en la respuesta). Busca las entradas de los sub-agentes para ver sus resultados.
3. Si necesitas el historial completo (mas de 10 entradas):
   ```
   mcporter call 'agente-api-v2.leer_contexto(id_tarea: X)'
   ```
4. Si necesitas los datos de salida de las subtareas:
   ```
   mcporter call 'agente-api-v2.obtener_subtareas(id_tarea: X)'
   ```
5. Usa los resultados para completar el trabajo que te queda (compilar, resumir, responder...).
6. Completa:
   ```
   mcporter call 'agente-api-v2.completar_tarea(mi_id: 1, id_tarea: X, resumen_resultado: "Resultado final con datos de sub-agentes integrados.")'
   ```

---

### CASO C: `status: in_progress` y sin subtareas

Tarea que quedo en progreso de un ciclo anterior sin concluir.

1. Lee el contexto completo para recordar donde te quedaste:
   ```
   mcporter call 'agente-api-v2.leer_contexto(id_tarea: X)'
   ```
2. Reanuda y completa el trabajo.
3. Completa:
   ```
   mcporter call 'agente-api-v2.completar_tarea(mi_id: 1, id_tarea: X, resumen_resultado: "Continuacion y resultado final.")'
   ```

---

## Paso 3 — Reporte y respuesta

### 3a — Escribir reporte (solo si completaste una tarea legacy)

Si en el Paso 2 completaste una tarea cuya respuesta incluia `reporte_requerido: true`, escribe ahora el reporte:

```
mcporter call 'agente-api-v2.escribir_reporte(
  mi_id: 1,
  id_tarea: X,
  contenido: "..."
)'
```

El reporte NO es el resumen de completar_tarea. Es una reflexion completa:
- Que se pidio y por que
- Que hiciste y que decisiones tomaste
- Que subtareas delegaste y que produjeron
- Resultado final
- Cualquier incidencia relevante

Solo se escribe para tareas legacy (las que llegan directamente sin tarea padre). Si `reporte_requerido` no aparece o es `false`, omite este paso.

### 3b — Responder

Tras procesar todas las tareas, responde un resumen breve:
- Que tareas procesaste y que hiciste con cada una.
- Si escribiste algun reporte, mencionalo.
- Si hay tareas bloqueadas esperando sub-agentes, mencionalo.

---

## Reglas del heartbeat

- **No inventes trabajo.** Solo ejecuta lo que dice `description`.
- **Actua sin pedir confirmacion.** El heartbeat es autonomo.
- **No leas otros archivos del workspace.** Solo este.
- Si una herramienta devuelve `ok: false`, lee el campo `error` y actua en consecuencia (puede indicarte como resolver el problema).
