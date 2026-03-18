"""Minimal Daemon - Combina patterns 01 + 02 + 05.

Un daemon funcional que:
- Vigila inbox/ por archivos .task (Pattern 01: Event Loop)
- Aplica anti-recursion de 4 capas (Pattern 02: Anti-Recursion)
- Persiste jobs en SQLite con retry (Pattern 05: Job Queue)

Ejecutar:
    python daemon.py

Para probar, en otra terminal:
    echo "test" > inbox/test1.task

Para detener: Ctrl+C
"""

import asyncio
import hashlib
import signal
import sqlite3
import sys
import time
import uuid
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import yaml


# --- Config ---

@dataclass
class AntiRecursionConfig:
    provenance_id: str = "my-daemon"
    cooldown_seconds: int = 10
    self_authored_window_seconds: int = 60
    max_events_per_minute: int = 20


@dataclass
class Config:
    watch_path: str = "inbox"
    watch_extensions: list[str] = field(default_factory=lambda: [".task"])
    anti_recursion: AntiRecursionConfig = field(default_factory=AntiRecursionConfig)
    max_attempts: int = 3
    timeout_seconds: int = 120
    poll_interval: float = 2.0
    log_level: str = "INFO"


def load_config(path: str = "config.yaml") -> Config:
    """Cargar configuracion desde YAML."""
    config = Config()
    p = Path(path)
    if p.exists():
        data = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
        watch = data.get("watch", {})
        if "path" in watch:
            config.watch_path = watch["path"]
        if "extensions" in watch:
            config.watch_extensions = watch["extensions"]

        ar = data.get("anti_recursion", {})
        if ar:
            config.anti_recursion = AntiRecursionConfig(**ar)

        jobs = data.get("jobs", {})
        if "max_attempts" in jobs:
            config.max_attempts = jobs["max_attempts"]
        if "timeout_seconds" in jobs:
            config.timeout_seconds = jobs["timeout_seconds"]
        if "poll_interval" in jobs:
            config.poll_interval = jobs["poll_interval"]
    return config


# --- Anti-Recursion Guard (Pattern 02) ---

class AntiRecursionGuard:
    """4 capas de proteccion contra loops."""

    def __init__(self, config: AntiRecursionConfig):
        self.config = config
        self._cooldown_map: dict[str, float] = {}
        self._self_authored: dict[str, float] = {}
        self._event_timestamps: deque[float] = deque()

    def should_process(self, source: str, provenance: str | None = None) -> bool:
        now = time.monotonic()

        # Capa 1: Provenance
        if provenance == self.config.provenance_id:
            log("anti-recursion", f"BLOCKED provenance: {source}")
            return False

        # Capa 2: Cooldown
        last = self._cooldown_map.get(source)
        if last and (now - last) < self.config.cooldown_seconds:
            log("anti-recursion", f"BLOCKED cooldown: {source}")
            return False
        self._cooldown_map[source] = now

        # Capa 3: Self-authored
        authored = self._self_authored.get(source)
        if authored and (now - authored) < self.config.self_authored_window_seconds:
            log("anti-recursion", f"BLOCKED self-authored: {source}")
            return False

        # Capa 4: Rate limit
        cutoff = now - 60.0
        while self._event_timestamps and self._event_timestamps[0] < cutoff:
            self._event_timestamps.popleft()
        if len(self._event_timestamps) >= self.config.max_events_per_minute:
            log("anti-recursion", f"BLOCKED rate limit")
            return False
        self._event_timestamps.append(now)

        return True

    def register_output(self, path: str) -> None:
        self._self_authored[path] = time.monotonic()


