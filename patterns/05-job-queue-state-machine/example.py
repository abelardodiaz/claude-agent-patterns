"""Job Queue State Machine - Ejemplo minimo.

Cola de jobs con SQLite, retry y deadletter.
Usa sqlite3 sincrono para simplicidad (produccion usa aiosqlite).

Ejecutar:
    python example.py
"""

import sqlite3
import uuid
from datetime import datetime, timezone


SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    id TEXT PRIMARY KEY,
    event_hash TEXT NOT NULL UNIQUE,
    event_type TEXT NOT NULL,
    event_source TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    priority INTEGER DEFAULT 0,
    attempts INTEGER DEFAULT 0,
    max_attempts INTEGER DEFAULT 3,
    timeout_seconds INTEGER DEFAULT 300,
    created_at TEXT NOT NULL,
    started_at TEXT,
    completed_at TEXT,
    result TEXT,
    error TEXT
);

CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id TEXT NOT NULL,
    timestamp TEXT NOT NULL,
    action TEXT NOT NULL,
    details TEXT
);

CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status);
"""


def now():
    return datetime.now(timezone.utc).isoformat()


def new_id():
    return str(uuid.uuid4())


class JobQueue:
    """Cola de jobs con SQLite."""

    def __init__(self, db_path: str = ":memory:"):
        self.db = sqlite3.connect(db_path)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.executescript(SCHEMA)
        self.db.commit()

    def create_job(
        self,
        event_hash: str,
        event_type: str,
        event_source: str,
        priority: int = 0,
        max_attempts: int = 3,
    ) -> str | None:
        """Crear un job. Retorna job_id o None si ya existe (dedup)."""
        job_id = new_id()
        try:
            self.db.execute(
                """INSERT INTO jobs
                   (id, event_hash, event_type, event_source, priority,
                    max_attempts, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (job_id, event_hash, event_type, event_source,
                 priority, max_attempts, now()),
            )
            self.db.commit()
            self._audit(job_id, "created", f"type={event_type}")
            return job_id
        except sqlite3.IntegrityError:
            return None  # Duplicado

    def claim_job(self) -> dict | None:
        """Claim atomico del siguiente job pendiente."""
        ts = now()
        cursor = self.db.execute(
            """UPDATE jobs
               SET status = 'running',
                   started_at = ?,
                   attempts = attempts + 1
               WHERE id = (
                   SELECT id FROM jobs
                   WHERE status = 'pending'
                   ORDER BY priority DESC, created_at ASC
                   LIMIT 1
               )
               RETURNING *""",
            (ts,),
        )
        row = cursor.fetchone()
        if row is None:
            return None
        self.db.commit()
        job = dict(row)
        self._audit(job["id"], "claimed", f"attempt={job['attempts']}")
        return job

    def complete_job(self, job_id: str, result: str = "") -> bool:
        """Marcar un job como completado."""
        cursor = self.db.execute(
            """UPDATE jobs
               SET status = 'done', completed_at = ?, result = ?
               WHERE id = ? AND status = 'running'""",
            (now(), result, job_id),
        )
        self.db.commit()
        if cursor.rowcount > 0:
            self._audit(job_id, "completed", result[:100])
            return True
        return False

    def fail_job(self, job_id: str, error: str = "") -> bool:
        """Marcar un job como fallido."""
        cursor = self.db.execute(
            """UPDATE jobs
               SET status = 'failed', completed_at = ?, error = ?
               WHERE id = ? AND status = 'running'""",
            (now(), error, job_id),
        )
        self.db.commit()
        if cursor.rowcount > 0:
            self._audit(job_id, "failed", error[:100])
            return True
        return False

    def retry_job(self, job_id: str) -> str:
        """Retry un job fallido. Retorna nuevo status."""
        cursor = self.db.execute(
            "SELECT attempts, max_attempts FROM jobs WHERE id = ?",
            (job_id,),
        )
        row = cursor.fetchone()
        if row is None:
            raise ValueError(f"Job {job_id} not found")

        if row["attempts"] >= row["max_attempts"]:
            self.db.execute(
                "UPDATE jobs SET status = 'deadletter', completed_at = ? WHERE id = ?",
                (now(), job_id),
            )
            self.db.commit()
            self._audit(job_id, "deadletter", f"max_attempts={row['max_attempts']}")
            return "deadletter"

        self.db.execute(
            """UPDATE jobs SET status = 'pending',
                   error = NULL, started_at = NULL
               WHERE id = ?""",
            (job_id,),
        )
        self.db.commit()
        self._audit(job_id, "retried", f"attempt={row['attempts']}")
        return "pending"

    def count_by_status(self) -> dict[str, int]:
        """Contar jobs por status."""
        cursor = self.db.execute(
            "SELECT status, COUNT(*) as cnt FROM jobs GROUP BY status"
        )
        return {row["status"]: row["cnt"] for row in cursor}

    def get_audit_log(self, job_id: str) -> list[dict]:
        """Obtener audit log de un job."""
        cursor = self.db.execute(
            "SELECT * FROM audit_log WHERE job_id = ? ORDER BY timestamp",
            (job_id,),
        )
        return [dict(row) for row in cursor]

    def _audit(self, job_id: str, action: str, details: str = "") -> None:
        self.db.execute(
            "INSERT INTO audit_log (job_id, timestamp, action, details) VALUES (?, ?, ?, ?)",
            (job_id, now(), action, details),
        )
        self.db.commit()


