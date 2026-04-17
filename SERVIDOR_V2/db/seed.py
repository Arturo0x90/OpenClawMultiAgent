#!/usr/bin/env python3
"""Genera INSERT IGNORE SQL a partir de agents.yml (ejecutado por start.sh)."""
import sys
import yaml

SEED_PATH = "/init/agents.yml"

try:
    with open(SEED_PATH) as f:
        seed = yaml.safe_load(f) or {}
except FileNotFoundError:
    print("-- agents.yml no encontrado, saltando seed.", file=sys.stderr)
    sys.exit(0)

def esc(s):
    return str(s).replace("'", "\\'")

for dept in seed.get("departamentos", []):
    name = esc(dept)
    print(f"INSERT IGNORE INTO department (name) VALUES ('{name}');")

for agent in seed.get("agentes", []):
    agent_id  = int(agent["id"])
    name      = esc(agent["nombre"])
    desc      = esc(agent.get("descripcion", ""))
    dept_name = esc(agent["departamento"]) if agent.get("departamento") else None

    if dept_name:
        print(
            f"INSERT IGNORE INTO agent (id, name, description, department_id) "
            f"VALUES ({agent_id}, '{name}', '{desc}', "
            f"(SELECT id FROM department WHERE name = '{dept_name}'));"
        )
        # Rellena description/department si el agente existía sin esos datos.
        print(
            f"UPDATE agent SET "
            f"description = IF(description IS NULL OR description = '', '{desc}', description), "
            f"department_id = COALESCE(department_id, (SELECT id FROM department WHERE name = '{dept_name}')) "
            f"WHERE id = {agent_id};"
        )
    else:
        print(
            f"INSERT IGNORE INTO agent (id, name, description) "
            f"VALUES ({agent_id}, '{name}', '{desc}');"
        )
        print(
            f"UPDATE agent SET "
            f"description = IF(description IS NULL OR description = '', '{desc}', description) "
            f"WHERE id = {agent_id};"
        )

for contact in seed.get("contactos", []):
    print(
        f"INSERT IGNORE INTO agent_contact (agent_id, contact_agent_id) "
        f"VALUES ({int(contact['de'])}, {int(contact['a'])});"
    )
