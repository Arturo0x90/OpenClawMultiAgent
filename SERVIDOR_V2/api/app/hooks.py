import logging
import os
import threading

import requests
import yaml

logger = logging.getLogger(__name__)


_agent_map: dict | None = None


def _load_agent_map() -> dict:
    global _agent_map
    if _agent_map is not None:
        return _agent_map

    yml_path = os.path.normpath(
        os.path.join(os.path.dirname(__file__), "..", "agents.yml")
    )
    try:
        with open(yml_path, encoding="utf-8") as f:
            data = yaml.safe_load(f)
        _agent_map = {}
        for agente in data.get("agentes", []):
            db_id = agente.get("id")
            openclaw_id = agente.get("openclaw_id")
            if db_id and openclaw_id:
                _agent_map[int(db_id)] = {
                    "openclaw_id": openclaw_id,
                    "hook_model": agente.get("hook_model"),
                }
    except Exception as exc:
        logger.warning("[hooks] No se pudo cargar agents.yml: %s", exc)
        _agent_map = {}

    return _agent_map


def _topic(text: str, max_len: int = 100) -> str:
    lines = [l.strip() for l in text.split("\n") if l.strip()]
    return (lines[0] if lines else text)[:max_len]


def _preview(text: str, max_len: int = 220) -> str:
    return text[:max_len].rstrip() + ("..." if len(text) > max_len else "")


def _send_hook(openclaw_id: str, hook_model: str | None, session_key: str, message: str, label: str = ""):
    hook_url = os.getenv("OPENCLAW_HOOK_URL", "http://localhost:8080")
    hook_token = os.getenv("OPENCLAW_HOOK_TOKEN", "")

    if not hook_token:
        logger.warning("[hooks] OPENCLAW_HOOK_TOKEN no definido; notificacion omitida (%s)", label)
        return

    payload: dict = {
        "agentId": openclaw_id,
        "message": message,
        "sessionKey": session_key,
        "deliver": False,
    }
    if hook_model:
        payload["model"] = hook_model

    headers = {
        "Authorization": f"Bearer {hook_token}",
        "Content-Type": "application/json",
    }

    try:
        resp = requests.post(
            f"{hook_url}/hooks/agent",
            json=payload,
            headers=headers,
            timeout=10,
        )
        if resp.ok:
            logger.info("[hooks] '%s' notificado — %s (modelo: %s)", openclaw_id, label, hook_model or "default")
        else:
            logger.warning("[hooks] Hook rechazado %d para '%s': %s", resp.status_code, openclaw_id, resp.text[:200])
    except Exception as exc:
        logger.warning("[hooks] Error al notificar a '%s': %s", openclaw_id, exc)


def _thread_new_task(openclaw_id: str, db_id: int, hook_model: str | None, task_id: int, description: str):
    topic = _topic(description)
    desc_p = _preview(description)

    message = (
        f"Nueva tarea asignada a ti (ID #{task_id}, estado: pending).\n\n"
        f"Tema: {topic}\n"
        f"Descripcion: {desc_p}\n\n"
        f"La tarea acaba de crearse, no tiene historial de contexto previo.\n\n"
        f"Accion — obtén tus tareas accionables y procesa esta:\n\n"
        f"```\n"
        f"mcporter call 'agente-api-v2.mis_tareas_pendientes(mi_id: {db_id})'\n"
        f"```\n\n"
        f"Localiza la tarea #{task_id} en la lista y sigue tu procedimiento de activacion por hook."
    )
    _send_hook(openclaw_id, hook_model, f"hook:task-{task_id}", message, label=f"nueva tarea #{task_id}")


def notify_new_task(assignee_db_id: int, task_id: int, description: str, assignee_name: str = ""):
    agent_map = _load_agent_map()
    config = agent_map.get(int(assignee_db_id))
    if not config:
        logger.debug("[hooks] Agente DB id=%d ('%s') sin openclaw_id; skip", assignee_db_id, assignee_name)
        return

    threading.Thread(
        target=_thread_new_task,
        args=(config["openclaw_id"], assignee_db_id, config["hook_model"], task_id, description),
        daemon=True,
    ).start()


def _thread_reactivation(
    openclaw_id: str,
    db_id: int,
    hook_model: str | None,
    parent_task_id: int,
    parent_description: str,
    completed_task_id: int,
    completed_description: str,
    completer_name: str,
    completed_summary: str,
):
    parent_topic = _topic(parent_description)
    parent_desc_p = _preview(parent_description)
    completed_topic = _topic(completed_description)
    summary_p = _preview(completed_summary, max_len=300)

    message = (
        f"Tu tarea ha sido reactivada (ID #{parent_task_id}).\n"
        f"Todas sus subtareas han terminado — puedes retomar el trabajo.\n\n"
        f"Tema de tu tarea: {parent_topic}\n"
        f"Descripcion: {parent_desc_p}\n\n"
        f"--- Ultima subtarea completada ---\n"
        f"ID: #{completed_task_id} — {completed_topic}\n"
        f"Completada por: {completer_name}\n"
        f"Resultado: {summary_p}\n\n"
        f"Accion — obtén tus tareas accionables y retoma esta:\n\n"
        f"```\n"
        f"mcporter call 'agente-api-v2.mis_tareas_pendientes(mi_id: {db_id})'\n"
        f"```\n\n"
        f"Localiza la tarea #{parent_task_id} y sigue tu procedimiento de activacion por hook. "
        f"El campo contexto contiene los resultados de TODAS las subtareas."
    )
    _send_hook(
        openclaw_id, hook_model,
        f"hook:task-{parent_task_id}",
        message,
        label=f"cascade reactivacion tarea #{parent_task_id}",
    )


def notify_task_reactivated(
    parent_assignee_db_id: int,
    parent_task_id: int,
    parent_description: str,
    parent_assignee_name: str,
    completed_task_id: int,
    completed_description: str,
    completer_name: str,
    completed_summary: str,
):
    agent_map = _load_agent_map()
    config = agent_map.get(int(parent_assignee_db_id))
    if not config:
        logger.debug(
            "[hooks] Agente padre DB id=%d ('%s') sin openclaw_id; skip",
            parent_assignee_db_id, parent_assignee_name,
        )
        return

    threading.Thread(
        target=_thread_reactivation,
        args=(
            config["openclaw_id"],
            parent_assignee_db_id,
            config["hook_model"],
            parent_task_id,
            parent_description,
            completed_task_id,
            completed_description,
            completer_name,
            completed_summary,
        ),
        daemon=True,
    ).start()
