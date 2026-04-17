import pymysql
from flask import Blueprint, jsonify, request

from ..db import agent_exists, get_db

agents_bp = Blueprint("agents", __name__)


@agents_bp.get("/agents")
def list_agents():
    db = get_db()
    with db.cursor() as cur:
        cur.execute(
            "SELECT a.id, a.name, a.description, d.name AS departamento "
            "FROM agent a "
            "LEFT JOIN department d ON d.id = a.department_id "
            "ORDER BY a.id ASC"
        )
        agentes = cur.fetchall()

    return jsonify({
        "ok": True,
        "total": len(agentes),
        "agentes": agentes,
    })


@agents_bp.get("/agent/<int:agent_id>")
def get_agent(agent_id):
    db = get_db()
    with db.cursor() as cur:
        cur.execute(
            "SELECT a.id, a.name, a.description, d.name AS departamento "
            "FROM agent a "
            "LEFT JOIN department d ON d.id = a.department_id "
            "WHERE a.id = %s",
            (agent_id,),
        )
        agente = cur.fetchone()
        if not agente:
            return jsonify({
                "ok": False,
                "error": f"No existe ningun agente con id {agent_id}.",
            }), 404

        cur.execute(
            "SELECT COUNT(*) AS total_tareas, "
            "SUM(CASE WHEN status != 'done' THEN 1 ELSE 0 END) AS tareas_activas "
            "FROM task WHERE assignee_agent_id = %s",
            (agent_id,),
        )
        stats = cur.fetchone()
        cur.execute(
            "SELECT COUNT(*) AS total_contactos FROM agent_contact WHERE agent_id = %s",
            (agent_id,),
        )
        stats_contactos = cur.fetchone()

    return jsonify({
        "ok": True,
        "agente": agente,
        "estadisticas": {
            "total_tareas": stats["total_tareas"] or 0,
            "tareas_activas": stats["tareas_activas"] or 0,
            "total_contactos": stats_contactos["total_contactos"],
        },
    })


@agents_bp.post("/agents")
def create_agent():
    """
    Crea un nuevo agente.

    Body:
    - name (str, required): Nombre unico del agente
    - description (str, optional): Descripcion de su rol y especialidad
    - departamento (str, optional): Nombre del departamento al que pertenece
    - id (int, optional): Forzar un ID especifico
    """
    data = request.get_json()
    if not data:
        return jsonify({
            "ok": False,
            "error": "Cuerpo vacio. Se requiere JSON con al menos 'name'.",
        }), 400

    name = (data.get("name") or "").strip()
    if not name:
        return jsonify({
            "ok": False,
            "error": "Falta el campo obligatorio 'name'. Indica el nombre del agente.",
        }), 400

    description = (data.get("description") or "").strip()
    departamento = (data.get("departamento") or "").strip() or None
    forced_id = data.get("id")
    if forced_id is not None:
        try:
            forced_id = int(forced_id)
        except (ValueError, TypeError):
            return jsonify({
                "ok": False,
                "error": "El campo 'id' debe ser un numero entero.",
            }), 400

    db = get_db()
    with db.cursor() as cur:
        department_id = None
        if departamento:
            cur.execute("SELECT id FROM department WHERE name = %s", (departamento,))
            dept = cur.fetchone()
            if dept:
                department_id = dept["id"]
            else:
                cur.execute("INSERT INTO department (name) VALUES (%s)", (departamento,))
                department_id = cur.lastrowid

        try:
            if forced_id:
                cur.execute(
                    "INSERT INTO agent (id, name, description, department_id) VALUES (%s, %s, %s, %s)",
                    (forced_id, name, description, department_id),
                )
            else:
                cur.execute(
                    "INSERT INTO agent (name, description, department_id) VALUES (%s, %s, %s)",
                    (name, description, department_id),
                )
            new_id = cur.lastrowid
            db.commit()
        except pymysql.IntegrityError as e:
            return jsonify({
                "ok": False,
                "error": f"Ya existe un agente con ese nombre o id. Elige un nombre o id diferente.",
                "detalle": str(e),
            }), 409

    return jsonify({
        "ok": True,
        "mensaje": f"Agente '{name}' creado con id {new_id}.",
        "agente": {"id": new_id, "name": name, "description": description, "departamento": departamento},
    }), 201


