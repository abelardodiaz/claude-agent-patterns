"""Human-in-the-Loop (HITL) - Ejemplo minimo.

Simula el flujo de aprobacion HITL usando stdin en lugar de Telegram.

Ejecutar:
    python example.py
"""

import asyncio
import sys
import time
from enum import Enum


class Decision(str, Enum):
    AUTO_APPROVE = "auto_approve"
    HITL_REQUIRED = "hitl_required"
    BLOCKED = "blocked"


class ConsoleHITL:
    """HITL via stdin (simulando Telegram/Slack)."""

    def __init__(self, timeout: int = 30, max_approvals_per_hour: int = 10):
        self.timeout = timeout
        self.max_per_hour = max_approvals_per_hour
        self._approval_timestamps: list[float] = []
        self._stats = {"requested": 0, "approved": 0, "rejected": 0, "timeout": 0}

    async def request_approval(self, job_id: str, reason: str) -> bool:
        """Solicitar aprobacion al humano."""
        self._stats["requested"] += 1

        # Rate limit check
        now = time.monotonic()
        recent = [t for t in self._approval_timestamps if now - t < 3600]
        if len(recent) >= self.max_per_hour:
            print(f"  [HITL] Rate limit alcanzado ({len(recent)}/{self.max_per_hour} por hora)")
            self._stats["rejected"] += 1
            return False

        print(f"\n  [HITL] Aprobacion requerida")
        print(f"  Job: {job_id}")
        print(f"  Razon: {reason}")
        print(f"  Timeout: {self.timeout}s")

        # En produccion esto seria un inline button de Telegram
        # Aqui usamos stdin
        try:
            response = await asyncio.wait_for(
                self._ask_user(), timeout=self.timeout
            )
        except asyncio.TimeoutError:
            print(f"  [HITL] Timeout - rechazado automaticamente")
            self._stats["timeout"] += 1
            return False

        approved = response.lower().startswith("s") or response.lower().startswith("y")

        if approved:
            self._approval_timestamps.append(now)
            self._stats["approved"] += 1
            print(f"  [HITL] -> APROBADO")
        else:
            self._stats["rejected"] += 1
            print(f"  [HITL] -> RECHAZADO")

        return approved

    async def _ask_user(self) -> str:
        """Leer input del usuario (async-compatible)."""
        loop = asyncio.get_event_loop()
        print("  Aprobar? (s/n): ", end="", flush=True)
        return await loop.run_in_executor(None, sys.stdin.readline)


async def route_decision(
    job_id: str,
    decision: Decision,
    reason: str,
    bot: ConsoleHITL | None = None,
) -> bool:
    """Router de decisiones HITL.

    AUTO_APPROVE -> True
    BLOCKED -> False
    HITL_REQUIRED -> preguntar al humano
    """
    if decision == Decision.AUTO_APPROVE:
        print(f"  [router] AUTO_APPROVE: {reason}")
        return True

    if decision == Decision.BLOCKED:
        print(f"  [router] BLOCKED: {reason}")
        return False

    # HITL_REQUIRED
    if bot is None:
        print(f"  [router] HITL sin bot -> auto-approve (dev mode)")
        return True

    return await bot.request_approval(job_id, reason)


async def demo():
    """Demostrar el flujo HITL."""
    bot = ConsoleHITL(timeout=15, max_approvals_per_hour=5)

    # Acciones simuladas
    actions = [
        ("job-001", Decision.AUTO_APPROVE, "python script.py is allowed"),
        ("job-002", Decision.BLOCKED, "rm is in blocked list"),
        ("job-003", Decision.HITL_REQUIRED, "git push requires approval"),
        ("job-004", Decision.HITL_REQUIRED, "unknown command: deploy.sh"),
    ]

    print("=== HITL Demo ===\n")

    for job_id, decision, reason in actions:
        print(f"--- {job_id}: {decision.value} ---")
        result = await route_decision(job_id, decision, reason, bot)
        print(f"  Resultado final: {'EJECUTAR' if result else 'NO EJECUTAR'}\n")

    print(f"\nStats: {bot._stats}")


if __name__ == "__main__":
    asyncio.run(demo())
