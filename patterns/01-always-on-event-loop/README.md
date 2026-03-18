# Pattern 01: Always-On Event Loop

## Problema

Necesitas un agente IA que corra 24/7 como un daemon, reaccionando a eventos de multiples fuentes (filesystem, webhooks, cron, mensajes) sin perder eventos y con shutdown limpio.

## Solucion

Un daemon asyncio que:
1. Centraliza eventos de multiples fuentes en un `asyncio.Queue`
2. Corre tareas concurrentes (consumer, processor, checkers) con `asyncio.gather`
3. Maneja signals (SIGTERM/SIGINT) para graceful shutdown
4. Separa ingestion de processing para no bloquear

## Diagrama

```
                    +------------------+
                    |   Event Queue    |
                    |  (asyncio.Queue) |
                    +--------+---------+
                             ^
              +--------------+---------------+
              |              |               |
     +--------+--+   +------+----+   +------+-----+
     | File      |   | Webhook   |   | Cron       |
     | Watcher   |   | Server    |   | Scheduler  |
     +-----------+   +-----------+   +------------+

                    +--------+---------+
                    |  Event Consumer  |
                    |  (anti-recursion |
                    |   + ingestion)   |
                    +--------+---------+
                             |
                    +--------+---------+
                    |  Job Processor   |
                    |  (policy + HITL  |
                    |   + execution)   |
                    +--------+---------+
                             |
              +--------------+---------------+
              |              |               |
     +--------+--+   +------+----+   +------+-----+
     | Timeout   |   | Alert     |   | Integrity  |
     | Checker   |   | Checker   |   | Checker    |
     +-----------+   +-----------+   +------------+
```

## Codigo clave

```python
class AgentDaemon:
    def __init__(self, config):
        self._event_queue = asyncio.Queue(maxsize=100)
        self._shutdown = asyncio.Event()

    async def start(self):
        # Inicializar subsistemas
        self._watcher = FileWatcher(self._event_queue)
        self._watcher.start()

        # Setup signal handlers
        loop = asyncio.get_running_loop()
        for sig in (signal.SIGTERM, signal.SIGINT):
            loop.add_signal_handler(sig, self._handle_signal, sig)

        # Correr tareas concurrentes
        await asyncio.gather(
            self._event_consumer(),
            self._job_processor(),
            self._timeout_checker(),
        )

    def _handle_signal(self, sig):
        self._shutdown.set()

    async def _event_consumer(self):
        while not self._shutdown.is_set():
            try:
                event = await asyncio.wait_for(
                    self._event_queue.get(), timeout=1.0
                )
            except asyncio.TimeoutError:
                continue
            await self._process_event(event)

    async def stop(self):
        self._shutdown.set()
        self._watcher.stop()
```

## Cuando usarlo

- Agente que debe reaccionar a eventos en tiempo real
- Multiples fuentes de eventos que deben converger
- Necesitas graceful shutdown (no perder trabajo en progreso)
- El agente corre como servicio de sistema (systemd, supervisor)

## Cuando NO usarlo

- Agentes que corren una vez y terminan (scripts)
- Tareas que se pueden resolver con un cron job simple
- Cuando no necesitas reaccion en tiempo real

## Variaciones

1. **Single-source**: Si solo tienes una fuente de eventos, simplifica eliminando la queue
2. **Multi-worker**: Agrega multiples `_job_processor` tasks para procesamiento paralelo
3. **Priority queue**: Usa `asyncio.PriorityQueue` para priorizar ciertos eventos
4. **Health check endpoint**: Agrega un servidor HTTP para monitoreo externo

## Conceptos relacionados

- [Anti-Recursion Guard](../02-anti-recursion-guard/) - Proteccion contra loops
- [Job Queue State Machine](../05-job-queue-state-machine/) - Persistencia de jobs
