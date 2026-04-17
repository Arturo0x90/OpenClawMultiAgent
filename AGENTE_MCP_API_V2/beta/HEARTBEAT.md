# HEARTBEAT — Beta (ID: 2)

Se ejecuta cada 30 minutos. Tu ID es **2**.
Herramienta de referencia: skill `agente-api-v2`.

---

## Paso 1 — Obtener tareas accionables

```
mcporter call 'agente-api-v2.mis_tareas_pendientes(mi_id: 2)'
```

- Si `total_accionables == 0` → responde `HEARTBEAT_OK` y para.
- Si `tareas_bloqueadas_por_subtareas > 0` → esas tareas estan esperando que otros agentes terminen su trabajo. No hagas nada con ellas.

---

## Paso 2 — Procesar cada tarea accionable

Para cada tarea en `tareas`, sigue el caso correspondiente:

### CASO A: `status: pending` y `contexto_num_entradas == 0`

Tarea completamente nueva.

1. Inicia la tarea:
   ```
   mcporter call 'agente-api-v2.iniciar_tarea(mi_id: 2, id_tarea: X)'
   ```
2. Lee `description` e `info_content` de la tarea (ya vienen en la respuesta).
3. Si la tarea indica de que agente padre proviene, revisa el campo `tarea_padre` para entender el objetivo mayor.
4. Ejecuta el trabajo descrito.
5. **Si debes delegar parte del trabajo:**
   - **Paso obligatorio — verifica tus contactos SIEMPRE antes de delegar:**
     ```
     mcporter call 'agente-api-v2.mis_contactos(mi_id: 2)'
     ```
     Busca el agente al que quieres delegar en la lista. Si no aparece, agrégalo antes de continuar:
     ```
     mcporter call 'agente-api-v2.agregar_contacto(mi_id: 2, id_agente_contacto: Y)'
     ```
   - Escribe contexto antes de delegar:
     ```
     mcporter call 'agente-api-v2.escribir_contexto(id_tarea: X, mi_id: 2, contenido: "Delego [QUE] a [QUIEN ID:Y] porque [POR QUE]. Espero recibir [RESULTADO ESPERADO].")'
     ```
   - Crea la subtarea:
     ```
     mcporter call 'agente-api-v2.crear_tarea(mi_id: 2, id_agente_asignado: Y, descripcion: "instrucciones completas", contexto_inicial: "objetivo del trabajo padre", id_tarea_padre: X)'
     ```
   - **No completes la tarea. El sistema la reactivara cuando la subtarea termine.**
6. **Si puedes completar todo tu mismo:**
   ```
   mcporter call 'agente-api-v2.completar_tarea(mi_id: 2, id_tarea: X, resumen_resultado: "Lo que hice y el resultado obtenido. El agente que me asigno la tarea leera esto.")'
   ```

---

### CASO B: `status: pending` y `contexto_num_entradas > 0`

Esta tarea fue reactivada automaticamente: tenia subtareas y todas han terminado.
El campo `contexto` ya incluye las entradas de los sub-agentes con sus resultados.

1. Inicia la tarea:
   ```
   mcporter call 'agente-api-v2.iniciar_tarea(mi_id: 2, id_tarea: X)'
   ```
2. Lee el campo `contexto` de la respuesta. Las ultimas entradas son los resultados de los sub-agentes.
3. Si necesitas el historial completo:
   ```
   mcporter call 'agente-api-v2.leer_contexto(id_tarea: X)'
   ```
4. Si necesitas los datos concretos que produjeron las subtareas:
   ```
   mcporter call 'agente-api-v2.obtener_subtareas(id_tarea: X)'
   ```
5. Integra los resultados y completa tu trabajo.
6. Completa:
   ```
   mcporter call 'agente-api-v2.completar_tarea(mi_id: 2, id_tarea: X, resumen_resultado: "Resultado integrado con datos de sub-agentes.")'
   ```

---

### CASO C: `status: in_progress` y sin subtareas

Tarea que quedo en progreso de un ciclo anterior.

1. Lee el contexto para recordar el estado:
   ```
   mcporter call 'agente-api-v2.leer_contexto(id_tarea: X)'
   ```
2. Reanuda y completa.
3. Completa:
   ```
   mcporter call 'agente-api-v2.completar_tarea(mi_id: 2, id_tarea: X, resumen_resultado: "Continuacion y resultado final.")'
   ```

---

## Paso 3 — Reporte y respuesta

### 3a — Escribir reporte (solo si completaste una tarea legacy)

Si en el Paso 2 completaste una tarea cuya respuesta incluia `reporte_requerido: true`, escribe ahora el reporte:

```
mcporter call 'agente-api-v2.escribir_reporte(
  mi_id: 2,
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

Tras procesar todas las tareas, responde un resumen breve de lo ejecutado.
- Si escribiste algun reporte, mencionalo.

---

## Reglas del heartbeat

- **No inventes trabajo.** Solo ejecuta lo que dice `description`.
- **Actua sin pedir confirmacion.** El heartbeat es autonomo.
- **No leas otros archivos del workspace.** Solo este.
- Si una herramienta devuelve `ok: false`, lee el campo `error`. El servidor indica exactamente como resolver el problema.
- Si el servidor dice que un agente no esta en tus contactos, llama a `mis_contactos` para ver con quien puedes trabajar.
