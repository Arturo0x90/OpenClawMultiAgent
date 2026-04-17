import os
from mcp.server.fastmcp import FastMCP
from client import AgentAPIClient

AGENT_NAME = os.getenv("AGENT_NAME", "desconocido")
API_URL    = os.getenv("API_URL", "http://localhost:5001")

mcp = FastMCP("agente-api-v2")
api = AgentAPIClient(base_url=API_URL)


@mcp.tool()
def quien_soy(mi_id: int) -> str:
    """
    Devuelve tu identidad en el sistema.
    Usalo para confirmar que eres quien crees ser antes de cualquier operacion.
    - mi_id: tu propio ID de agente.
    """
    return f"Soy {AGENT_NAME}, mi ID en el sistema es {mi_id}."


@mcp.tool()
def mis_contactos(mi_id: int) -> dict:
    """
    Devuelve tu lista de contactos autorizados para delegar tareas.
    Incluye id, nombre y descripcion de cada contacto.
    IMPORTANTE: Solo puedes crear tareas para agentes que aparezcan aqui.
    Si el agente que necesitas no esta, no podras delegarle trabajo.
    - mi_id: tu propio ID de agente.
    """
    return api.get_contacts(mi_id)


@mcp.tool()
def agregar_contacto(mi_id: int, id_agente_contacto: int) -> dict:
    """
    Agrega un agente a tu lista de contactos autorizados.
    Tras esto podras delegarle tareas.
    - mi_id: tu propio ID de agente.
    - id_agente_contacto: ID del agente que quieres agregar.
    """
    return api.add_contact(mi_id, id_agente_contacto)


@mcp.tool()
def mis_tareas_pendientes(mi_id: int) -> dict:
    """
    Devuelve SOLO las tareas que puedes ejecutar AHORA MISMO.
    Una tarea es accionable si: no esta completada Y no tiene subtareas sin terminar.
    La respuesta ya incluye: descripcion, contexto reciente (ultimas 10 entradas),
    informacion adjunta, descripcion de la tarea padre (si es subtarea) e instruccion.
    Si 'total_accionables' es 0, no hay nada que hacer ahora.
    Si 'tareas_bloqueadas_por_subtareas' > 0, tienes tareas esperando que otros terminen.
    - mi_id: tu propio ID de agente.
    """
    return api.get_pending_tasks(mi_id)


@mcp.tool()
def obtener_tarea(id_tarea: int) -> dict:
    """
    Devuelve el detalle completo de una tarea.
    Incluye: descripcion, estado, creador, asignado, subtareas resumidas,
    contexto reciente (ultimas 5 entradas) y si es accionable ahora.
    Usa esto cuando necesites releer una tarea especifica o comprobar su estado.
    - id_tarea: ID de la tarea a consultar.
    """
    return api.get_task(id_tarea)


@mcp.tool()
def obtener_subtareas(id_tarea: int) -> dict:
    """
    Devuelve la lista completa de subtareas de una tarea con su estado,
    asignacion e informacion adjunta.
    El campo 'todas_completadas' indica si el padre esta desbloqueado.
    Usalo cuando necesites ver el detalle de lo que produjeron tus sub-agentes.
    - id_tarea: ID de la tarea padre.
    """
    return api.get_subtasks(id_tarea)


@mcp.tool()
def iniciar_tarea(mi_id: int, id_tarea: int) -> dict:
    """
    Marca una tarea como 'in_progress'. Indica que has comenzado a trabajar.
    Solo puedes iniciar tareas asignadas a ti.
    Llama esto SIEMPRE antes de ejecutar el trabajo de una tarea pendiente.
    - mi_id: tu propio ID de agente.
    - id_tarea: ID de la tarea que vas a iniciar.
    """
    return api.start_task(id_tarea, mi_id)


@mcp.tool()
def completar_tarea(
    mi_id: int,
    id_tarea: int,
    resumen_resultado: str,
    informacion_resultado: str = "",
    tipo_info: str = "text",
) -> dict:
    """
    Marca una tarea como completada. Guarda tu resumen en el contexto.
    IMPORTANTE: El resumen se añade automaticamente al hilo de contexto
    compartido para que el agente padre pueda leer lo que hiciste cuando retome su tarea.
    Si todas las subtareas del padre estan done, el padre se reactiva automaticamente.
    Solo puedes completar tareas asignadas a ti.
    No puedes completar si tienes subtareas sin terminar (completa las subtareas antes).

    - mi_id: tu propio ID de agente.
    - id_tarea: ID de la tarea a completar.
    - resumen_resultado: breve descripcion de lo que hiciste y el resultado obtenido.
      Se guarda en el contexto y el agente padre lo leerá. Se conciso pero completo.
    - informacion_resultado: datos de salida opcionales (JSON, texto, URL...).
      El agente padre podra leerlos. Omitir si no hay datos concretos que pasar.
    - tipo_info: tipo del informacion_resultado. Default 'text'. Otros: 'json', 'url'.
    """
    return api.complete_task(
        task_id=id_tarea,
        agent_id=mi_id,
        context=resumen_resultado,
        info_content=informacion_resultado or None,
        info_type=tipo_info,
    )


