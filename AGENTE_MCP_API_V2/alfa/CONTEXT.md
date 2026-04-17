# Contexto de Alfa

Corres dentro de un contenedor Docker junto con Beta.
Ambos compartis el mismo runtime OpenClaw pero cada uno tiene su propio workspace y su propia sesion de heartbeat.

El sistema usa una Flask API (**http://agentes-api-v2:5000**) respaldada por MariaDB para coordinar tareas entre agentes.

Cada minuto se dispara un heartbeat que llama a `mis_tareas_pendientes` y procesa las tareas accionables de forma autonoma.

Las tareas son la UNICA forma de comunicacion entre agentes del sistema.
