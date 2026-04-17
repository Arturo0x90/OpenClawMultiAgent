import pymysql
from flask import Blueprint, jsonify, request

from ..db import agent_exists, cascade_reactivate, get_db
from ..hooks import notify_new_task, notify_task_reactivated

tasks_bp = Blueprint("tasks", __name__)


@tasks_bp.get("/tasks")
def list_tasks():
    """
    Lista tareas con filtros opcionales.

    Query params opcionales:
    - status (str): pending, in_progress, done
    - agent_id (int): Filtrar por agente asignado
    - departamento (str): Filtrar por departamento del agente asignado
    - search (str): Busqueda en description (LIKE %...%)
    - limit (int): Maximo a devolver (default 50, max 200)
    - offset (int): Para paginacion (default 0)
    """
    status_filter = request.args.get("status")
    agent_id_filter = request.args.get("agent_id")
    departamento_filter = request.args.get("departamento")
    search_filter = (request.args.get("search") or "").strip() or None

    try:
        limit = int(request.args.get("limit", 50))
        limit = max(1, min(limit, 200))
    except (ValueError, TypeError):
        return jsonify({"ok": False, "error": "El parametro 'limit' debe ser un entero."}), 400

    try:
        offset = int(request.args.get("offset", 0))
        offset = max(0, offset)
    except (ValueError, TypeError):
        return jsonify({"ok": False, "error": "El parametro 'offset' debe ser un entero."}), 400

    valid_statuses = ("pending", "in_progress", "done")
    if status_filter and status_filter not in valid_statuses:
        return jsonify({
            "ok": False,
            "error": f"El parametro 'status' debe ser uno de: {', '.join(valid_statuses)}.",
        }), 400

    agent_id_int = None
    if agent_id_filter:
        try:
            agent_id_int = int(agent_id_filter)
        except (ValueError, TypeError):
            return jsonify({"ok": False, "error": "El parametro 'agent_id' debe ser un entero."}), 400

    db = get_db()
    with db.cursor() as cur:
        conditions = []
        params = []

        if status_filter:
            conditions.append("t.status = %s")
            params.append(status_filter)
        if agent_id_int is not None:
            conditions.append("t.assignee_agent_id = %s")
            params.append(agent_id_int)
        if departamento_filter:
            conditions.append("da.name = %s")
            params.append(departamento_filter)
        if search_filter:
            conditions.append("t.description LIKE %s")
            params.append(f"%{search_filter}%")

        where_clause = ("WHERE " + " AND ".join(conditions)) if conditions else ""

        cur.execute(
            f"""
            SELECT t.id, t.description, t.status,
                   t.creator_agent_id, ac.name AS creador_nombre,
                   dc.name AS creador_departamento,
                   t.assignee_agent_id, aa.name AS asignado_nombre,
                   da.name AS asignado_departamento,
                   t.parent_task_id,
                   t.created_at, t.completed_at
            FROM task t
            LEFT JOIN agent      ac ON ac.id = t.creator_agent_id
            LEFT JOIN department dc ON dc.id = ac.department_id
            JOIN  agent      aa ON aa.id = t.assignee_agent_id
            LEFT JOIN department da ON da.id = aa.department_id
            {where_clause}
            ORDER BY t.created_at DESC
            LIMIT %s OFFSET %s
            """,
            params + [limit, offset],
        )
        tareas = cur.fetchall()

    for t in tareas:
        if t.get("created_at"):
            t["created_at"] = t["created_at"].isoformat()
        if t.get("completed_at"):
            t["completed_at"] = t["completed_at"].isoformat()
        t["es_subtarea"] = t["parent_task_id"] is not None
        t["es_tarea_raiz"] = t["parent_task_id"] is None

    return jsonify({
        "ok": True,
        "total": len(tareas),
        "tareas": tareas,
    })


