# Plantilla Multi-Agente OpenClaw

> Plantilla autohospedable para orquestar agentes autónomos **no deterministas** con [OpenClaw](https://openclaw.ai), una API Flask/MariaDB y un panel web de control con estética CRT.

> ⚠️ **Proyecto experimental.** No está pensado para producción. Es una plantilla para crear agentes autónomos por ahora, sera un paquete en un futuro o tendra instalador pero por ahora esta "en pañales". 

---

## Introducción

Este repo nació como un experimento para ver hasta dónde podía llevar la idea de **agentes autónomos que se delegan tareas entre sí** sin supervisión humana constante (todo esto antes de que siquiera existiera paperclip). La intención a largo plazo es empaquetarlo (instalador, paquete reutilizable, distribución limpia…), pero hoy es una plantilla. Funciona, pero "está en pañales": es un esqueleto sobre el que construir. Eso es lo bonito, doy una infraestructura base, que ha costado muchisimo hacer, y ahora queda mejorarla, por eso hay tanta documentacion generada, para que cualquiera pueda entenderla y mejorarla.

Porfavor, si vas a modificar, usar el proyecto, o tienes algun problema, me encantaria saberlo, puedes contactarme en amelgarejo0@alu.ucam.edu

### La razón de ser

Multi-agente con delegación ya existe. Lo que intento mostrar aquí son **tres ideas que, combinadas, hacen que este proyecto tenga sentido propio**:

1. **Gestión de tareas multi-agente con delegación real.** La base del sistema: los agentes se crean tareas entre ellos, delegan subtareas y se bloquean esperando resultados antes de poder continuar. 

2. **"Departamentos" como contenedores Docker aislados que comparten un mismo servidor.** Cada departamento (coordinación, análisis, lo que sea) puede vivir en **su propio contenedor con su propio OpenClaw**, sus propios modelos y sus propios agentes — pero todos se conectan al mismo servidor central (API Flask + MariaDB). Operativamente se comportan como un único sistema: comparten grafo de contactos, tareas, contexto y reportes. Técnicamente están aislados: cada departamento puede tener un stack distinto (otro proveedor de modelos, otro idioma, otras reglas) sin pisar al resto. Organizativamente limpio, operativamente escalable.

3. **Conversación compartida multi-agente con memoria persistida.** *Esta es la pieza diferencial del software.* Cuando una tarea se descompone en subtareas que implican a cinco agentes distintos, **todos participan en el mismo hilo conversacional** — no es un pipeline ciego de "A pasa un mensaje a B, B a C". Es una **conversación real multiparticipante**, con contexto accesible a todos los que entran en la cadena, guardada en MariaDB y heredada por cada rama de subtareas. Cualquier agente que se sume a esa cadena lee lo que los anteriores pensaron, decidieron y produjeron. Es memoria común, no copias de mensajes que se pasan y se pierden.

Si tienes que quedarte con una sola idea de este repo, es la tercera: **una conversación persistida compartida por toda una cadena de agentes junto a la escalabilidad que ofrecen los departamentos**

### Por qué hay tanta documentación "generada"

Cuando arranqué el proyecto la documentación oficial de OpenClaw era escasa — apenas cubría los casos más básicos y el `openclaw.json` aceptaba bloques que no aparecían en ningún sitio. Para avanzar no me quedó otra que **bajar al nivel del código fuente**: las decenas de ficheros TypeScript (`.d.ts`) y los schemas Zod que definen exactamente qué acepta la configuración.

No los leí solo: me apoyé fuertemente en **Claude** para ir extrayendo tipos, validaciones y casos de uso de esos archivos, uno a uno. El resultado de aquella arqueología vive en [`DOCS-GENERADOS/OPENCLAW_DECOMPILADO/`](./DOCS-GENERADOS/OPENCLAW_DECOMPILADO) y en las notas que hay junto a ella.

Semanas después OpenClaw publicó una documentación oficial mucho más completa y buena parte de ese trabajo dejó de hacer falta. Aun así **lo dejo en el repo**: sigue siendo útil para ver el esquema exacto (tipos literales, uniones, opcionales, defaults) y como registro de cómo se hizo el proyecto.

### Por qué MCPORTER y no un plugin nativo de OpenClaw

Probé primero varios caminos para exponer servidores MCP a los agentes usando los plugins / integraciones del propio OpenClaw. Me chocaba contra cosas raras: configuraciones que parecían válidas y silenciosamente no se cargaban, incompatibilidades con versiones, o wrappers que añadían capas innecesarias.

[`mcporter`](https://www.npmjs.com/package/mcporter) resultó ser el encaje más limpio:

- Invoca servidores MCP desde TypeScript de forma **directa**, sin el peso de un plugin intermedio.
- Conecta el servidor Python (`mcp_server.py`, `FastMCP`) con OpenClaw vía `mcporter call 'nombre.tool(args)'`, que es exactamente la sintaxis que los agentes escriben en sus prompts.
- La configuración se reduce a un único fichero (`config/mcporter.json`) y una variable de entorno (`MCPORTER_CONFIG`).

Por eso aparece instalado globalmente en el `Dockerfile` junto al propio `openclaw`.

### Cómo funciona, en corto

El circuito completo, contado como lo recorre un agente:

1. **El agente se despierta** (heartbeat cada 30 min o un hook entrante de una tarea que se acaba de crear) y lee su `HEARTBEAT.md` y su `SKILL.md`. La skill es el "manual" que tiene delante: le dice qué herramientas tiene disponibles, qué puede hacer con cada una y qué reglas seguir para **crear, leer y borrar tareas** (cuándo delegar, cuándo escribir contexto, cuándo considerar una tarea terminada…).
2. **Invoca una tool MCP** con `mcporter call 'agente-api-v2.xxx(...)'`. Esas tools no son genéricas: están **escritas a medida** en `mcp_server.py` para este sistema concreto.
3. **La tool llama por HTTP a la API Flask** de `SERVIDOR_V2`. Ahí se resuelve todo: persistencia en la base de datos de MariaDB (no me gusta mysql, prefiero directamente MariaDB), validación de permisos (¿el agente está en tus contactos?, ¿puedes completar si tienes subtareas abiertas?), cascade de reactivación de tareas padre cuando sus hijas terminan, y las notificaciones hacia OpenClaw cuando toca despertar a otro agente.
4. **La API devuelve el resultado** al agente, que lo lee y decide el siguiente paso: completar, delegar otra subtarea, escribir contexto, o esperar al próximo heartbeat. (lo hace a traves de mcporter osea sus herramientas disponibles)
5. **El panel web consume la misma API** (obviamente) pero con mucho más alcance. No sólo crea tareas: permite editar agentes, gestionar el grafo de contactos, inspeccionar el contexto completo de cualquier cadena, leer reportes finales, filtrar tareas por departamento / estado / búsqueda y monitorizar el sistema en vivo ("Live Floor"). Todo lo que la API expone, el panel puede tocarlo.

En otras palabras: **la API Flask es la fuente de verdad única**. Agentes y humanos operan sobre el mismo estado, sólo que por canales distintos (mcporter vs navegador).

---

## Visión general

Dos servicios Docker independientes que se comunican por una red Docker compartida (`agentes-net`):

| Servicio | Rol | Contenedor |
|---|---|---|
| `AGENTE_MCP_API_V2/` | Runtime de agentes (OpenClaw + servidor MCP en Python) | `agente-multi-v2` |
| `SERVIDOR_V2/` | Orquestador: Flask API + MariaDB + panel web (nginx) | `agentes-api-v2`, `agentes-db-v2`, `agentes-web-v2` |

Cada agente es una **carpeta de identidad** (`SOUL.md`, `GOALS.md`, `RULES.md`, `CONTEXT.md`, `MEMORY.md`, `HEARTBEAT.md`) que vive dentro del contenedor de OpenClaw. Los agentes sólo se comunican entre sí creándose tareas: no hay llamadas directas. Cada tarea tiene:

- **`description`** — instrucciones
- **Información adjunta** (tabla `information`) — payload opcional
- **Contexto compartido** (tablas `context` + `context_entry`) — log colaborativo **heredado por toda la cadena de subtareas**

Cuando un agente delega una subtarea, su tarea padre queda bloqueada hasta que **todas** las subtareas estén en `done`. En ese momento la API hace `cascade_reactivate` del padre y dispara un hook HTTP asíncrono hacia OpenClaw.


## Requisitos previos

- Docker Compose v2
- Dos o más **bots de Telegram**, esto no es indispensable, pero se pueden crear y configurar vía [@BotFather](https://t.me/BotFather) + openclaw.json
- **Clave de API** de un proveedor de modelos soportado por OpenClaw (por defecto [Google Generative AI](https://aistudio.google.com/apikey)). Para cambiar de proveedor, edita `agents.defaults.model` y `models.providers` en `AGENTE_MCP_API_V2/openclaw.json`.
- Tu **Telegram user ID** (para las allowlists de `openclaw.json`) si vas a usar como canal telegram.

---

## Estructura del repo

```
Plantilla-Agentes-Docker/
├── AGENTE_MCP_API_V2/                 # Runtime de agentes
│   ├── Dockerfile                     # node:22-slim + openclaw + python3/mcp + mcporter
│   ├── docker-compose.yml             # Se une a agentes-net (red externa)
│   ├── openclaw.json                  # Configuración OpenClaw (JSONC con comentarios)
│   ├── mcp_server.py                  # 13 herramientas MCP expuestas a los agentes
│   ├── client.py                      # Cliente HTTP contra la API Flask
│   ├── config/mcporter.json           # Declara el servidor MCP para mcporter
│   ├── skills/agente-api-v2/SKILL.md  # Skill visible para todos los agentes
│   ├── <alfa|beta|...>/               # Un directorio por agente
│   │   └── SOUL.md, GOALS.md, RULES.md, CONTEXT.md, MEMORY.md, HEARTBEAT.md
│   └── .env.example
├── SERVIDOR_V2/                       # Orquestador
│   ├── docker-compose.yml             # db + api + web (crea agentes-net)
│   ├── agents.yml                     # Mapping DB-id ↔ openclaw_id ↔ modelo de hook
│   ├── db/                            # MariaDB 11
│   │   ├── Dockerfile                 # mariadb:11 + start.sh + seed
│   │   ├── schema.sql                 # CREATE TABLE IF NOT EXISTS (idempotente)
│   │   ├── seed.py                    # Genera INSERT IGNORE desde agents.yml
│   │   └── start.sh                   # Entrypoint: espera, aplica schema y seed
│   ├── api/                           # Flask + pymysql + pyyaml
│   │   ├── run.py
│   │   └── app/
│   │       ├── routes/{agents.py, tasks.py}
│   │       ├── hooks.py               # notify_new_task + notify_task_reactivated
│   │       ├── db.py                  # get_db(), cascade_reactivate()
│   │       └── config.py
│   ├── web/                           # nginx:alpine (proxy /api/* + SPA)
│   ├── WEB_AGENTES/                   # Panel web (HTML + CSS + JS vanilla)
│   ├── ENDPOINTS.md                   # Referencia completa de la API
│   ├── ENDPOINTS-V2.md                # Endpoints añadidos para el panel
│   ├── CAMBIOS_BBDD.md                # Histórico de cambios de schema
│   └── .env.example
├── DOCS-GENERADOS/                    # Documentación técnica
│   ├── COMO_HABLAR_A_AGENTES.md
│   ├── MCP_adapter.md
│   ├── guia_control_contexto.md
│   ├── referencia_configuracion.md
│   ├── API/documentacion_api.md
│   ├── DOCS-V1/                       # Docs de la primera iteración (histórico)
│   └── OPENCLAW_DECOMPILADO/          # Tipos TS decompilados de OpenClaw (MIT)
├── GUIA_USO.md                        # Guía paso a paso para dar de alta agentes
├── LICENSE                            # MIT
├── README.md                          # Este archivo
└── .gitignore
```

---

## Puesta en marcha

Para **configurar el proyecto**, consulta [`GUIA_USO.md`](./GUIA_USO.md).

```bash
# 1. Clonar
git clone https://github.com/Arturo0x90/OpenclawMultiAgente.git
cd Plantilla-Agentes-Docker

# 2. Preparar variables de entorno
cp SERVIDOR_V2/.env.example         SERVIDOR_V2/.env
cp AGENTE_MCP_API_V2/.env.example   AGENTE_MCP_API_V2/.env
# Edita ambos .env. IMPORTANTE: HOOKS_TOKEN (agente) == OPENCLAW_HOOK_TOKEN (servidor).
```



```bash
# 3. Levantar el servidor PRIMERO (crea la red agentes-net)
cd SERVIDOR_V2
docker compose up -d --build

# 4. Levantar el runtime de agentes
cd AGENTE_MCP_API_V2
docker compose up -d --build

# 5. Abrir el panel
#    http://localhost:8080 
```

---

## Comunicación entre contenedores

El único contenedor que **expone puerto al host** es el `web` (nginx) de `SERVIDOR_V2` — publica `${WEB_PORT:-8080}:80`, que sirve el panel y el proxy `/api/*`. **Todo lo demás vive en la red interna** `agentes-net`:

- `db` (MariaDB) — sin puertos publicados.
- `api` (Flask) — sin puertos publicados; sólo alcanzable como `agentes-api-v2:5000` desde la red interna, o desde fuera vía el proxy nginx en `/api/`.
- `agentes` (OpenClaw + MCP server) — sin puertos publicados; se une a `agentes-net` como externa.

No obstante **Recuerdo que NO EXISTE autenticacion ahora mismo**, por lo que cualquiera que tenga acceso a la red de tu ordenador con la configuracion actual podria acceder a la API.

Las dos direcciones de comunicación viajan por esa red Docker:
---

## Referencia rápida de la API

Documentación completa:

- [`SERVIDOR_V2/ENDPOINTS.md`](./SERVIDOR_V2/ENDPOINTS.md) — referencia histórica de todos los endpoints en versiones anteriores.
- [`SERVIDOR_V2/ENDPOINTS-V2.md`](./SERVIDOR_V2/ENDPOINTS-V2.md) — adiciones recientes (`GET /tasks`, `GET /agent/<id>/tasks/history`).
- [`SERVIDOR_V2/CAMBIOS_BBDD.md`](./SERVIDOR_V2/CAMBIOS_BBDD.md) — cambios del schema.

| Método | Ruta | Propósito |
|---|---|---|
| `GET` | `/agents` | Lista todos los agentes |
| `GET` | `/agent/<id>` | Detalle de un agente |
| `GET` | `/agent/<id>/contacts` | Contactos a los que puede delegar |
| `POST` | `/agent/<id>/contact` | Añadir contacto |
| `GET` | `/agent/<id>/tasks/pending` | Tareas accionables (no done y sin subtareas bloqueantes) |
| `GET` | `/tasks` | Listado global con filtros |
| `GET` | `/task/<id>` | Detalle de una tarea |
| `GET` | `/task/<id>/subtasks` | Subtareas directas |
| `GET` | `/task/<id>/context` | Historial completo del contexto compartido |
| `POST` | `/tasks` | Crear tarea (con `parent_task_id` opcional) |
| `POST` | `/task/<id>/start` | Transición `pending` → `in_progress` |
| `POST` | `/task/<id>/complete` | Transición → `done` (dispara cascade y hooks) |
| `DELETE` | `/task/<id>` | Borrado en cascada |
| `POST` | `/task/<id>/context` | Añadir entrada al contexto |
| `GET/POST` | `/task/<id>/report` | Reporte final de tareas legacy |

---

## Documentación adicional

| Documento | Contenido |
|---|---|
| [`GUIA_USO.md`](./GUIA_USO.md) | Alta de agentes paso a paso (`openclaw.json` + `agents.yml` + `Dockerfile`) y tabla de variables de entorno |
| [`DOCS-GENERADOS/COMO_HABLAR_A_AGENTES.md`](./DOCS-GENERADOS/COMO_HABLAR_A_AGENTES.md) | Prácticas para redactar tareas y prompts efectivos |
| [`DOCS-GENERADOS/MCP_adapter.md`](./DOCS-GENERADOS/MCP_adapter.md) | Cómo el servidor MCP traduce tools a HTTP |
| [`DOCS-GENERADOS/guia_control_contexto.md`](./DOCS-GENERADOS/guia_control_contexto.md) | Uso del contexto compartido entre tareas |
| [`DOCS-GENERADOS/referencia_configuracion.md`](./DOCS-GENERADOS/referencia_configuracion.md) | Referencia del `openclaw.json` |
| [`DOCS-GENERADOS/API/documentacion_api.md`](./DOCS-GENERADOS/API/documentacion_api.md) | Referencia narrada de la API |
| [`DOCS-GENERADOS/DOCS-V1/`](./DOCS-GENERADOS/DOCS-V1) | Documentación de la primera iteración (histórico) |
| [`DOCS-GENERADOS/OPENCLAW_DECOMPILADO/`](./DOCS-GENERADOS/OPENCLAW_DECOMPILADO) | Declaraciones TypeScript (`.d.ts`) y schemas Zod de OpenClaw, útiles para ver el esquema exacto aceptado |
| [`AGENTE_MCP_API_V2/skills/agente-api-v2/SKILL.md`](./AGENTE_MCP_API_V2/skills/agente-api-v2/SKILL.md) | Skill que lee el propio OpenClaw |

Casi todos estos docs han sido autogenerados por claude, que me ha ayudado a entender mejor logicas internas de openclaw y sin duda sin el no habria sido posible el proyecto.

---

## Seguridad y avisos

Este proyecto **no es apto para producción** tal como está:

- El panel web **no tiene autenticación**: cualquiera con acceso a la red puede crear agentes, tareas y contactos.
- `HOOKS_TOKEN` / `OPENCLAW_HOOK_TOKEN` **tienen que coincidir** entre los dos servicios.

---

## Licencia

Este proyecto se distribuye bajo licencia **MIT** — ver [`LICENSE`](./LICENSE).

### Atribuciones

- **OpenClaw** se consume como dependencia npm instalada durante el `docker build` (no está redistribuida en este repo). Proyecto open source bajo licencia MIT. Más información en [openclaw.ai](https://openclaw.ai).
- La carpeta [`DOCS-GENERADOS/OPENCLAW_DECOMPILADO/`](./DOCS-GENERADOS/OPENCLAW_DECOMPILADO) contiene declaraciones TypeScript y esquemas Zod derivados de OpenClaw, incluidos con fines de referencia técnica y manteniendo la atribución al proyecto original bajo MIT.
