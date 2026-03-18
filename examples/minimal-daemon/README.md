# Ejemplo: Minimal Daemon

Un daemon funcional minimo que combina 3 patterns:

- **Pattern 01**: [Always-On Event Loop](../../patterns/01-always-on-event-loop/) - Event loop con graceful shutdown
- **Pattern 02**: [Anti-Recursion Guard](../../patterns/02-anti-recursion-guard/) - Proteccion de 4 capas
- **Pattern 05**: [Job Queue State Machine](../../patterns/05-job-queue-state-machine/) - Cola persistente con retry

## Que hace

1. Vigila un directorio `inbox/` por archivos `.task`
2. Cada archivo nuevo se convierte en un job en la cola (SQLite)
3. Los jobs se procesan secuencialmente con anti-recursion
4. Jobs fallidos se reintentan hasta 3 veces, luego van a deadletter
5. Graceful shutdown con Ctrl+C

## Ejecutar

```bash
python daemon.py
```

En otra terminal:
```bash
echo "process this file" > inbox/test1.task
echo "another task" > inbox/test2.task
```

## Configuracion

Edita `config.yaml` para ajustar:
- Directorio de vigilancia
- Limites de anti-recursion
- Max attempts para retry
- Intervalo de polling

## Arquitectura

```
config.yaml
    |
    v
+---+---+     +-------+     +--------+     +---------+
| File  | --> | Anti- | --> | Job    | --> | Process |
| Watch |     | Recur |     | Queue  |     | (stub)  |
+-------+     +-------+     +--------+     +---------+
                                |
                          +-----+-----+
                          |  SQLite   |
                          | (jobs.db) |
                          +-----------+
```

## Notas

- El "procesamiento" es un stub que simula trabajo con `asyncio.sleep`
- En produccion, reemplazarias el stub con una llamada a Claude Code headless
- La anti-recursion previene que el daemon reaccione a archivos que el mismo genera