@tasks_bp.post("/tasks")
def create_task():
    """
    Crea una tarea y la asigna a un agente.

    REGLA DE CONTACTOS: Si el agente asignado es diferente al creador,
    el asignado DEBE estar en la lista de contactos del creador.
    Si no lo esta, la tarea se rechaza con un error explicativo.
    Un agente SI puede crearse tareas a si mismo sin restriccion de contactos.

    Body:
    - creator_agent_id (int, required): Agente que crea la tarea
    - assignee_agent_id (int, required): Agente que realizara la tarea
    - description (str, required): Descripcion detallada de lo que hay que hacer
    - parent_task_id (int, optional): ID de la tarea padre (convierte esta en subtarea)
    - initial_context (str, optional): Nota inicial de contexto para arrancar con informacion
    - info_content (str, optional): Informacion adjunta (datos, recursos, etc.)
    - info_type (str, optional): Tipo de info adjunta. Default: 'text'. Otros: 'json', 'url', etc.
    """
    data = request.get_json()
    if not data:
        return jsonify({
            "ok": False,
            "error": "Cuerpo vacio. Se requiere JSON.",
        }), 400

    creator_id = data.get("creator_agent_id")
    assignee_id = data.get("assignee_agent_id")
    description = (data.get("description") or "").strip()

    if not creator_id:
        return jsonify({
            "ok": False,
            "error": "Falta 'creator_agent_id'. Indica quien crea la tarea.",
        }), 400
    if not assignee_id:
        return jsonify({
            "ok": False,
            "error": "Falta 'assignee_agent_id'. Indica a quien se le asigna la tarea.",
        }), 400
    if not description:
        return jsonify({
            "ok": False,
            "error": "Falta 'description'. Describe detalladamente lo que hay que hacer.",
        }), 400

    db = get_db()
    with db.cursor() as cur:
        creador = agent_exists(cur, creator_id)
        if not creador:
            return jsonify({
                "ok": False,
                "error": f"El agente creador con id {creator_id} no existe.",
            }), 404

        asignado = agent_exists(cur, assignee_id)
        if not asignado:
            return jsonify({
                "ok": False,
                "error": f"El agente asignado con id {assignee_id} no existe.",
            }), 404

        if int(creator_id) != int(assignee_id):
            cur.execute(
                "SELECT 1 FROM agent_contact WHERE agent_id = %s AND contact_agent_id = %s",
                (creator_id, assignee_id),
            )
            if not cur.fetchone():
                return jsonify({
                    "ok": False,
                    "error": (
                        f"'{asignado['name']}' (id {assignee_id}) NO esta en la lista de contactos "
                        f"de '{creador['name']}'. No puedes asignarle tareas. "
                    ),
                }), 403

        parent_task_id = data.get("parent_task_id")
        parent_context_id = None
        parent_info = None
        if parent_task_id:
            cur.execute(
                "SELECT id, description, context_id, assignee_agent_id FROM task WHERE id = %s",
                (parent_task_id,),
            )
            parent_row = cur.fetchone()
            if not parent_row:
                return jsonify({
                    "ok": False,
                    "error": f"La tarea padre con id {parent_task_id} no existe.",
                }), 404
            parent_context_id = parent_row.get("context_id")
            parent_info = parent_row

        try:
            cur.execute(
                "INSERT INTO task (description, creator_agent_id, assignee_agent_id, parent_task_id) "
                "VALUES (%s, %s, %s, %s)",
                (description, creator_id, assignee_id, parent_task_id),
            )
            task_id = cur.lastrowid

            # Subtarea hereda el contexto del padre; tarea raíz crea uno nuevo.
            if parent_task_id and parent_context_id:
                cur.execute("UPDATE task SET context_id = %s WHERE id = %s", (parent_context_id, task_id))
                context_id = parent_context_id
            else:
                cur.execute("INSERT INTO context () VALUES ()")
                context_id = cur.lastrowid
                cur.execute("UPDATE task SET context_id = %s WHERE id = %s", (context_id, task_id))

            initial_context = (data.get("initial_context") or "").strip()
            if initial_context:
                cur.execute(
                    "INSERT INTO context_entry (context_id, agent_id, content) VALUES (%s, %s, %s)",
                    (context_id, creator_id, initial_context),
                )

            info_content = (data.get("info_content") or "").strip()
            if info_content:
                cur.execute(
                    "INSERT INTO information (task_id, content, content_type) VALUES (%s, %s, %s)",
                    (task_id, info_content, data.get("info_type") or "text"),
                )

            db.commit()
        except pymysql.IntegrityError as e:
            return jsonify({
                "ok": False,
                "error": "Error de integridad al crear la tarea. Verifica que los IDs sean validos.",
                "detalle": str(e),
            }), 409

    notify_new_task(assignee_id, task_id, description, asignado["name"])

    mensaje = (
        f"Tarea #{task_id} creada. "
        f"Creada por '{creador['name']}', asignada a '{asignado['name']}'."
    )
    if parent_task_id:
        desc_padre = parent_info["description"][:100] if parent_info else "?"
        mensaje += f" Es subtarea de la tarea #{parent_task_id} ('{desc_padre}...')."
    if initial_context:
        mensaje += " Se incluyo contexto inicial."
    if info_content:
        mensaje += " Se adjunto informacion."

    return jsonify({
        "ok": True,
        "mensaje": mensaje,
        "task_id": task_id,
        "creador": {"id": creator_id, "nombre": creador["name"]},
        "asignado": {"id": assignee_id, "nombre": asignado["name"]},
        "es_subtarea": parent_task_id is not None,
        "parent_task_id": parent_task_id,
        "context_id": context_id,
        "proxima_accion": f"El agente '{asignado['name']}' debe consultar sus tareas pendientes: GET /agent/{assignee_id}/tasks/pending",
    }), 201


