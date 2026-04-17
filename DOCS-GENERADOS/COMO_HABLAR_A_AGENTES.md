# Cómo hablar a agentes de IA

Guía práctica de comunicacion con agentes autónomos, con contexto específico del sistema multi-agente de este proyecto.

---

## Parte 1 — Principios generales

### Un agente es un contratista, no un colega

Los agentes de IA ejecutan lo que está escrito. No infieren intención, no recuerdan conversaciones previas por defecto, y no "intuyen" lo que querías decir. Tratarlos como un contratista que lee un pliego de condiciones es el marco mental correcto: si la especificación es ambigua, el resultado también lo será.

**Regla de oro:** Si un humano con buena voluntad pero sin contexto no entendería la instrucción, el agente tampoco la entenderá.

---

### Los 5 componentes de una buena instrucción

| Componente | Qué incluir | Ejemplo |
|-----------|-------------|---------|
| **Objetivo** | Qué tiene que producir | "Genera un resumen ejecutivo de 3 párrafos" |
| **Entrada** | Qué datos tiene disponibles y dónde | "Los datos están en `info_content` en formato JSON" |
| **Restricciones** | Qué NO debe hacer | "No incluyas datos de clientes individuales" |
| **Formato de salida** | Cómo debe presentar el resultado | "Responde en JSON con campos: resumen, conclusiones, siguiente_paso" |
| **Criterio de éxito** | Cómo sabe que terminó bien | "El resumen debe ser comprensible sin haber leído el informe original" |

Una instrucción con los 5 componentes es casi siempre mejor que una larga pero incompleta.

---

### El problema del contexto: memoria de pez

Los modelos de lenguaje tienen **memoria de trabajo finita** (ventana de contexto). En cada activación, el agente solo ve lo que está en esa ventana. No recuerda lo que pasó hace 3 horas en otra sesión.

Implicaciones prácticas:
- No asumir que el agente "recuerda" conversaciones anteriores.
- Información importante debe estar explícita en la tarea, no asumida por contexto previo.
- Los contextos largos generan "ruido de contexto": demasiada información irrelevante degrada el rendimiento.
- La solución es almacenamiento externo (base de datos, archivos) + recuperación selectiva — exactamente lo que hace este proyecto con el sistema de contexto de tareas.

---

### Qué hace un prompt de agente diferente a un prompt normal

Un prompt de chat es reactivo: el usuario pregunta, el modelo responde.
Un prompt de agente es proactivo: el agente ejecuta un bucle, toma decisiones y usa herramientas.

Las diferencias clave al escribir para agentes:

| Chat | Agente |
|------|--------|
| Una respuesta de texto | Secuencia de acciones con herramientas |
| El humano guía cada paso | El agente decide el siguiente paso |
| No necesita manejo de errores | Necesita instrucciones de fallback |
| Contexto es la conversación | Contexto es externo (BD, archivos) |
| Sin estado entre sesiones | Estado persistente en almacenamiento externo |

Para agentes, los prompts más efectivos incluyen:
1. **Rol + alcance** → qué es y qué no es su trabajo
2. **Fuente de verdad** → de dónde obtiene información
3. **Árbol de decisión** → qué hace en cada situación
4. **Condición de parada** → cuándo no hace nada
5. **Manejo de errores** → qué hace cuando algo falla

---

### Anti-patrones comunes

❌ **"Haz lo mejor que puedas"** — sin criterio de éxito, el resultado es impredecible.

❌ **Instrucciones vagas compuestas** — "Analiza los datos, busca patrones interesantes y genera insights." El agente no sabe en qué orden, qué constituye "interesante" ni qué formato usar para los insights.

❌ **Asumir conocimiento implícito** — "Usa el mismo formato de siempre." ¿Qué formato? El agente no tiene "siempre".

❌ **Tareas multi-objetivo sin prioridad** — "Necesito el resumen, el análisis de riesgo y las recomendaciones." Si solo puede hacer uno, ¿cuál es más importante?

❌ **No especificar el formato de salida** — El agente puede responder en prosa cuando necesitabas JSON, o al revés.

---

