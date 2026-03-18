# Pattern 04: Human-in-the-Loop (HITL)

## Problema

Un agente autonomo necesita aprobacion humana para acciones criticas (deploys, push a git, operaciones destructivas). La aprobacion debe ser:
- Interactiva (no esperar un email)
- Con timeout (no bloquear el agente indefinidamente)
- Con rate limiting (evitar flood de aprobaciones)
- Bidireccional (el humano tambien puede enviar comandos al agente)

## Solucion

Un gateway HITL que actua como router entre el policy engine y el canal de comunicacion (Telegram, Slack, etc.):

```
  Policy Engine
       |
       | Decision = HITL_REQUIRED
       v
  +----+----+
  |  HITL   |
  | Gateway |
  +----+----+
       |
       +---- AUTO_APPROVE ------> Ejecutar
       |
       +---- BLOCKED -----------> Rechazar
       |
       +---- HITL_REQUIRED -----> Enviar solicitud
                                       |
                              +--------+--------+
                              |  Chat Interface  |
                              | (Telegram/Slack) |
                              +--------+--------+
                                       |
                              +--------+--------+
                              | Inline buttons:  |
                              | [Aprobar]        |
                              | [Rechazar]       |
                              +--------+--------+
                                       |
                              timeout? -> Rechazar
                              approved -> Ejecutar
```

## Codigo clave

```python
async def route_decision(db, job_id, decision, reason, bot=None):
    """Router de decisiones HITL."""

    if decision == Decision.AUTO_APPROVE:
        return True

    if decision == Decision.BLOCKED:
        return False

    # HITL_REQUIRED
    if bot is None:
        # Sin bot configurado: auto-approve (modo dev)
        return True

    # Enviar al canal y esperar respuesta
    approved = await bot.request_approval(job_id, reason)
    return approved


class HITLBot:
    """Bot para aprobaciones interactivas."""

    def __init__(self, timeout=1800, max_approvals_per_hour=10):
        self.timeout = timeout
        self.max_per_hour = max_approvals_per_hour
        self._pending: dict[str, asyncio.Event] = {}
        self._decisions: dict[str, bool] = {}
        self._approval_timestamps: list[float] = []

    async def request_approval(self, job_id, reason) -> bool:
        # Rate limit check
        now = time.monotonic()
        recent = [t for t in self._approval_timestamps if now - t < 3600]
        if len(recent) >= self.max_per_hour:
            return False  # Too many approvals

        # Create wait event
        event = asyncio.Event()
        self._pending[job_id] = event

        # Send approval request with inline buttons
        await self._send_approval_request(job_id, reason)

        try:
            # Wait for response or timeout
            await asyncio.wait_for(event.wait(), timeout=self.timeout)
        except asyncio.TimeoutError:
            return False
        finally:
            self._pending.pop(job_id, None)

        result = self._decisions.pop(job_id, False)
        if result:
            self._approval_timestamps.append(now)
        return result

    async def _handle_callback(self, action, job_id):
        """Handler para cuando el humano presiona un boton."""
        approved = action == "approve"
        self._decisions[job_id] = approved

        event = self._pending.get(job_id)
        if event:
            event.set()
```

## Componentes del pattern

### 1. HITL Gateway
Router que decide si enviar al humano o no. Nunca toma decisiones de seguridad por si mismo.

### 2. Approval Request
Mensaje con botones inline. Incluye: job_id, razon, timeout restante.

### 3. Timeout Enforcement
Si el humano no responde en N segundos, se rechaza automaticamente. Evita jobs colgados.

### 4. Rate Limiting
Maximo N aprobaciones por hora. Evita que un agente "hiperactivo" sature al humano con solicitudes.

### 5. Bidirectional Commands
El humano puede enviar comandos al agente, no solo responder aprobaciones:
- `/kill` - Activar kill switch (parar todo)
- `/resume` - Reanudar
- `/status` - Ver estado del agente
- `/tarea <texto>` - Crear tarea manualmente

## Cuando usarlo

- Agente con acceso a operaciones destructivas o irreversibles
- Acciones que afectan sistemas de produccion
- Cuando necesitas audit trail de quien aprobo que
- Agentes que manejan datos sensibles

## Cuando NO usarlo

- Agente que solo lee y reporta (no necesita aprobacion)
- Acciones que deben ser instantaneas (latencia inaceptable)
- Si no hay un humano disponible 24/7 (usa auto-approve con guardrails)

## Variaciones

1. **Multi-approver**: Requiere aprobacion de N personas antes de ejecutar
2. **Escalation**: Si timeout, escalar a otro canal (email, SMS)
3. **Auto-approve con threshold**: Aprobar automaticamente si el riesgo es bajo (evaluado por reglas, no LLM)
4. **Approval with context**: Enviar diff, output preview, o costo estimado junto con la solicitud
5. **Slack/Discord**: Mismos principios, diferente adapter

## Conceptos relacionados

- [Deterministic Policy Engine](../03-deterministic-policy-engine/) - Quien decide que necesita HITL
- [Job Queue State Machine](../05-job-queue-state-machine/) - Estado `waiting_hitl`