@tasks_bp.post("/task/<int:task_id>/complete")
def complete_task(task_id):
    """
    Marca una tarea como completada.

    REGLAS:
    - Solo el agente asignado puede completarla.
    - No se puede completar si tiene subtareas sin terminar.
    - Se debe incluir un breve contexto/resumen del resultado.

    CASCADE AUTOMATICO: Si esta tarea es una subtarea y todas las demas
    subtareas de su tarea padre tambien estan completadas, la tarea padre
    se reactiva automaticamente (vuelve a 'pending') para que su agente
    pueda retomar el trabajo.

    Body:
    - agent_id (int, required): Tu ID de agente (debes ser el agente asignado)
    - context (str, required): Breve resumen de lo que hiciste o el resultado obtenido
    - info_content (str, optional): Informacion de salida o resultado (reemplaza info anterior)
    - info_type (str, optional): Tipo de info. Default: 'text'
    """
    data = request.get_json()
    if not data:
        return jsonify({
            "ok": False,
            "error": "Cuerpo vacio. Se requiere JSON con 'agent_id' y 'context'.",
        }), 400

    agent_id = data.get("agent_id")
    context_text = (data.get("context") or "").strip()

    if not agent_id:
        return jsonify({
            "ok": False,
            "error": "Falta 'agent_id'. Debes identificarte como el agente asignado a esta tarea.",
        }), 400
    if not context_text:
        return jsonify({
            "ok": False,
            "error": "Falta 'context'. Incluye un breve resumen de lo que hiciste o el resultado obtenido.",
        }), 400

    db = get_db()
    with db.cursor() as cur:
        cur.execute(
            "SELECT id, status, assignee_agent_id, context_id, parent_task_id, description "
            "FROM task WHERE id = %s",
            (task_id,),
        )
        tarea = cur.fetchone()
        if not tarea:
            return jsonify({
                "ok": False,
                "error": f"No existe ninguna tarea con id {task_id}.",
            }), 404

        if tarea["status"] == "done":
            return jsonify({
                "ok": False,
                "error": f"La tarea {task_id} ya estaba completada. No se puede completar dos veces.",
            }), 409

        if tarea["assignee_agent_id"] != int(agent_id):
            asignado = agent_exists(cur, tarea["assignee_agent_id"])
            return jsonify({
                "ok": False,
                "error": (
                    f"Solo el agente asignado puede completar esta tarea. "
                    f"La tarea {task_id} esta asignada a '{asignado['name'] if asignado else '?'}' "
                    f"(id {tarea['assignee_agent_id']}), no a ti (id {agent_id})."
                ),
            }), 403

        cur.execute(
            "SELECT COUNT(*) AS pendientes FROM task WHERE parent_task_id = %s AND status != 'done'",
            (task_id,),
        )
        pendientes = cur.fetchone()["pendientes"]
        if pendientes > 0:
            return jsonify({
                "ok": False,
                "error": (
                    f"No puedes completar la tarea {task_id} porque tiene {pendientes} "
                    f"subtarea(s) sin terminar. Deben completarse primero."
                ),
                "subtareas_pendientes": pendientes,
            }), 409

        cur.execute(
            "UPDATE task SET status = 'done', completed_at = NOW() WHERE id = %s",
            (task_id,),
        )

        context_id = tarea["context_id"]
        if not context_id:
            cur.execute("INSERT INTO context () VALUES ()")
            context_id = cur.lastrowid
            cur.execute("UPDATE task SET context_id = %s WHERE id = %s", (context_id, task_id))

        cur.execute(
            "INSERT INTO context_entry (context_id, agent_id, content) VALUES (%s, %s, %s)",
            (context_id, agent_id, context_text),
        )

        info_content = (data.get("info_content") or "").strip()
        if info_content:
            cur.execute(
                "INSERT INTO information (task_id, content, content_type) VALUES (%s, %s, %s) "
                "ON DUPLICATE KEY UPDATE content = VALUES(content), content_type = VALUES(content_type)",
                (task_id, info_content, data.get("info_type") or "text"),
            )

        padre_reactivado = cascade_reactivate(cur, task_id)

        es_legacy = tarea["parent_task_id"] is None

        db.commit()

        agente = agent_exists(cur, agent_id)

    if padre_reactivado:
        notify_task_reactivated(
            parent_assignee_db_id=padre_reactivado["assignee_agent_id"],
            parent_task_id=padre_reactivado["id"],
            parent_description=padre_reactivado["description"],
            parent_assignee_name=padre_reactivado["asignado_nombre"],
            completed_task_id=task_id,
            completed_description=tarea["description"],
            completer_name=agente["name"] if agente else str(agent_id),
            completed_summary=context_text,
        )

    respuesta = {
        "ok": True,
        "mensaje": f"Tarea #{task_id} completada por '{agente['name'] if agente else agent_id}'.",
        "tarea_completada": task_id,
        "contexto_guardado": True,
        "info_adjuntada": bool(info_content),
        "es_tarea_legacy": es_legacy,
        "reporte_requerido": es_legacy,
        "cascade": None,
    }

    if es_legacy:
        respuesta["instruccion_reporte"] = (
            f"Esta es una tarea legacy (raiz). Debes escribir un reporte final con: "
            f"POST /task/{task_id}/report "
            f"con body {{\"agent_id\": {agent_id}, \"content\": \"tu reporte aqui\"}}."
        )

    if padre_reactivado:
        respuesta["cascade"] = {
            "tarea_padre_reactivada": True,
            "tarea_padre_id": padre_reactivado["id"],
            "tarea_padre_descripcion": padre_reactivado["description"][:200],
            "asignada_a": padre_reactivado["asignado_nombre"],
            "asignada_a_id": padre_reactivado["assignee_agent_id"],
            "mensaje": (
                f"Todas las subtareas de la tarea #{padre_reactivado['id']} estan completadas. "
                f"La tarea padre ha sido reactivada y '{padre_reactivado['asignado_nombre']}' "
                f"puede retomar su ejecucion."
            ),
        }
        respuesta["mensaje"] += (
            f" La tarea padre #{padre_reactivado['id']} ha sido reactivada automaticamente "
            f"para '{padre_reactivado['asignado_nombre']}'."
        )
    else:
        respuesta["cascade"] = {
            "tarea_padre_reactivada": False,
            "mensaje": "No aplica cascade (tarea raiz o quedan subtareas hermanas pendientes).",
        }

    return jsonify(respuesta)