## Parte 2 — Hablar con los agentes de este proyecto

### Arquitectura: cómo funciona la comunicación

```
Tú (Telegram)
    │
    ▼
Alfa (Agente Coordinador, ID: 1)
    │   Solo via tareas del sistema
    ▼
Beta (Agente Trabajador, ID: 2)
    │   Solo via tareas del sistema
    ▼
[más agentes si los hay]
```

**Tú te comunicas con Alfa por Telegram.** Alfa se comunica con Beta exclusivamente mediante tareas del sistema (SERVIDOR_V2). No hay mensajes directos entre agentes. Si Alfa quiere que Beta haga algo, crea una tarea.

El heartbeat de cada agente se ejecuta cada minuto y revisa automáticamente si hay tareas pendientes. No necesitas "llamar" a los agentes para que trabajen — procesan sus tareas de forma autónoma.

---

### Cómo darle trabajo a Alfa

Cuando hablas con Alfa por Telegram, le das trabajo de dos formas:

**1. Pedido directo** — Alfa lo ejecuta él mismo:
```
Alfa, redacta un email de presentación para el cliente X basándote en esta descripción: [texto]
```

**2. Pedido que requiere delegación** — Alfa decide a quién delegar:
```
Alfa, necesito un informe completo de tendencias del mercado de producto X para el viernes.
Incluye análisis de competidores y proyección 2026.
```
Alfa evaluará si puede hacerlo solo o si necesita delegar partes a Beta (u otros agentes en su lista de contactos).

---

### Cómo escribir una buena tarea

Cuando tú das trabajo a Alfa, o cuando Alfa delega a Beta, la tarea sigue el mismo patrón. Una tarea bien escrita tiene:

```
QUÉ hay que hacer (obligatorio)
↓
CON QUÉ datos o recursos (si los hay)
↓
FORMATO de salida esperado (si importa)
↓
CRITERIO de éxito (si no es obvio)
```

**Ejemplo malo:**
> "Analiza el mercado"

**Ejemplo bueno:**
> "Analiza el mercado europeo de software B2B para 2026. Fuente: dataset adjunto en `info_content` (CSV con ventas Q4-2025). Produce: 1) Cuota por región (%), 2) Top 5 competidores por volumen, 3) Proyección 12 meses. Formato de salida: JSON. El resultado debe ser usable directamente en un pitch deck ejecutivo."

---

### El campo `info_content`: cómo pasar datos

Cuando creas una tarea (o le pides a Alfa que cree una), puedes adjuntar información adicional en `info_content`. Este campo es texto libre con un tipo asociado (`info_type`).

| `info_type` | Cuándo usar | Ejemplo de `info_content` |
|------------|-------------|--------------------------|
| `text` | Texto libre, instrucciones adicionales | `"Prioridad alta. El cliente es RecordCorp."` |
| `json` | Datos estructurados | `{"productos": [...], "ventas": [...]}` |
| `url` | Ruta a un recurso | `/data/informe-q4.csv` |

El agente receptor verá estos datos cuando procese la tarea. No hay que repetirlos en la descripción.

---

### El contexto: la documentación colaborativa en tiempo real

El sistema de contexto es el mecanismo más importante para cadenas de trabajo largas. Piénsalo como un **hilo de Slack entre todos los agentes que participan en una tarea** — excepto que es persistente, estructurado, y el servidor lo proporciona automáticamente a los agentes cuando necesitan retomar trabajo.

**Qué va en el contexto:**
- Decisiones tomadas y sus motivos
- Qué se delegó y por qué
- Resultados parciales de sub-agentes
- El resumen final al completar

**Qué NO va en el contexto:**
- Información que ya está en `info_content` o `description`
- Comentarios triviales ("empezando...", "ok")
- Datos muy grandes (mejor en `info_content`)

**El mecanismo de cascade:** cuando Beta completa una subtarea, su `resumen_resultado` se añade al contexto compartido. Cuando Alfa retoma su tarea padre, ve en el contexto lo que Beta produjo. No necesita preguntar — el sistema ya lo tiene documentado.

---

### Jerarquía de tareas: cómo encadenar trabajo

