# Pattern 02: Anti-Recursion Guard (4 capas)

## Problema

Un agente autonomo que modifica archivos y reacciona a cambios en el filesystem puede entrar en un loop infinito: modifica un archivo, detecta el cambio, lo procesa de nuevo, genera otro cambio, y asi infinitamente.

Esto no es un bug teorico. Es el problema #1 de cualquier agente always-on en produccion.

## Solucion

Cuatro capas de proteccion independientes, cada una atacando el problema desde un angulo diferente:

```
Evento entrante
      |
      v
[Capa 1: Provenance]     "Yo genere esto?"
      |                    -> Si: DESCARTAR
      v
[Capa 2: Cooldown]        "Vi algo de esta fuente hace poco?"
      |                    -> Si: DESCARTAR
      v
[Capa 3: Self-authored]   "Yo modifique este archivo?"
      |                    -> Si: DESCARTAR
      v
[Capa 4: Rate limit]      "Demasiados eventos por minuto?"
      |                    -> Si: DESCARTAR
      v
   PROCESAR
```

## Capas en detalle

### Capa 1: Event Provenance
Cada evento lleva un campo `provenance` que identifica quien lo genero. Si el provenance coincide con el ID del agente, el evento se descarta.

### Capa 2: Cooldown per-source
Throttle por fuente: si ya procesamos un evento de la misma fuente en los ultimos N segundos, lo descartamos. Evita rafagas de eventos duplicados.

### Capa 3: Self-authored path suppression
El agente mantiene un registro de archivos que el mismo modifico. Si un evento viene de un archivo en esa lista (y esta dentro de la ventana de tiempo), se descarta.

### Capa 4: Global rate limit
Circuit breaker: si el total de eventos procesados en el ultimo minuto excede un umbral, se bloquean todos. Proteccion de ultima instancia.

## Codigo clave

```python
class AntiRecursionGuard:
    def __init__(self, config):
        self._cooldown_map: dict[str, float] = {}
        self._self_authored: dict[str, float] = {}
        self._event_timestamps: deque[float] = deque()
        self.provenance_id = config.provenance_id
        self.cooldown_seconds = config.cooldown_seconds
        self.self_authored_window = config.self_authored_window
        self.max_events_per_minute = config.max_events_per_minute

    def should_process(self, source, provenance=None) -> bool:
        now = time.monotonic()

        # Capa 1: Provenance
        if provenance == self.provenance_id:
            return False

        # Capa 2: Cooldown
        last = self._cooldown_map.get(source)
        if last and (now - last) < self.cooldown_seconds:
            return False
        self._cooldown_map[source] = now

        # Capa 3: Self-authored
        authored_at = self._self_authored.get(source)
        if authored_at and (now - authored_at) < self.self_authored_window:
            return False

        # Capa 4: Rate limit
        cutoff = now - 60.0
        while self._event_timestamps and self._event_timestamps[0] < cutoff:
            self._event_timestamps.popleft()
        if len(self._event_timestamps) >= self.max_events_per_minute:
            return False
        self._event_timestamps.append(now)

        return True

    def register_output(self, path: str):
        """Registrar un archivo que el agente modifico."""
        self._self_authored[path] = time.monotonic()
```

## Persistencia

En produccion, el estado (cooldown_map, self_authored_paths) se persiste en SQLite para sobrevivir reinicios. Se guardan como offsets relativos (no timestamps absolutos) porque `time.monotonic()` no es portable entre procesos.

## Cuando usarlo

- Agente que modifica archivos y tambien los observa
- Agente que genera webhooks y tambien los recibe
- Cualquier sistema con feedback loops potenciales
- Agentes que interactuan con otros agentes

## Variaciones

1. **Mas capas**: Agrega deteccion de content hashing (si el contenido no cambio, ignorar)
2. **Menos capas**: Si no hay feedback posible, cooldown + rate limit puede bastar
3. **Distribuido**: En multi-proceso, usa Redis en vez de diccionarios en memoria
4. **Adaptive**: Ajusta thresholds dinamicamente basado en carga

## Conceptos relacionados

- [Always-On Event Loop](../01-always-on-event-loop/) - Donde se integra el guard
- [Job Queue State Machine](../05-job-queue-state-machine/) - Audit trail de eventos filtrados
