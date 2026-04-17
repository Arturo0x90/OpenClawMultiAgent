# Guia de uso del proyecto

## 1. Configuracion inicial (AGENTE_MCP_API_V2)

Antes de nada, se debe de elegir el modelo a usar. Yo recomiendo gpt4o-mini por su relacion calidad-precio y buen razonamiento para tareas de este tipo (automatizacion).
Pero recuerda que cada agente puede usar un modelo propio.
Programacion -> Claude/DeepSeek
Trabajar con imagenes -> Gemini
Para el heartbeat se puede usar cualquier modelo, pero recomiendo gpt4o-mini por su relacion calidad-precio.

### 1.1 Crear carpeta del agente

Dentro de `AGENTE_MCP_API_V2/`, crear una carpeta con el nombre del agente (en minusculas). Cada carpeta es el workspace del agente y debe contener sus archivos de identidad:

```
AGENTE_MCP_API_V2/
  alfa/          <-- ya existente
  beta/          <-- ya existente
  mi_agente/     <-- nuevo agente
```

Puedes tomar como referencia las carpetas `alfa/` o `beta/`, que incluyen archivos como `SOUL.md`, `CONTEXT.md`, `GOALS.md`, `RULES.md`, `MEMORY.md` y `HEARTBEAT.md`.

### 1.2 Registrar el agente en openclaw.json

Abrir `AGENTE_MCP_API_V2/openclaw.json` y navegar hasta la seccion **"CREACION INICIAL DE AGENTES"**.

Seguir la estructura guiada que aparece en los comentarios del archivo. Cada agente necesita:

- **id**: identificador unico (ej. `mi_agente`)
- **workspace**: ruta dentro del contenedor. Solo cambiar el nombre de la carpeta, no el prefijo. Ejemplo: `/agent/mi_agente`
- **model**: modelo de IA a usar (ej. `google/gemini-3.1-flash-lite`)
- **heartbeat**: configuracion del heartbeat automatico (intervalo, prompt, target). Incluye varios ejemplos el openclaw.json

### 1.3 Registrar el agente en el Dockerfile

Abrir `AGENTE_MCP_API_V2/Dockerfile` y localizar la seccion de copia de carpetas de agentes. Seguir el patron indicado en los comentarios:

```dockerfile
# PARA CREAR UN NUEVO AGENTE:
# COPY nombre-carpeta-agente/ /agent/nombre-carpeta-agente/
COPY alfa/ /agent/alfa/
COPY beta/ /agent/beta/
COPY mi_agente/ /agent/mi_agente/   # <-- agregar linea
```
Obviamente sin problema alguno se pueden eliminar los agentes alfa y beta, son dummies. 

---

## 2. Configuracion del servidor (SERVIDOR_V2)

### 2.1 Definir agentes en agents.yml

Abrir `SERVIDOR_V2/agents.yml` y completar la configuracion guiada.
Esto crea una seed en la bbdd, pero no es obligatorio, se puede crear los agentes desde el panel web.
Aunque altamente recomendado porque por ahora solo lo he testado asi y desde el panel no he implementado el modelo.


El archivo tiene tres secciones:

**Departamentos** - Agrupar agentes por area logica:
```yaml
departamentos:
  - Coordinacion
  - Analisis
```

**Agentes** - Registrar cada agente siguiendo la plantilla incluida en el archivo:
```yaml
agentes:
  - id: 3                                       # ID numerico unico
    nombre: MiAgente                             # Nombre legible
    descripcion: Descripcion de lo que hace.
    departamento: Analisis                       # Debe existir en departamentos
    openclaw_id: mi_agente                       # Debe coincidir con el id en openclaw.json
    hook_model: google/gemini-3.1-flash-lite     # Modelo para tareas (excepto heartbeat)
```

**Contactos** - Definir quien puede comunicarse con quien. Cada entrada es unidireccional:
```yaml
contactos:
  - de: 1    # Alfa puede hablar a MiAgente
    a: 3
  - de: 3    # MiAgente puede hablar a Alfa
    a: 1
```

> Los contactos tambien se pueden configurar desde el panel web.

---

## 3. Variables de entorno

### 3.1 SERVIDOR_V2/.env

| Variable | Descripcion |
|---|---|
| `DB_HOST` | Host de la base de datos MariaDB (por defecto `db`, nombre del servicio Docker) |
| `DB_PORT` | Puerto de MariaDB (por defecto `3306`) |
| `DB_USER` | Usuario de la base de datos |
| `DB_PASSWORD` | Contrasena del usuario de la base de datos |
| `DB_NAME` | Nombre de la base de datos |
| `MARIADB_ROOT_PASSWORD` | Contrasena root del contenedor MariaDB |
| `MARIADB_DATABASE` | Base de datos que MariaDB creara al iniciar |
| `MARIADB_USER` | Usuario que MariaDB creara al iniciar |
| `MARIADB_PASSWORD` | Contrasena del usuario creado por MariaDB |
| `API_PORT` | Puerto interno de la API Flask (sin acceso publico directo) |
| `WEB_PORT` | Puerto publico del proxy nginx (panel web) |
| `OPENCLAW_HOOK_URL` | URL interna Docker del servicio OpenClaw (ej. `http://agente-multi-v2:8080`) |
| `OPENCLAW_HOOK_TOKEN` | Token de autenticacion para hooks. **Debe coincidir** con `HOOKS_TOKEN` en `AGENTE_MCP_API_V2/.env` |

### 3.2 AGENTE_MCP_API_V2/.env

| Variable | Descripcion |
|---|---|
| `GOOGLE_API_KEY` | Clave de API del proveedor de modelos (Google AI) |
| `OPENCLAW_PORT` | Puerto del gateway OpenClaw (por defecto `8080`) |
| `API_URL` | URL interna de la API del servidor (ej. `http://agentes-api-v2:5000`) |
| `OPENCLAW_GATEWAY_TOKEN` | Token interno del gateway OpenClaw |
| `HOOKS_TOKEN` | Token de autenticacion para hooks. **Debe coincidir** con `OPENCLAW_HOOK_TOKEN` en `SERVIDOR_V2/.env` |
| `TELEGRAM_BOT_TOKEN_<NOMBRE>` | Token del bot de Telegram para cada agente. Formato: `TELEGRAM_BOT_TOKEN_ALFA`, `TELEGRAM_BOT_TOKEN_BETA`, etc. Se necesita un bot por agente |