@agents_bp.delete("/agent/<int:agent_id>")
def delete_agent(agent_id):
    db = get_db()
    with db.cursor() as cur:
        agente = agent_exists(cur, agent_id)
        if not agente:
            return jsonify({
                "ok": False,
                "error": f"No existe ningun agente con id {agent_id}.",
            }), 404

        cur.execute(
            "SELECT COUNT(*) AS total FROM task WHERE assignee_agent_id = %s AND status != 'done'",
            (agent_id,),
        )
        tareas_activas = cur.fetchone()["total"]

        cur.execute("DELETE FROM agent WHERE id = %s", (agent_id,))
        db.commit()

    return jsonify({
        "ok": True,
        "mensaje": (
            f"Agente '{agente['name']}' (id {agent_id}) eliminado correctamente. "
            f"Se han eliminado en cascada sus contactos y tareas asignadas "
            f"({tareas_activas} tarea(s) activa(s) eliminada(s))."
        ),
        "agente_eliminado": agent_id,
        "tareas_activas_eliminadas": tareas_activas,
    })


@agents_bp.get("/agent/<int:agent_id>/contacts")
def list_contacts(agent_id):
    db = get_db()
    with db.cursor() as cur:
        agente = agent_exists(cur, agent_id)
        if not agente:
            return jsonify({
                "ok": False,
                "error": f"El agente con id {agent_id} no existe.",
            }), 404

        cur.execute(
            "SELECT a.id, a.name, a.description "
            "FROM agent_contact ac "
            "JOIN agent a ON a.id = ac.contact_agent_id "
            "WHERE ac.agent_id = %s "
            "ORDER BY a.name ASC",
            (agent_id,),
        )
        contactos = cur.fetchall()

    if not contactos:
        return jsonify({
            "ok": True,
            "agente_id": agent_id,
            "agente": agente["name"],
            "puede_delegar": False,
            "mensaje": (
                f"'{agente['name']}' no tiene contactos registrados. "
                f"No puede asignar tareas a otros agentes. "
                f"Agrega contactos con POST /agent/{agent_id}/contact."
            ),
            "contactos": [],
        })

    return jsonify({
        "ok": True,
        "agente_id": agent_id,
        "agente": agente["name"],
        "puede_delegar": True,
        "mensaje": (
            f"'{agente['name']}' tiene {len(contactos)} agente(s) en su lista de contactos. "
            f"Solo puede delegar tareas a estos agentes."
        ),
        "contactos": contactos,
    })


@agents_bp.post("/agent/<int:agent_id>/contact")
def add_contact(agent_id):
    """
    Agrega un agente a la lista de contactos autorizados.
    Tras esto, agent_id podra asignar tareas a contact_agent_id.

    Body:
    - contact_agent_id (int, required): ID del agente a agregar
    """
    data = request.get_json()
    if not data:
        return jsonify({
            "ok": False,
            "error": "Cuerpo vacio. Se requiere JSON con 'contact_agent_id'.",
        }), 400

    contact_id = data.get("contact_agent_id")
    if not contact_id:
        return jsonify({
            "ok": False,
            "error": "Falta el campo 'contact_agent_id'. Indica el ID del agente a agregar.",
        }), 400

    if int(contact_id) == agent_id:
        return jsonify({
            "ok": False,
            "error": "Un agente no puede agregarse a si mismo como contacto.",
        }), 400

    db = get_db()
    with db.cursor() as cur:
        agente = agent_exists(cur, agent_id)
        if not agente:
            return jsonify({
                "ok": False,
                "error": f"El agente origen con id {agent_id} no existe.",
            }), 404

        contacto = agent_exists(cur, contact_id)
        if not contacto:
            return jsonify({
                "ok": False,
                "error": f"El agente con id {contact_id} no existe. No puedes agregarlo como contacto.",
            }), 404

        try:
            cur.execute(
                "INSERT INTO agent_contact (agent_id, contact_agent_id) VALUES (%s, %s)",
                (agent_id, contact_id),
            )
            db.commit()
        except pymysql.IntegrityError:
            return jsonify({
                "ok": False,
                "error": (
                    f"'{contacto['name']}' (id {contact_id}) ya esta en la lista de contactos "
                    f"de '{agente['name']}'. No se puede duplicar."
                ),
            }), 409

    return jsonify({
        "ok": True,
        "mensaje": (
            f"Contacto agregado correctamente. '{agente['name']}' ahora puede "
            f"delegar tareas a '{contacto['name']}'."
        ),
        "agente": agente["name"],
        "contacto_agregado": {
            "id": contacto["id"],
            "name": contacto["name"],
            "description": contacto["description"],
        },
    }), 201