@tasks_bp.post("/task/<int:task_id>/start")
def start_task(task_id):
    """
    Marca la tarea como 'in_progress'. Indica que el agente ha comenzado a trabajar en ella.

    Body:
    - agent_id (int, required): Tu ID de agente (debes ser el agente asignado)
    """
    data = request.get_json()
    if not data:
        return jsonify({
            "ok": False,
            "error": "Cuerpo vacio. Se requiere JSON con 'agent_id'.",
        }), 400

    agent_id = data.get("agent_id")
    if not agent_id:
        return jsonify({
            "ok": False,
            "error": "Falta 'agent_id'. Debes identificarte.",
        }), 400

    db = get_db()
    with db.cursor() as cur:
        cur.execute(
            "SELECT id, status, assignee_agent_id FROM task WHERE id = %s",
            (task_id,),
        )
        tarea = cur.fetchone()
        if not tarea:
            return jsonify({
                "ok": False,
                "error": f"No existe ninguna tarea con id {task_id}.",
            }), 404

        if tarea["status"] == "done":
            return jsonify({
                "ok": False,
                "error": f"La tarea {task_id} ya esta completada. No se puede reiniciar.",
            }), 409

        if tarea["assignee_agent_id"] != int(agent_id):
            asignado = agent_exists(cur, tarea["assignee_agent_id"])
            return jsonify({
                "ok": False,
                "error": (
                    f"Solo el agente asignado puede iniciar esta tarea. "
                    f"Esta asignada a '{asignado['name'] if asignado else '?'}' "
                    f"(id {tarea['assignee_agent_id']}), no a ti (id {agent_id})."
                ),
            }), 403

        if tarea["status"] == "in_progress":
            return jsonify({
                "ok": True,
                "mensaje": f"La tarea {task_id} ya estaba en progreso. No se realizo ningun cambio.",
                "status": "in_progress",
            })

        cur.execute("UPDATE task SET status = 'in_progress' WHERE id = %s", (task_id,))
        db.commit()

        agente = agent_exists(cur, agent_id)

    return jsonify({
        "ok": True,
        "mensaje": (
            f"Tarea #{task_id} marcada como 'in_progress' por '{agente['name'] if agente else agent_id}'. "
            f"Cuando termines, usa POST /task/{task_id}/complete."
        ),
        "task_id": task_id,
        "status": "in_progress",
    })


