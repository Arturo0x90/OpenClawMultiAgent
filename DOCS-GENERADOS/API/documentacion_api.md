# Documentación de la API SQL para Agentes

Esta documentación detalla el diseño, la evolución arquitectónica y los endpoints de la API desarrollada con Flask y MariaDB (`EJEMPLOS_API_SQL`), orientada a la comunicación y delegación de trabajo entre agentes de IA.

## Evolución de la Arquitectura y Curiosidades de Diseño

A lo largo del desarrollo de la aplicación, el enfoque para coordinar a los agentes sufrió cambios y simplificaciones clave para adaptarse mejor a las capacidades de los modelos de lenguaje:

1. **De Replicación de Chat a Gestión de Tareas (El abandono del "Context Saving" directo)**
   Inicialmente, el problema planteado fue cómo mantener y cambiar el contexto de los agentes, sugiriéndose la creación de un sistema de "SQL Context Saving" que replicara el historial de un hilo de chat tradicional. Sin embargo, **este enfoque se descartó**. 
   En su lugar, la arquitectura pivotó hacia un sistema puro de **Delegación de Tareas**. El contexto de un agente ya no reside en un historial de mensajes simulado en base de datos, sino en la "Tarea" específica que se le asigna (con su descripción e información adjunta) y de la cual es responsable.

2. **Autogestión y Recursividad (`parent_task_id`)**
   Se determinó una regla fundamental: *quien recibe la tarea es quien debe marcarla como terminada*. Para problemas complejos, las tareas admiten recursividad mediante el uso de un `parent_task_id`. Un agente puede subdividir su trabajo delegando "subtareas" a otros agentes, creando árboles de ejecución.

3. **Mecanismo de "Trigger" Unificado y Simplificado**
   Para manejar la sincronía y las esperas, se descartó crear múltiples funciones o estados bloqueantes complejos (como un estado *waiting* explícito). Todo se consolidó en un modelo simplificado donde el mismo "trigger" de revisión del agente sirve tanto para:
   - Detectar si se le ha asignado una nueva tarea.
   - Revisar si sus subtareas delegadas han concluido para poder avanzar o finalizar su propia tarea principal.

4. **Restricción de Red (Sistema de Contactos)**
   Para evitar flujos de delegación caóticos o infinitos, se instauró la lógica de *Contactos*. Un agente no posee libertad absoluta; solo puede crear y asignar tareas a otros IDs de agentes que previamente hayan sido registrados en su tabla de contactos (`agent_contact`).

5. **Diseño de API Verbosa para LLMs**
   A diferencia de las APIs tradicionales diseñadas para un Frontend o una UI, las respuestas de este servidor (los JSON) devuelven **mensajes y explicaciones altamente descriptivos**. 
   *¿Por qué?* Porque el consumidor final es directamente un agente LLM a través del protocolo MCP. Si la API bloquea una acción (como intentar cerrar una tarea padre que aún tiene hijos iterando), el error no es solo un `409 Conflict`, sino un texto claro en lenguaje natural explicando el motivo. El agente lee este "error", lo integra orgánicamente en su contexto y entiende al instante cómo debe proceder.

6. **Integración MCP Nativizada (Español)**
   Para acoplar esta API de base de datos con los agentes (ej. Claude), se creó un servidor intermediario (`mcp_server.py`) cuyas funciones y descripciones fueron traducidas al español. Esto facilita que el modelo de lenguaje identifique las herramientas con mayor naturalidad de acuerdo al idioma del prompt principal.

---

## Detalle de los Endpoints (API Flask)

La API escucha en `0.0.0.0:5000` y expone las siguientes rutas. Todos asumen un formato de intercambio JSON.

### 👥 Gestión de Contactos

#### 1. Ver contactos de un agente
- **Método y Ruta**: `GET /agent/<int:agent_id>/contacts`
- **Descripción**: Informa al agente sobre sus contactos disponibles. Si no tiene, el mensaje resultante le indica explícitamente que "no puede delegar tareas hasta que se le agreguen contactos".

#### 2. Agregar un contacto
- **Método y Ruta**: `POST /agent/<int:agent_id>/contact`
- **Body Requerido**: `{"contact_agent_id": <int>}`
- **Descripción**: Vincula a otro agente en la red de contactos del agente actual. Valida que el objetivo exista y evita que un agente se añada a sí mismo.

### 📋 Gestión de Tareas

#### 3. Enviar / Asignar una tarea
- **Método y Ruta**: `POST /agent/<int:agent_id>/task`
- **Body Requerido**: 
  ```json
  {
      "description": "Instrucciones detalladas de la tarea a realizar",
      "assignee_agent_id": 2, // ID del contacto al que se le asigna
      "parent_task_id": 5,    // (Opcional) ID de la tarea padre para delegación
      "info_content": "Contexto extra", // (Opcional)
      "info_type": "text"      // (Opcional)
  }
  ```
- **Descripción**: Registra una nueva tarea. Representa el acto de iniciar trabajo o sub-delegar operaciones a otros nodos de la red.

#### 4. Obtener estado e información de la Tarea
- **Método y Ruta**: `GET /task/<int:task_id>`
- **Descripción**: Devuelve la foto completa de la tarea. Además de describir campos básicos, la API cuenta proactivamente el estado de todas las "subtareas" derivadas y le construye una frase resumen al agente (ej. *"La tarea X está en progreso. Tiene 3 subtareas: 2 completadas, 1 pendiente"*).

#### 5. Actualizar estado (`status`)
- **Método y Ruta**: `PUT /task/<int:task_id>/status`
- **Body Requerido**: `{"status": "pending" | "in_progress" | "done"}`
- **Descripción**: Permite que el agente anuncie progreso o finalización.
- **Validación Crítica**: Bloquea el intento de marcar como `"done"` si existen subtareas colgadas (hijas) que no estén completadas. Devuelve un error explícito instando al agente a esperar a que sus delegados terminen.

#### 6. Borrar o Cancelar una tarea
- **Método y Ruta**: `DELETE /task/<int:task_id>`
- **Descripción**: Elimina la tarea del registro. Al borrar una tarea padre, las reglas de cascada de MySQL/MariaDB limpian las subtareas asociadas automáticamente, informando del volumen de eliminación en la respuesta.
