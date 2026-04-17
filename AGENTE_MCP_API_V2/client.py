import requests


class AgentAPIClient:
    def __init__(self, base_url: str = "http://localhost:5001"):
        self.base_url = base_url.rstrip("/")

    def _get(self, path: str) -> dict | list:
        r = requests.get(f"{self.base_url}{path}")
        return r.json()

    def _post(self, path: str, body: dict) -> dict:
        r = requests.post(f"{self.base_url}{path}", json=body)
        return r.json()

    def _delete(self, path: str) -> dict:
        r = requests.delete(f"{self.base_url}{path}")
        return r.json()

    def get_contacts(self, agent_id: int) -> dict:
        return self._get(f"/agent/{agent_id}/contacts")

    def add_contact(self, agent_id: int, contact_agent_id: int) -> dict:
        return self._post(f"/agent/{agent_id}/contact", {"contact_agent_id": contact_agent_id})

    def get_pending_tasks(self, agent_id: int, tipo: str = "") -> dict:
        """Devuelve solo las tareas ACCIONABLES del agente (no done, sin subtareas bloqueantes)."""
        url = f"/agent/{agent_id}/tasks/pending"
        if tipo:
            url += f"?tipo={tipo}"
        return self._get(url)

    def create_task(
        self,
        creator_agent_id: int,
        assignee_agent_id: int,
        description: str,
        parent_task_id: int | None = None,
        initial_context: str | None = None,
        info_content: str | None = None,
        info_type: str = "text",
    ) -> dict:
        body: dict = {
            "creator_agent_id": creator_agent_id,
            "assignee_agent_id": assignee_agent_id,
            "description": description,
        }
        if parent_task_id is not None:
            body["parent_task_id"] = parent_task_id
        if initial_context:
            body["initial_context"] = initial_context
        if info_content:
            body["info_content"] = info_content
            body["info_type"] = info_type
        return self._post("/tasks", body)

    def get_task(self, task_id: int) -> dict:
        return self._get(f"/task/{task_id}")

    def start_task(self, task_id: int, agent_id: int) -> dict:
        return self._post(f"/task/{task_id}/start", {"agent_id": agent_id})

    def complete_task(
        self,
        task_id: int,
        agent_id: int,
        context: str,
        info_content: str | None = None,
        info_type: str = "text",
    ) -> dict:
        body: dict = {
            "agent_id": agent_id,
            "context": context,
        }
        if info_content:
            body["info_content"] = info_content
            body["info_type"] = info_type
        return self._post(f"/task/{task_id}/complete", body)

    def get_subtasks(self, task_id: int) -> dict:
        return self._get(f"/task/{task_id}/subtasks")

    def delete_task(self, task_id: int) -> dict:
        return self._delete(f"/task/{task_id}")

    def write_context(self, task_id: int, agent_id: int, content: str) -> dict:
        return self._post(f"/task/{task_id}/context", {"agent_id": agent_id, "content": content})

    def get_context(self, task_id: int) -> dict:
        return self._get(f"/task/{task_id}/context")

    def write_report(self, task_id: int, agent_id: int, content: str) -> dict:
        return self._post(f"/task/{task_id}/report", {"agent_id": agent_id, "content": content})

    def get_report(self, task_id: int) -> dict | list:
        return self._get(f"/task/{task_id}/report")