@tasks_bp.get("/task/<int:task_id>")
def get_task(task_id):
    db = get_db()
    with db.cursor() as cur:
        cur.execute(
            "SELECT t.id, t.description, t.status, "
            "t.creator_agent_id, t.assignee_agent_id, t.parent_task_id, t.context_id, "
            "t.created_at, t.completed_at, "
            "i.content AS info_content, i.content_type AS info_type "
            "FROM task t "
            "LEFT JOIN information i ON i.task_id = t.id "
            "WHERE t.id = %s",
            (task_id,),
        )
        tarea = cur.fetchone()
        if not tarea:
            return jsonify({
                "ok": False,
                "error": f"No existe ninguna tarea con id {task_id}.",
            }), 404

        def _agent_with_dept(agent_id):
            if not agent_id:
                return None
            cur.execute(
                "SELECT a.id, a.name, a.description, d.name AS departamento "
                "FROM agent a LEFT JOIN department d ON d.id = a.department_id "
                "WHERE a.id = %s",
                (agent_id,),
            )
            return cur.fetchone()

        creador = _agent_with_dept(tarea["creator_agent_id"])
        asignado = _agent_with_dept(tarea["assignee_agent_id"])

        if tarea.get("created_at"):
            tarea["created_at"] = tarea["created_at"].isoformat()
        if tarea.get("completed_at"):
            tarea["completed_at"] = tarea["completed_at"].isoformat()

        cur.execute(
            "SELECT id, description, status, assignee_agent_id, created_at "
            "FROM task WHERE parent_task_id = %s ORDER BY created_at ASC",
            (task_id,),
        )
        subtareas = cur.fetchall()
        for s in subtareas:
            if s.get("created_at"):
                s["created_at"] = s["created_at"].isoformat()

        subtareas_done = sum(1 for s in subtareas if s["status"] == "done")
        subtareas_pending = len(subtareas) - subtareas_done

        es_accionable = (
            tarea["status"] != "done" and subtareas_pending == 0
        )

        contexto = []
        if tarea.get("context_id"):
            cur.execute(
                "SELECT ce.agent_id, a.name AS agente, ce.content, ce.created_at "
                "FROM context_entry ce "
                "JOIN agent a ON a.id = ce.agent_id "
                "WHERE ce.context_id = %s "
                "ORDER BY ce.created_at DESC LIMIT 5",
                (tarea["context_id"],),
            )
            contexto_raw = cur.fetchall()
            for e in contexto_raw:
                if e.get("created_at"):
                    e["created_at"] = e["created_at"].isoformat()
            contexto = list(reversed(contexto_raw))

    return jsonify({
        "ok": True,
        "tarea": tarea,
        "creador_nombre": creador["name"] if creador else None,
        "creador_departamento": creador["departamento"] if creador else None,
        "asignado_nombre": asignado["name"] if asignado else None,
        "asignado_departamento": asignado["departamento"] if asignado else None,
        "es_accionable_ahora": es_accionable,
        "subtareas": {
            "total": len(subtareas),
            "completadas": subtareas_done,
            "pendientes": subtareas_pending,
            "lista": subtareas,
        },
        "contexto_reciente": contexto,
    })


