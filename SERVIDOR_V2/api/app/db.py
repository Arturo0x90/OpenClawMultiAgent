import pymysql
import pymysql.cursors
from flask import g

from .config import Config


def get_db():
    if "db" not in g:
        g.db = pymysql.connect(
            host=Config.DB_HOST,
            port=Config.DB_PORT,
            user=Config.DB_USER,
            password=Config.DB_PASSWORD,
            database=Config.DB_NAME,
            charset="utf8mb4",
            cursorclass=pymysql.cursors.DictCursor,
        )
    return g.db


def close_db(_):
    db = g.pop("db", None)
    if db:
        db.close()


def agent_exists(cur, agent_id: int) -> dict | None:
    cur.execute("SELECT id, name, description FROM agent WHERE id = %s", (agent_id,))
    return cur.fetchone()


def cascade_reactivate(cur, completed_task_id: int) -> dict | None:
    """
    Tras completar una tarea, sube un nivel: si la tarea tenia tarea padre
    y TODAS las hermanas (subtareas del padre) estan ahora 'done',
    reactiva la tarea padre poniendola en 'pending'.

    Devuelve un dict con info del padre reactivado, o None si no aplica.
    """
    cur.execute("SELECT parent_task_id FROM task WHERE id = %s", (completed_task_id,))
    row = cur.fetchone()
    if not row or not row["parent_task_id"]:
        return None

    parent_id = row["parent_task_id"]

    cur.execute(
        "SELECT COUNT(*) AS pendientes FROM task WHERE parent_task_id = %s AND status != 'done'",
        (parent_id,),
    )
    pendientes = cur.fetchone()["pendientes"]
    if pendientes > 0:
        return None

    cur.execute("UPDATE task SET status = 'pending' WHERE id = %s", (parent_id,))

    cur.execute(
        "SELECT t.id, t.description, t.assignee_agent_id, t.parent_task_id, "
        "a.name AS asignado_nombre "
        "FROM task t "
        "JOIN agent a ON a.id = t.assignee_agent_id "
        "WHERE t.id = %s",
        (parent_id,),
    )
    return cur.fetchone()
