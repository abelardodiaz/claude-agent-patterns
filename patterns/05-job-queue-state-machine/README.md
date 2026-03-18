# Pattern 05: Job Queue State Machine

## Problema

Un agente procesa multiples tareas asincronamente. Necesitas:
- No perder tareas si el agente se reinicia
- Reintentar tareas fallidas con backoff
- Evitar duplicados (idempotencia)
- Tener visibilidad de que paso con cada tarea
- Manejar tareas "zombie" (timeout)

## Solucion

Una cola de jobs persistida en SQLite con estados bien definidos y transiciones atomicas:

```
                    +----------+
                    | pending  |
                    +----+-----+
                         |
                    claim_job()
                         |
                    +----v-----+
           +--------+ running  +--------+
           |        +----+-----+        |
           |             |              |
      fail_job()    complete_job()  timeout
           |             |              |
      +----v-----+  +----v-----+  +----v-----+
      | failed   |  |   done   |  | failed   |
      +----+-----+  +----------+  +----+-----+
           |                            |
      retry_job()                  retry_job()
           |                            |
     +-----v------+              +------v-----+
     | attempts   |              | attempts   |
     | < max?     |              | < max?     |
     +-----+------+              +------+-----+
       si  |  no                   si   |  no
           |                            |
     +-----v--+  +----------+    +-----v--+  +----------+
     | pending |  |deadletter|    | pending |  |deadletter|
     +--------+  +----------+    +--------+  +----------+
```

## Estados

| Estado | Descripcion |
|--------|-------------|
| `pending` | Listo para ser procesado |
| `running` | En proceso (locked por un worker) |
| `waiting_hitl` | Esperando aprobacion humana |
| `done` | Completado exitosamente |
| `failed` | Fallo (sera reintentado o movido a deadletter) |
| `deadletter` | Fallo demasiadas veces, requiere intervencion manual |

## Codigo clave

```python
# Schema
SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    id TEXT PRIMARY KEY,
    event_hash TEXT NOT NULL UNIQUE,  -- deduplicacion
    event_type TEXT NOT NULL,
    event_source TEXT NOT NULL,
    status TEXT DEFAULT 'pending',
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
"""

async def claim_job(db):
    """Claim atomico del siguiente job pendiente."""
    cursor = await db.execute("""
        UPDATE jobs
        SET status = 'running',
            started_at = ?,
            attempts = attempts + 1
        WHERE id = (
            SELECT id FROM jobs
            WHERE status = 'pending'
            ORDER BY priority DESC, created_at ASC
            LIMIT 1
        )
        RETURNING *
    """, (now(),))
    return await cursor.fetchone()

async def retry_job(db, job_id):
    """Retry o deadletter basado en attempts."""
    row = await db.execute(
        "SELECT attempts, max_attempts FROM jobs WHERE id = ?",
        (job_id,)
    ).fetchone()

    if row.attempts >= row.max_attempts:
        await db.execute(
            "UPDATE jobs SET status = 'deadletter' WHERE id = ?",
            (job_id,)
        )
        return "deadletter"

    await db.execute(
        "UPDATE jobs SET status = 'pending', error = NULL WHERE id = ?",
        (job_id,)
    )
    return "pending"
```

## Garantias

1. **Idempotencia**: `event_hash` UNIQUE previene duplicados
2. **Atomicidad**: `claim_job` usa UPDATE...RETURNING en una sola query
3. **Timeout recovery**: Job detector periodicamente busca jobs `running` expirados
4. **Dead letter**: Jobs que fallan > max_attempts van a deadletter para revision manual
5. **Audit trail**: Tabla separada de audit_log con timestamp y detalles

## Cuando usarlo

- Procesamiento asincrono de eventos/tareas
- Necesitas persistencia entre reinicios
- Multiples fuentes de eventos con diferentes prioridades
- Quieres visibilidad del estado de cada tarea

## Cuando NO usarlo

- Procesamiento en tiempo real (<100ms)
- Cola con millones de mensajes (usa Redis/RabbitMQ)
- Si ya tienes Celery/Bull/etc. configurado

## Variaciones

1. **PostgreSQL**: Misma logica con `FOR UPDATE SKIP LOCKED` para multi-worker
2. **Priority levels**: Agrega mas niveles de prioridad con diferentes timeouts
3. **Scheduled jobs**: Agrega `scheduled_at` para ejecucion futura
4. **Backoff exponencial**: `next_retry_at = now + base * 2^attempts`

## Conceptos relacionados

- [Always-On Event Loop](../01-always-on-event-loop/) - Produce jobs desde eventos
- [Human-in-the-Loop](../04-human-in-the-loop/) - Estado `waiting_hitl`