@tasks_bp.delete("/task/<int:task_id>")
def delete_task(task_id):
    db = get_db()
    with db.cursor() as cur:
        cur.execute(
            "SELECT id, description, status, assignee_agent_id FROM task WHERE id = %s",
            (task_id,),
        )
        tarea = cur.fetchone()
        if not tarea:
            return jsonify({
                "ok": False,
                "error": f"No existe ninguna tarea con id {task_id}.",
            }), 404

        cur.execute(
            "SELECT COUNT(*) AS total FROM task WHERE parent_task_id = %s",
            (task_id,),
        )
        subtareas = cur.fetchone()["total"]

        asignado = agent_exists(cur, tarea["assignee_agent_id"])
        cur.execute("DELETE FROM task WHERE id = %s", (task_id,))
        db.commit()

    return jsonify({
        "ok": True,
        "mensaje": (
            f"Tarea #{task_id} eliminada. "
            f"Estaba asignada a '{asignado['name'] if asignado else 'desconocido'}'. "
            + (f"Se eliminaron {subtareas} subtarea(s) en cascada." if subtareas > 0 else "No tenia subtareas.")
        ),
        "tarea_eliminada": task_id,
        "subtareas_eliminadas_en_cascada": subtareas,
    })


@tasks_bp.get("/task/<int:task_id>/subtasks")
def get_subtasks(task_id):
    db = get_db()
    with db.cursor() as cur:
        cur.execute("SELECT id, description FROM task WHERE id = %s", (task_id,))
        if not cur.fetchone():
            return jsonify({
                "ok": False,
                "error": f"No existe ninguna tarea con id {task_id}.",
            }), 404

        cur.execute(
            "SELECT t.id, t.description, t.status, "
            "t.assignee_agent_id, a.name AS asignado_nombre, "
            "t.created_at, t.completed_at, "
            "i.content AS info_content, i.content_type AS info_type "
            "FROM task t "
            "JOIN agent a ON a.id = t.assignee_agent_id "
            "LEFT JOIN information i ON i.task_id = t.id "
            "WHERE t.parent_task_id = %s "
            "ORDER BY t.created_at ASC",
            (task_id,),
        )
        subtareas = cur.fetchall()

    for s in subtareas:
        if s.get("created_at"):
            s["created_at"] = s["created_at"].isoformat()
        if s.get("completed_at"):
            s["completed_at"] = s["completed_at"].isoformat()

    total = len(subtareas)
    done = sum(1 for s in subtareas if s["status"] == "done")
    todas_done = (total > 0 and done == total)

    return jsonify({
        "ok": True,
        "tarea_padre_id": task_id,
        "total": total,
        "completadas": done,
        "pendientes": total - done,
        "todas_completadas": todas_done,
        "tarea_padre_desbloqueada": todas_done,
        "subtareas": subtareas,
    })