@agents_bp.delete("/agent/<int:agent_id>/contact/<int:contact_id>")
def remove_contact(agent_id, contact_id):
    db = get_db()
    with db.cursor() as cur:
        agente = agent_exists(cur, agent_id)
        if not agente:
            return jsonify({
                "ok": False,
                "error": f"El agente con id {agent_id} no existe.",
            }), 404

        contacto = agent_exists(cur, contact_id)
        if not contacto:
            return jsonify({
                "ok": False,
                "error": f"El agente con id {contact_id} no existe.",
            }), 404

        cur.execute(
            "SELECT 1 FROM agent_contact WHERE agent_id = %s AND contact_agent_id = %s",
            (agent_id, contact_id),
        )
        if not cur.fetchone():
            return jsonify({
                "ok": False,
                "error": (
                    f"'{contacto['name']}' no esta en la lista de contactos de '{agente['name']}'. "
                    f"No hay nada que eliminar."
                ),
            }), 404

        cur.execute(
            "DELETE FROM agent_contact WHERE agent_id = %s AND contact_agent_id = %s",
            (agent_id, contact_id),
        )
        db.commit()

    return jsonify({
        "ok": True,
        "mensaje": (
            f"Contacto eliminado. '{agente['name']}' ya NO puede delegar nuevas tareas "
            f"a '{contacto['name']}'. Las tareas existentes no se ven afectadas."
        ),
    })


@agents_bp.get("/agent/<int:agent_id>/tasks/history")
def get_agent_task_history(agent_id):
    """
    Devuelve las ultimas N tareas (de cualquier estado) asignadas a un agente.
    Usado por el panel para mostrar el Mapa de Tareas del agente.

    Query params opcionales:
    - limit (int): Maximo a devolver (default 20, max 100)
    - status (str): Filtrar por estado: pending, in_progress, done
    """
    try:
        limit = int(request.args.get("limit", 20))
        limit = max(1, min(limit, 100))
    except (ValueError, TypeError):
        limit = 20

    status_filter = request.args.get("status")

    db = get_db()
    with db.cursor() as cur:
        cur.execute(
            "SELECT a.id, a.name, d.name AS departamento "
            "FROM agent a LEFT JOIN department d ON d.id = a.department_id "
            "WHERE a.id = %s",
            (agent_id,),
        )
        agente = cur.fetchone()
        if not agente:
            return jsonify({
                "ok": False,
                "error": f"El agente con id {agent_id} no existe.",
            }), 404

        status_cond = "AND t.status = %s" if status_filter else ""
        params = [agent_id]
        if status_filter:
            params.append(status_filter)
        params.append(limit)

        cur.execute(
            f"""
            SELECT t.id, t.description, t.status,
                   t.creator_agent_id,
                   ac.name AS creador_nombre,
                   dc.name AS creador_departamento,
                   t.parent_task_id,
                   t.created_at, t.completed_at
            FROM task t
            LEFT JOIN agent      ac ON ac.id = t.creator_agent_id
            LEFT JOIN department dc ON dc.id = ac.department_id
            WHERE t.assignee_agent_id = %s
              {status_cond}
            ORDER BY t.created_at DESC
            LIMIT %s
            """,
            params,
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
        "agente_id": agent_id,
        "agente": agente["name"],
        "agente_departamento": agente["departamento"],
        "total": len(tareas),
        "tareas": tareas,
    })