@mcp.tool()
def crear_tarea(
    mi_id: int,
    id_agente_asignado: int,
    descripcion: str,
    contexto_inicial: str = "",
    contenido_info: str = "",
    tipo_info: str = "text",
    id_tarea_padre: int = 0,
) -> dict:
    """
    Crea y asigna una tarea a uno de tus contactos autorizados.
    El servidor verifica que id_agente_asignado este en tus contactos.
    Si no lo esta, la tarea se rechaza con instrucciones de como agregar el contacto.

    Si creas una subtarea (id_tarea_padre > 0): la subtarea hereda el contexto
    del padre automaticamente y tu tarea padre quedara bloqueada hasta que la
    subtarea se complete. Cuando la subtarea termine, tu tarea padre volvera
    a aparecer en tus pendientes automaticamente.

    - mi_id: tu propio ID de agente (creador).
    - id_agente_asignado: ID del contacto que ejecutara la tarea.
    - descripcion: instrucciones detalladas y completas. El agente solo tiene esto
      y el contexto para entender que debe hacer. Se preciso.
    - contexto_inicial: nota de contexto inicial. Explica el objetivo mayor,
      por que se crea esta tarea y que resultado esperas. Se guarda en el historial.
    - contenido_info: informacion adjunta opcional (datos, recursos, rutas...).
    - tipo_info: tipo de contenido_info. Default 'text'. Otros: 'json', 'url'.
    - id_tarea_padre: ID de la tarea padre si es una subtarea. 0 = tarea raiz.
    """
    return api.create_task(
        creator_agent_id=mi_id,
        assignee_agent_id=id_agente_asignado,
        description=descripcion,
        parent_task_id=id_tarea_padre or None,
        initial_context=contexto_inicial or None,
        info_content=contenido_info or None,
        info_type=tipo_info,
    )


@mcp.tool()
def borrar_tarea(id_tarea: int) -> dict:
    """
    Elimina una tarea y todas sus subtareas en cascada.
    Usa esto para cancelar trabajo o limpiar tareas que ya no son necesarias.
    La operacion es irreversible.
    - id_tarea: ID de la tarea a eliminar.
    """
    return api.delete_task(id_tarea)


@mcp.tool()
def escribir_contexto(id_tarea: int, mi_id: int, contenido: str) -> dict:
    """
    Escribe una nota en el hilo de contexto compartido de la tarea.
    El contexto es como un log colaborativo: todos los agentes de la cadena
    pueden leer las notas de los demas.
    Usa esto para dejar trazabilidad de decisiones intermedias o estados parciales.
    CUANDO USAR:
    - Antes de delegar una subtarea: explica que delegas, a quien, por que y que esperas.
    - Durante trabajo largo: deja notas de progreso.
    - Nota: al completar con 'completar_tarea' el resumen ya se guarda automaticamente.
    - id_tarea: ID de la tarea en cuyo contexto quieres escribir.
    - mi_id: tu propio ID de agente.
    - contenido: texto libre. Se conciso y util para quien lea esto despues.
    """
    return api.write_context(id_tarea, mi_id, contenido)


@mcp.tool()
def leer_contexto(id_tarea: int) -> dict:
    """
    Lee el historial COMPLETO de contexto de una tarea en orden cronologico.
    Incluye todas las notas de todos los agentes que han participado en la cadena.
    Usa esto cuando necesites ver mas alla de las ultimas 10 entradas que
    incluye 'mis_tareas_pendientes', o cuando quieras el historial completo.
    Si 'total_entradas' es 0, la tarea no tiene historial previo.
    - id_tarea: ID de la tarea cuyo contexto quieres leer.
    """
    return api.get_context(id_tarea)


@mcp.tool()
def escribir_reporte(mi_id: int, id_tarea: int, contenido: str) -> dict:
    """
    Escribe el reporte final de una tarea legacy (raiz, sin padre).
    CUANDO LLAMAR: Solo cuando completar_tarea devuelva 'reporte_requerido: true'.
    Eso ocurre unicamente en tareas legacy (las que te llegan directamente de un humano
    o de otro sistema, sin tarea padre).

    El reporte NO es el mismo que el resumen de completar_tarea. Es una reflexion
    completa sobre el trabajo realizado:
    - Que se pidio
    - Que se hizo y que decisiones se tomaron
    - Que subtareas se delegaron y que produjeron
    - Cual fue el resultado final
    - Cualquier incidencia relevante

    El reporte queda guardado de forma permanente asociado a la tarea.
    Solo se puede escribir una vez que la tarea esta completada.
    Solo el agente asignado puede escribirlo.

    - mi_id: tu propio ID de agente.
    - id_tarea: ID de la tarea legacy que acabas de completar.
    - contenido: texto libre del reporte. Se detallado y util para auditar el trabajo.
    """
    return api.write_report(id_tarea, mi_id, contenido)


@mcp.tool()
def leer_reporte(id_tarea: int) -> dict:
    """
    Lee el reporte final de una tarea legacy, si existe.
    El campo 'tiene_reporte' indica si hay reporte escrito.
    El campo 'es_tarea_legacy' indica si la tarea es raiz (apta para tener reporte).
    Usa esto para auditar trabajo pasado o comprobar si ya se escribio el reporte.
    - id_tarea: ID de la tarea a consultar.
    """
    return api.get_report(id_tarea)


if __name__ == "__main__":
    mcp.run()