@tasks_bp.post("/task/<int:task_id>/context")
def write_context(task_id):
    """
    Escribe una entrada de contexto en la tarea.
    Util para dejar notas intermedias durante la ejecucion.

    Body:
    - agent_id (int, required): Tu ID de agente
    - content (str, required): El texto de contexto a guardar
    """
    data = request.get_json()
    if not data:
        return jsonify({
            "ok": False,
            "error": "Cuerpo vacio. Se requiere JSON con 'agent_id' y 'content'.",
        }), 400

    agent_id = data.get("agent_id")
    content = (data.get("content") or "").strip()

    if not agent_id:
        return jsonify({"ok": False, "error": "Falta 'agent_id'."}), 400
    if not content:
        return jsonify({"ok": False, "error": "Falta 'content'. El contexto no puede estar vacio."}), 400

    db = get_db()
    with db.cursor() as cur:
        cur.execute("SELECT id, context_id FROM task WHERE id = %s", (task_id,))
        tarea = cur.fetchone()
        if not tarea:
            return jsonify({"ok": False, "error": f"No existe la tarea {task_id}."}), 404

        agente = agent_exists(cur, agent_id)
        if not agente:
            return jsonify({"ok": False, "error": f"No existe el agente {agent_id}."}), 404

        context_id = tarea["context_id"]
        if not context_id:
            cur.execute("INSERT INTO context () VALUES ()")
            context_id = cur.lastrowid
            cur.execute("UPDATE task SET context_id = %s WHERE id = %s", (context_id, task_id))

        cur.execute(
            "INSERT INTO context_entry (context_id, agent_id, content) VALUES (%s, %s, %s)",
            (context_id, agent_id, content),
        )
        db.commit()

    return jsonify({
        "ok": True,
        "mensaje": f"Contexto guardado en la tarea #{task_id} por '{agente['name']}'.",
        "context_id": context_id,
    }), 201


@tasks_bp.get("/task/<int:task_id>/context")
def read_context(task_id):
    db = get_db()
    with db.cursor() as cur:
        cur.execute("SELECT id, context_id FROM task WHERE id = %s", (task_id,))
        tarea = cur.fetchone()
        if not tarea:
            return jsonify({"ok": False, "error": f"No existe la tarea {task_id}."}), 404

        context_id = tarea["context_id"]
        if not context_id:
            return jsonify({
                "ok": True,
                "mensaje": f"La tarea #{task_id} no tiene contexto aun.",
                "context_id": None,
                "total_entradas": 0,
                "entradas": [],
            })

        cur.execute(
            "SELECT ce.id, ce.agent_id, a.name AS agente, ce.content, ce.created_at "
            "FROM context_entry ce "
            "JOIN agent a ON a.id = ce.agent_id "
            "WHERE ce.context_id = %s "
            "ORDER BY ce.created_at ASC",
            (context_id,),
        )
        entradas = cur.fetchall()

    for e in entradas:
        if e.get("created_at"):
            e["created_at"] = e["created_at"].isoformat()

    return jsonify({
        "ok": True,
        "mensaje": f"Contexto de la tarea #{task_id}: {len(entradas)} entrada(s).",
        "context_id": context_id,
        "total_entradas": len(entradas),
        "entradas": entradas,
    })


@tasks_bp.post("/task/<int:task_id>/report")
def write_report(task_id):
    """
    Escribe el reporte final de una tarea legacy (raiz, sin padre).
    Solo las tareas sin parent_task_id pueden tener reporte.
    Solo se puede escribir si la tarea esta completada (status == 'done').
    Solo el agente asignado puede escribir el reporte.
    Si ya existe un reporte para esta tarea, se sobreescribe.

    Body:
    - agent_id (int, required): Tu ID de agente
    - content (str, required): El reporte final en texto libre
    """
    data = request.get_json()
    if not data:
        return jsonify({"ok": False, "error": "Cuerpo vacio. Se requiere JSON con 'agent_id' y 'content'."}), 400

    agent_id = data.get("agent_id")
    content = (data.get("content") or "").strip()

    if not agent_id:
        return jsonify({"ok": False, "error": "Falta 'agent_id'."}), 400
    if not content:
        return jsonify({"ok": False, "error": "Falta 'content'. El reporte no puede estar vacio."}), 400

    db = get_db()
    with db.cursor() as cur:
        cur.execute(
            "SELECT id, status, assignee_agent_id, parent_task_id FROM task WHERE id = %s",
            (task_id,),
        )
        tarea = cur.fetchone()
        if not tarea:
            return jsonify({"ok": False, "error": f"No existe la tarea {task_id}."}), 404

        if tarea["parent_task_id"] is not None:
            return jsonify({
                "ok": False,
                "error": (
                    f"La tarea {task_id} es una subtarea (tiene padre #{tarea['parent_task_id']}). "
                    "Los reportes solo se escriben para tareas legacy (raiz, sin padre)."
                ),
            }), 409

        if tarea["status"] != "done":
            return jsonify({
                "ok": False,
                "error": (
                    f"La tarea {task_id} aun no esta completada (status: '{tarea['status']}'). "
                    "Solo puedes escribir el reporte despues de completar la tarea."
                ),
            }), 409

        if tarea["assignee_agent_id"] != int(agent_id):
            asignado = agent_exists(cur, tarea["assignee_agent_id"])
            return jsonify({
                "ok": False,
                "error": (
                    f"Solo el agente asignado puede escribir el reporte. "
                    f"Esta tarea estaba asignada a '{asignado['name'] if asignado else '?'}' "
                    f"(id {tarea['assignee_agent_id']}), no a ti (id {agent_id})."
                ),
            }), 403

        agente = agent_exists(cur, agent_id)

        cur.execute(
            "INSERT INTO task_report (task_id, agent_id, content) VALUES (%s, %s, %s) "
            "ON DUPLICATE KEY UPDATE agent_id = VALUES(agent_id), content = VALUES(content), "
            "created_at = CURRENT_TIMESTAMP",
            (task_id, agent_id, content),
        )
        db.commit()

    return jsonify({
        "ok": True,
        "mensaje": f"Reporte de la tarea #{task_id} guardado por '{agente['name'] if agente else agent_id}'.",
        "task_id": task_id,
    }), 201