@agents_bp.get("/agent/<int:agent_id>/tasks/pending")
def get_pending_tasks(agent_id):
    """
    Devuelve las tareas ACCIONABLES del agente: tareas que puede ejecutar AHORA.

    Una tarea es accionable cuando:
    1. Esta asignada a este agente
    2. NO esta completada (status != 'done')
    3. NO tiene subtareas sin terminar (todas sus subtareas estan 'done' o no tiene ninguna)

    La respuesta incluye contexto e informacion adjunta para que el agente
    pueda actuar directamente sin llamadas adicionales.

    Query params opcionales:
    - tipo: 'raiz' (solo tareas sin padre) | 'subtarea' (solo subtareas) | omitir para todas
    """
    tipo_filtro = request.args.get("tipo")

    db = get_db()
    with db.cursor() as cur:
        agente = agent_exists(cur, agent_id)
        if not agente:
            return jsonify({
                "ok": False,
                "error": f"El agente con id {agent_id} no existe.",
            }), 404

        filtro_tipo_sql = ""
        if tipo_filtro == "raiz":
            filtro_tipo_sql = "AND t.parent_task_id IS NULL"
        elif tipo_filtro == "subtarea":
            filtro_tipo_sql = "AND t.parent_task_id IS NOT NULL"

        cur.execute(
            f"""
            SELECT t.id, t.description, t.status,
                   t.creator_agent_id, t.parent_task_id, t.context_id,
                   t.created_at,
                   i.content AS info_content, i.content_type AS info_type
            FROM task t
            LEFT JOIN information i ON i.task_id = t.id
            WHERE t.assignee_agent_id = %s
              AND t.status != 'done'
              {filtro_tipo_sql}
              AND (
                SELECT COUNT(*) FROM task sub
                WHERE sub.parent_task_id = t.id AND sub.status != 'done'
              ) = 0
            ORDER BY (t.parent_task_id IS NULL) DESC, t.created_at ASC
            """,
            (agent_id,),
        )
        tareas = cur.fetchall()

        for t in tareas:
            if t.get("created_at"):
                t["created_at"] = t["created_at"].isoformat()

            t["es_subtarea"] = t["parent_task_id"] is not None
            t["es_tarea_raiz"] = t["parent_task_id"] is None

            if t["creator_agent_id"]:
                creador = agent_exists(cur, t["creator_agent_id"])
                t["creador_nombre"] = creador["name"] if creador else "desconocido"
            else:
                t["creador_nombre"] = "desconocido"

            if t["parent_task_id"]:
                cur.execute(
                    "SELECT t.id, t.description, t.status, t.assignee_agent_id, "
                    "a.name AS asignado_nombre "
                    "FROM task t "
                    "JOIN agent a ON a.id = t.assignee_agent_id "
                    "WHERE t.id = %s",
                    (t["parent_task_id"],),
                )
                padre = cur.fetchone()
                if padre:
                    t["tarea_padre"] = {
                        "id": padre["id"],
                        "descripcion_resumen": padre["description"][:300],
                        "status": padre["status"],
                        "asignada_a": padre["asignado_nombre"],
                    }
                    t["instruccion"] = (
                        f"Subtarea de la tarea padre #{padre['id']} "
                        f"(asignada a '{padre['asignado_nombre']}'). "
                        f"Cuando completes esta subtarea, la tarea padre volvera a estar disponible "
                        f"para '{padre['asignado_nombre']}'."
                    )
                else:
                    t["tarea_padre"] = None
                    t["instruccion"] = "ACCION REQUERIDA: Completa esta tarea."
            else:
                t["tarea_padre"] = None
                t["instruccion"] = "ACCION REQUERIDA: Completa esta tarea raiz."

            if t.get("context_id"):
                cur.execute(
                    """
                    SELECT ce.agent_id, a.name AS agente, ce.content, ce.created_at
                    FROM context_entry ce
                    JOIN agent a ON a.id = ce.agent_id
                    WHERE ce.context_id = %s
                    ORDER BY ce.created_at DESC
                    LIMIT 10
                    """,
                    (t["context_id"],),
                )
                entradas = cur.fetchall()
                for e in entradas:
                    if e.get("created_at"):
                        e["created_at"] = e["created_at"].isoformat()
                t["contexto"] = list(reversed(entradas))
                t["contexto_num_entradas"] = len(entradas)
            else:
                t["contexto"] = []
                t["contexto_num_entradas"] = 0

            cur.execute(
                "SELECT COUNT(*) AS total FROM task WHERE parent_task_id = %s",
                (t["id"],),
            )
            t["subtareas_historico_total"] = cur.fetchone()["total"]

    if not tareas:
        with db.cursor() as cur:
            cur.execute(
                """
                SELECT COUNT(*) AS bloqueadas
                FROM task t
                WHERE t.assignee_agent_id = %s
                  AND t.status != 'done'
                  AND (
                    SELECT COUNT(*) FROM task sub
                    WHERE sub.parent_task_id = t.id AND sub.status != 'done'
                  ) > 0
                """,
                (agent_id,),
            )
            bloqueadas = cur.fetchone()["bloqueadas"]

        msg = f"'{agente['name']}' no tiene tareas accionables en este momento."
        if bloqueadas > 0:
            msg += (
                f" Tiene {bloqueadas} tarea(s) bloqueadas esperando que sus subtareas se completen. "
                f"Esas subtareas deben ser completadas por los agentes asignados antes de que puedas continuar."
            )

        return jsonify({
            "ok": True,
            "agente_id": agent_id,
            "agente": agente["name"],
            "total_accionables": 0,
            "tareas_bloqueadas_por_subtareas": bloqueadas if not tareas else 0,
            "mensaje": msg,
            "tareas": [],
        })

    return jsonify({
        "ok": True,
        "agente_id": agent_id,
        "agente": agente["name"],
        "total_accionables": len(tareas),
        "mensaje": (
            f"'{agente['name']}' tiene {len(tareas)} tarea(s) listas para ejecutar. "
            f"Usa POST /task/<id>/complete para marcarlas como completadas."
        ),
        "tareas": tareas,
    })