# --- Job Queue (Pattern 05) ---

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    id TEXT PRIMARY KEY,
    event_hash TEXT NOT NULL UNIQUE,
    event_type TEXT NOT NULL,
    event_source TEXT NOT NULL,
    status TEXT DEFAULT 'pending',
    attempts INTEGER DEFAULT 0,
    max_attempts INTEGER DEFAULT 3,
    created_at TEXT NOT NULL,
    started_at TEXT,
    completed_at TEXT,
    result TEXT,
    error TEXT
);
"""


class JobQueue:
    """Cola de jobs con SQLite."""

    def __init__(self, db_path: str = "jobs.db", max_attempts: int = 3):
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(db_path)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.executescript(SCHEMA)
        self.db.commit()
        self.max_attempts = max_attempts

    def create_job(self, event_type: str, source: str) -> str | None:
        event_hash = hashlib.sha256(f"{event_type}:{source}".encode()).hexdigest()[:16]
        job_id = str(uuid.uuid4())[:8]
        try:
            self.db.execute(
                "INSERT INTO jobs (id, event_hash, event_type, event_source, max_attempts, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (job_id, event_hash, event_type, source, self.max_attempts, _now()),
            )
            self.db.commit()
            return job_id
        except sqlite3.IntegrityError:
            return None

    def claim_job(self) -> dict | None:
        cursor = self.db.execute(
            """UPDATE jobs SET status='running', started_at=?, attempts=attempts+1
               WHERE id=(SELECT id FROM jobs WHERE status='pending' ORDER BY created_at LIMIT 1)
               RETURNING *""",
            (_now(),),
        )
        row = cursor.fetchone()
        if row:
            self.db.commit()
            return dict(row)
        return None

    def complete_job(self, job_id: str, result: str = "") -> None:
        self.db.execute(
            "UPDATE jobs SET status='done', completed_at=?, result=? WHERE id=?",
            (_now(), result, job_id),
        )
        self.db.commit()

    def fail_job(self, job_id: str, error: str = "") -> str:
        """Fail + retry or deadletter. Returns new status."""
        self.db.execute(
            "UPDATE jobs SET status='failed', error=? WHERE id=?",
            (error, job_id),
        )
        row = self.db.execute(
            "SELECT attempts, max_attempts FROM jobs WHERE id=?", (job_id,)
        ).fetchone()

        if row["attempts"] >= row["max_attempts"]:
            self.db.execute(
                "UPDATE jobs SET status='deadletter', completed_at=? WHERE id=?",
                (_now(), job_id),
            )
            self.db.commit()
            return "deadletter"

        self.db.execute(
            "UPDATE jobs SET status='pending', error=NULL, started_at=NULL WHERE id=?",
            (job_id,),
        )
        self.db.commit()
        return "pending"

    def status_summary(self) -> dict[str, int]:
        cursor = self.db.execute(
            "SELECT status, COUNT(*) as cnt FROM jobs GROUP BY status"
        )
        return {row["status"]: row["cnt"] for row in cursor}

    def close(self) -> None:
        self.db.close()


# --- Daemon (Pattern 01) ---

class MinimalDaemon:
    """Daemon que combina event loop + anti-recursion + job queue."""

    def __init__(self, config: Config):
        self.config = config
        self._shutdown = asyncio.Event()
        self._guard = AntiRecursionGuard(config.anti_recursion)
        self._queue = JobQueue(max_attempts=config.max_attempts)
        self._seen_files: set[str] = set()
        self._jobs_done = 0
        self._jobs_failed = 0

    async def start(self) -> None:
        inbox = Path(self.config.watch_path)
        inbox.mkdir(parents=True, exist_ok=True)

        log("daemon", f"Iniciando. Vigilando: {inbox.resolve()}")
        log("daemon", "Ctrl+C para detener")

        # Signal handlers (Unix)
        if sys.platform != "win32":
            loop = asyncio.get_running_loop()
            for sig in (signal.SIGTERM, signal.SIGINT):
                loop.add_signal_handler(sig, lambda s=sig: self._shutdown.set())

        try:
            await asyncio.gather(
                self._file_watcher(),
                self._job_processor(),
                self._status_reporter(),
            )
        except asyncio.CancelledError:
            pass

        await self.stop()

    async def _file_watcher(self) -> None:
        """Vigila inbox/ por archivos nuevos."""
        inbox = Path(self.config.watch_path)
        while not self._shutdown.is_set():
            try:
                for f in inbox.iterdir():
                    if (f.suffix in self.config.watch_extensions
                            and f.name not in self._seen_files):
                        self._seen_files.add(f.name)

                        # Anti-recursion check
                        if not self._guard.should_process(str(f)):
                            continue

                        # Create job
                        job_id = self._queue.create_job("file_created", str(f))
                        if job_id:
                            log("watcher", f"Job creado: {job_id} <- {f.name}")
                        else:
                            log("watcher", f"Duplicado ignorado: {f.name}")
            except Exception as exc:
                log("watcher", f"Error: {exc}")

            await asyncio.sleep(1.0)

    async def _job_processor(self) -> None:
        """Procesa jobs de la cola."""
        while not self._shutdown.is_set():
            job = self._queue.claim_job()
            if job is None:
                await asyncio.sleep(self.config.poll_interval)
                continue

            job_id = job["id"]
            source = job["event_source"]
            attempt = job["attempts"]
            log("processor", f"Procesando {job_id} (attempt {attempt}): {source}")

            try:
                # === Aqui va tu logica real ===
                # En produccion: invoke_claude(prompt, tools, timeout)
                result = await self._process_task(source)

                self._queue.complete_job(job_id, result=result)
                self._guard.register_output(source)
                self._jobs_done += 1
                log("processor", f"Completado {job_id}: {result[:50]}")

            except Exception as exc:
                error_msg = str(exc)
                log("processor", f"Error {job_id}: {error_msg}")
                new_status = self._queue.fail_job(job_id, error=error_msg)
                if new_status == "deadletter":
                    self._jobs_failed += 1
                    log("processor", f"DEADLETTER {job_id} (max retries)")
                else:
                    log("processor", f"Retry {job_id} -> pending")

    async def _process_task(self, source: str) -> str:
        """Stub: simula procesamiento. Reemplazar con logica real."""
        # Simular trabajo
        await asyncio.sleep(0.5)

        # Leer contenido del archivo
        path = Path(source)
        if path.exists():
            content = path.read_text(encoding="utf-8").strip()
            return f"processed: {content[:100]}"

        return "processed: file not found"

    async def _status_reporter(self) -> None:
        """Reporta status cada 60 segundos."""
        while not self._shutdown.is_set():
            await asyncio.sleep(60.0)
            summary = self._queue.status_summary()
            counts = " | ".join(f"{k}={v}" for k, v in sorted(summary.items()))
            log("status", f"Jobs: {counts} | done={self._jobs_done} failed={self._jobs_failed}")

    async def stop(self) -> None:
        self._shutdown.set()
        summary = self._queue.status_summary()
        self._queue.close()
        log("daemon", f"Detenido. Done={self._jobs_done} Failed={self._jobs_failed}")
        if summary:
            log("daemon", f"Final: {summary}")


# --- Helpers ---

def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def log(component: str, message: str) -> None:
    ts = datetime.now().strftime("%H:%M:%S")
    print(f"[{ts}] [{component}] {message}")


# --- Main ---

async def main():
    config = load_config()
    daemon = MinimalDaemon(config)

    if sys.platform == "win32":
        try:
            await daemon.start()
        except KeyboardInterrupt:
            daemon._shutdown.set()
            await daemon.stop()
    else:
        await daemon.start()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nDetenido.")