@tasks_bp.get("/task/<int:task_id>/report")
def read_report(task_id):
    db = get_db()
    with db.cursor() as cur:
        cur.execute("SELECT id, parent_task_id FROM task WHERE id = %s", (task_id,))
        tarea = cur.fetchone()
        if not tarea:
            return jsonify({"ok": False, "error": f"No existe la tarea {task_id}."}), 404

        cur.execute(
            "SELECT tr.content, tr.created_at, a.name AS agente, tr.agent_id "
            "FROM task_report tr "
            "JOIN agent a ON a.id = tr.agent_id "
            "WHERE tr.task_id = %s",
            (task_id,),
        )
        reporte = cur.fetchone()

    if not reporte:
        return jsonify({
            "ok": True,
            "task_id": task_id,
            "es_tarea_legacy": tarea["parent_task_id"] is None,
            "tiene_reporte": False,
            "reporte": None,
        })

    reporte["created_at"] = reporte["created_at"].isoformat()

    return jsonify({
        "ok": True,
        "task_id": task_id,
        "es_tarea_legacy": tarea["parent_task_id"] is None,
        "tiene_reporte": True,
        "reporte": reporte,
    })


@tasks_bp.get("/reports")
def list_reports():
    """
    Devuelve todos los reportes de tareas legacy guardados en el sistema.

    Query params opcionales:
    - departamento (str): Filtrar por departamento del agente
    - agent_id (int): Filtrar por agente especifico
    - limit (int): Maximo de reportes a devolver (default 50, max 500)
    """
    departamento = request.args.get("departamento")
    agent_id_filter = request.args.get("agent_id")
    try:
        limit = int(request.args.get("limit", 50))
        limit = max(1, min(limit, 500))
    except (ValueError, TypeError):
        limit = 50

    db = get_db()
    with db.cursor() as cur:
        conditions = []
        params = []

        if departamento:
            conditions.append("d.name = %s")
            params.append(departamento)
        if agent_id_filter:
            conditions.append("tr.agent_id = %s")
            params.append(int(agent_id_filter))

        where_clause = ("WHERE " + " AND ".join(conditions)) if conditions else ""

        cur.execute(
            f"""
            SELECT tr.task_id, t.description AS task_description,
                   tr.agent_id, a.name AS agente,
                   d.name AS agente_departamento,
                   tr.content, tr.created_at
            FROM task_report tr
            JOIN task t ON t.id = tr.task_id
            JOIN agent a ON a.id = tr.agent_id
            LEFT JOIN department d ON d.id = a.department_id
            {where_clause}
            ORDER BY tr.created_at DESC
            LIMIT %s
            """,
            params + [limit],
        )
        reportes = cur.fetchall()

    for rep in reportes:
        if rep.get("created_at"):
            rep["created_at"] = rep["created_at"].isoformat()

    return jsonify({
        "ok": True,
        "total": len(reportes),
        "reportes": reportes,
    })
