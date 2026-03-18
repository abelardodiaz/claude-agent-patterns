"""Anti-Recursion Guard - Ejemplo minimo.

Demuestra las 4 capas de proteccion contra loops infinitos.

Ejecutar:
    python example.py
"""

import time
from collections import deque
from dataclasses import dataclass, field


@dataclass
class AntiRecursionConfig:
    provenance_id: str = "my-agent"
    cooldown_seconds: int = 30
    self_authored_window_seconds: int = 300
    max_events_per_minute: int = 10


class AntiRecursionGuard:
    """Proteccion de 4 capas contra loops infinitos.

    Capa 1: Event provenance - descarta eventos auto-generados
    Capa 2: Cooldown per-source - throttle por fuente
    Capa 3: Self-authored suppression - ignora archivos que el agente modifico
    Capa 4: Rate limit global - circuit breaker
    """

    def __init__(self, config: AntiRecursionConfig):
        self.config = config
        self._cooldown_map: dict[str, float] = {}
        self._self_authored: dict[str, float] = {}
        self._event_timestamps: deque[float] = field(default_factory=deque)
        self._event_timestamps = deque()
        self._stats = {"total": 0, "blocked": 0, "passed": 0}

    def should_process(
        self,
        event_source: str,
        provenance: str | None = None,
    ) -> tuple[bool, str]:
        """Evaluar si un evento debe procesarse.

        Returns:
            (should_process, reason)
        """
        now = time.monotonic()
        self._stats["total"] += 1

        # Capa 1: Provenance check
        if provenance == self.config.provenance_id:
            self._stats["blocked"] += 1
            return False, "blocked by provenance (self-generated event)"

        # Capa 2: Cooldown per-source
        last_seen = self._cooldown_map.get(event_source)
        if last_seen is not None:
            elapsed = now - last_seen
            if elapsed < self.config.cooldown_seconds:
                self._stats["blocked"] += 1
                return False, f"blocked by cooldown ({elapsed:.1f}s < {self.config.cooldown_seconds}s)"
        self._cooldown_map[event_source] = now

        # Capa 3: Self-authored suppression
        authored_at = self._self_authored.get(event_source)
        if authored_at is not None:
            elapsed = now - authored_at
            if elapsed < self.config.self_authored_window_seconds:
                self._stats["blocked"] += 1
                return False, f"blocked by self-authored ({elapsed:.1f}s ago)"
            else:
                # Expirado, limpiar
                del self._self_authored[event_source]

        # Capa 4: Rate limit global
        cutoff = now - 60.0
        while self._event_timestamps and self._event_timestamps[0] < cutoff:
            self._event_timestamps.popleft()

        if len(self._event_timestamps) >= self.config.max_events_per_minute:
            self._stats["blocked"] += 1
            return False, f"blocked by rate limit ({len(self._event_timestamps)}/{self.config.max_events_per_minute} per minute)"

        self._event_timestamps.append(now)
        self._stats["passed"] += 1
        return True, "passed all checks"

    def register_output(self, path: str) -> None:
        """Registrar un archivo que el agente modifico."""
        self._self_authored[path] = time.monotonic()

    def get_stats(self) -> dict:
        return dict(self._stats)


def demo():
    """Demostrar las 4 capas en accion."""
    config = AntiRecursionConfig(
        provenance_id="my-agent",
        cooldown_seconds=5,
        self_authored_window_seconds=10,
        max_events_per_minute=3,
    )
    guard = AntiRecursionGuard(config)

    print("=== Anti-Recursion Guard Demo ===\n")

    # Capa 1: Provenance
    print("--- Capa 1: Provenance ---")
    ok, reason = guard.should_process("file.txt", provenance="my-agent")
    print(f"  Evento con provenance='my-agent': {ok} ({reason})")

    ok, reason = guard.should_process("file.txt", provenance="external-system")
    print(f"  Evento con provenance='external-system': {ok} ({reason})")

    # Capa 2: Cooldown
    print("\n--- Capa 2: Cooldown ---")
    ok, reason = guard.should_process("same-file.txt")
    print(f"  Primer evento de same-file.txt: {ok} ({reason})")

    ok, reason = guard.should_process("same-file.txt")
    print(f"  Segundo evento inmediato: {ok} ({reason})")

    # Capa 3: Self-authored
    print("\n--- Capa 3: Self-Authored ---")
    guard.register_output("output.txt")
    print("  Registrado output.txt como self-authored")

    ok, reason = guard.should_process("output.txt")
    print(f"  Evento de output.txt: {ok} ({reason})")

    ok, reason = guard.should_process("other-file.txt")
    print(f"  Evento de other-file.txt: {ok} ({reason})")

    # Capa 4: Rate limit (ya consumimos 3 de 3)
    print("\n--- Capa 4: Rate Limit ---")
    ok, reason = guard.should_process("new-file.txt")
    print(f"  4to evento en el minuto: {ok} ({reason})")

    # Stats
    print(f"\n--- Stats ---")
    stats = guard.get_stats()
    print(f"  Total: {stats['total']}")
    print(f"  Bloqueados: {stats['blocked']}")
    print(f"  Pasaron: {stats['passed']}")


if __name__ == "__main__":
    demo()