def demo():
    """Demostrar el ciclo de vida de jobs."""
    queue = JobQueue()

    print("=== Job Queue State Machine Demo ===\n")

    # Crear jobs
    print("--- Crear jobs ---")
    job1 = queue.create_job("hash-001", "file_created", "/inbox/task1.txt", priority=1)
    print(f"  Job 1: {job1[:8]}... (priority=1)")

    job2 = queue.create_job("hash-002", "webhook", "/api/event", priority=0)
    print(f"  Job 2: {job2[:8]}... (priority=0)")

    # Deduplicacion
    dup = queue.create_job("hash-001", "file_created", "/inbox/task1.txt")
    print(f"  Duplicado: {dup} (dedup funciona)")

    # Claim (priority order)
    print("\n--- Claim jobs ---")
    claimed = queue.claim_job()
    print(f"  Claimed: {claimed['id'][:8]}... (priority={claimed['priority']})")
    assert claimed["id"] == job1  # Priority 1 primero

    # Complete
    print("\n--- Complete job ---")
    queue.complete_job(job1, result="procesado exitosamente")
    print(f"  Job 1 completado")

    # Fail + retry
    print("\n--- Fail + retry ---")
    claimed2 = queue.claim_job()
    print(f"  Claimed: {claimed2['id'][:8]}...")

    queue.fail_job(job2, error="connection timeout")
    status = queue.retry_job(job2)
    print(f"  Job 2 fallo -> retry -> status: {status}")

    # Claim again (retry)
    claimed3 = queue.claim_job()
    print(f"  Re-claimed: {claimed3['id'][:8]}...")
    queue.fail_job(job2, error="connection timeout again")
    status = queue.retry_job(job2)
    print(f"  Job 2 fallo de nuevo -> status: {status}")

    # Third failure -> deadletter
    if status == "pending":
        claimed4 = queue.claim_job()
        queue.fail_job(job2, error="persistent failure")
        status = queue.retry_job(job2)
        print(f"  Job 2 tercera falla -> status: {status}")

    # Status summary
    print("\n--- Status ---")
    counts = queue.count_by_status()
    for status, count in sorted(counts.items()):
        print(f"  {status}: {count}")

    # Audit trail
    print(f"\n--- Audit trail (Job 2) ---")
    for entry in queue.get_audit_log(job2):
        print(f"  [{entry['action']}] {entry['details']}")


if __name__ == "__main__":
    demo()
