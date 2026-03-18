"""Always-On Event Loop - Ejemplo minimo.

Daemon asyncio que escucha eventos de filesystem y los procesa.
Incluye graceful shutdown y concurrent tasks.

Ejecutar:
    python example.py

El daemon creara un directorio 'inbox/' y esperara archivos .task
Para probar, en otra terminal: echo "test" > inbox/test.task
Para detener: Ctrl+C
"""

import asyncio
import signal
import sys
import time
from pathlib import Path


POLL_INTERVAL = 2.0
INBOX_DIR = Path("inbox")


class SimpleFileWatcher:
    """Vigila un directorio por archivos nuevos."""

    def __init__(self, watch_path: Path, event_queue: asyncio.Queue):
        self._path = watch_path
        self._queue = event_queue
        self._seen: set[str] = set()
        self._running = False

    async def run(self, shutdown: asyncio.Event) -> None:
        self._path.mkdir(parents=True, exist_ok=True)
        self._running = True
        print(f"[watcher] Vigilando: {self._path.resolve()}")

        while not shutdown.is_set():
            try:
                for f in self._path.iterdir():
                    if f.suffix == ".task" and f.name not in self._seen:
                        self._seen.add(f.name)
                        event = {
                            "type": "file_created",
                            "source": str(f),
                            "timestamp": time.time(),
                        }
                        await self._queue.put(event)
                        print(f"[watcher] Nuevo evento: {f.name}")
            except Exception as exc:
                print(f"[watcher] Error: {exc}")

            await asyncio.sleep(1.0)

        self._running = False


class AgentDaemon:
    """Daemon principal con event loop."""

    def __init__(self):
        self._event_queue: asyncio.Queue = asyncio.Queue(maxsize=100)
        self._shutdown = asyncio.Event()
        self._watcher = SimpleFileWatcher(INBOX_DIR, self._event_queue)
        self._jobs_processed = 0

    async def start(self) -> None:
        print("[daemon] Iniciando...")

        # Setup signal handlers (Unix only)
        if sys.platform != "win32":
            loop = asyncio.get_running_loop()
            for sig in (signal.SIGTERM, signal.SIGINT):
                loop.add_signal_handler(sig, self._handle_signal, sig)

        print("[daemon] Listo. Esperando eventos...")
        print("[daemon] Crea un archivo .task en inbox/ para probar")
        print("[daemon] Ctrl+C para detener")

        # Correr tareas concurrentes
        try:
            await asyncio.gather(
                self._watcher.run(self._shutdown),
                self._event_consumer(),
                self._job_processor(),
                self._status_reporter(),
            )
        except asyncio.CancelledError:
            pass

        await self.stop()

    def _handle_signal(self, sig: signal.Signals) -> None:
        print(f"\n[daemon] Signal recibida: {sig.name}")
        self._shutdown.set()

    async def _event_consumer(self) -> None:
        """Consume eventos de la queue y los registra."""
        while not self._shutdown.is_set():
            try:
                event = await asyncio.wait_for(
                    self._event_queue.get(), timeout=1.0
                )
            except asyncio.TimeoutError:
                continue

            event_type = event.get("type", "unknown")
            source = event.get("source", "unknown")
            print(f"[consumer] Evento: {event_type} de {source}")

            # Aqui es donde aplicarias anti-recursion, policy, etc.
            # Por ahora solo lo pasamos al processor

    async def _job_processor(self) -> None:
        """Procesa jobs pendientes."""
        while not self._shutdown.is_set():
            # En produccion aqui harias claim_job() de la DB
            await asyncio.sleep(POLL_INTERVAL)

            # Simular procesamiento
            self._jobs_processed += 1

    async def _status_reporter(self) -> None:
        """Reporta status periodicamente."""
        while not self._shutdown.is_set():
            await asyncio.sleep(30.0)
            print(
                f"[status] Jobs procesados: {self._jobs_processed} | "
                f"Queue size: {self._event_queue.qsize()}"
            )

    async def stop(self) -> None:
        """Shutdown limpio."""
        print("[daemon] Deteniendo...")
        self._shutdown.set()
        print(
            f"[daemon] Detenido. Total jobs: {self._jobs_processed}"
        )


async def main():
    daemon = AgentDaemon()

    if sys.platform == "win32":
        # Windows: manejar Ctrl+C manualmente
        try:
            await daemon.start()
        except KeyboardInterrupt:
            daemon._shutdown.set()
            await daemon.stop()
    else:
        await daemon.start()


if __name__ == "__main__":
    asyncio.run(main())