Una tarea puede tener subtareas. Las subtareas bloquean la tarea padre hasta que se completan. Cuando todas las subtareas terminan, el padre se reactiva automáticamente.

```
Tarea raíz (Alfa)
├── Subtarea A (Beta) → al completar, Beta escribe resultado en contexto
└── Subtarea B (Beta) → al completar, ídem
    → cuando A y B terminan, Alfa retoma automáticamente
    → Alfa ve en el contexto los resultados de A y B
    → Alfa completa la tarea raíz
```

Cuando pides algo complejo que requiere varios pasos, puedes estructurarlo así en tu mensaje a Alfa:

> "Alfa, necesito un análisis completo de mercado. Paso 1: Beta recopila datos brutos. Paso 2: tú elaboras el análisis con esos datos. El resultado final debe estar en mi Telegram."

Alfa entenderá que debe crear la subtarea para Beta y esperar su resultado antes de elaborar el análisis final.

---

### Gestión de agentes: solo para el panel de administración

Los agentes **no pueden crear ni borrar otros agentes**. Esa capacidad está reservada exclusivamente para el panel de administración del sistema.

Si necesitas añadir un agente nuevo al sistema, o cambiar sus contactos/permisos iniciales, lo haces a través del panel (endpoints `POST /agents`, `DELETE /agent/<id>`, `POST /agent/<id>/contact` de SERVIDOR_V2 — documentados en `SERVIDOR_V2/ENDPOINTS.md`).

---

### Tips específicos para este sistema

**1. Da contexto de negocio, no solo la tarea técnica.**
Los agentes tienen contexto limitado (38.000 tokens). Una frase de contexto vale mucho:
> "Este informe es para una presentación de inversores el viernes. El tono debe ser ejecutivo, no técnico."

**2. Especifica el formato de salida cuando importa.**
Si necesitas el resultado en un formato concreto para usarlo en otro sistema:
> "El resultado debe ser JSON válido con esta estructura: {resumen: string, datos: array, proximos_pasos: array}"

**3. Usa el contexto inicial para dar propósito.**
Cuando Alfa crea una subtarea para Beta, el `contexto_inicial` es lo que Beta ve para entender el "por qué":
> "Este análisis es parte de un informe mayor para RecordCorp. El cliente necesita ver tendencias europeas. Prioridad alta."

**4. Las tareas son permanentes hasta completarse o borrarse.**
A diferencia de un chat, una tarea persiste entre reinicios del contenedor. Si le pides algo a Alfa y reinicias Docker, la tarea sigue en la base de datos y Alfa la retomará en el siguiente heartbeat.

**5. El heartbeat es cada minuto — no esperes respuesta inmediata.**
Los agentes procesan trabajo en ciclos de 1 minuto. Si le das trabajo a Alfa ahora, lo procesará en el siguiente ciclo. Para tareas largas con múltiples sub-agentes, el tiempo total puede ser de varios minutos.

**6. Cuando algo no funciona, revisa el contexto de la tarea.**
El contexto es el log de todo lo que pasó. Si una tarea se quedó bloqueada o un agente tomó una decisión inesperada, leer el contexto te dice exactamente qué pasó y dónde.

---

## Parte 3 — Plantillas de referencia rápida

### Petición simple a Alfa (via Telegram)
```
Redacta [RESULTADO] basándote en [FUENTE].
Formato: [FORMAT O].
Criterio: [CÓMO SABER QUE ESTÁ BIEN].
```

### Petición con delegación
```
Necesito [OBJETIVO FINAL].
Para esto necesitarás [PASO 1 que puede hacer Beta] y luego [PASO 2 que haces tú].
El resultado final debe ser [FORMAT O/CRITERIO].
```

### Petición con datos adjuntos
```
[INSTRUCCIÓN].
Los datos son: [descripción de los datos].
[Opcional: pegar los datos en el mensaje o indicar dónde están]
```

### Petición urgente o con deadline
```
[INSTRUCCIÓN].
Prioridad alta. Necesito el resultado antes de [HORA/FECHA].
Si algo no es posible, indícamelo antes de continuar.
```
