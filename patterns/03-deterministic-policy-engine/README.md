# Pattern 03: Deterministic Policy Engine

## Problema

Un agente autonomo necesita decidir que puede hacer y que no. Pero usar el LLM para cada decision de seguridad es:
- Lento (cada evaluacion = llamada API)
- Costoso
- No determinista (puede dar respuestas diferentes para la misma pregunta)
- Inseguro (vulnerable a prompt injection)

## Solucion

Un policy engine determinista basado en Capability-Based Access Control (CBAC). Sin LLM. Evalua acciones contra reglas fijas y produce uno de tres resultados:

```
AUTO_APPROVE  ->  Ejecutar sin preguntar
HITL_REQUIRED ->  Pedir aprobacion humana
BLOCKED       ->  Rechazar siempre
```

## Diagrama

```
  Action (ej: "git push origin main")
         |
         v
  +------+------+
  |  HITL check |  "Esta en la lista de hitl_required?"
  +------+------+
         |
    no   |   si -> HITL_REQUIRED
         v
  +------+------+
  |  Git policy |  "Es accion de git?"
  +------+------+
         |
    no   |   si -> evaluate per-action policy
         v
  +------+------+
  | Execute chk |  "Es un comando?"
  +------+------+
         |
    no   |   si -> blocked list? BLOCKED
         v              allowed list? AUTO_APPROVE
  +------+------+        neither? HITL_REQUIRED
  |  Path check |
  +------+------+
         |
  match? | AUTO_APPROVE
  no     | BLOCKED
         v
  AUTO_APPROVE (default for unmatched)
```

## Codigo clave

```python
from enum import Enum
from fnmatch import fnmatch

class Decision(str, Enum):
    AUTO_APPROVE = "auto_approve"
    HITL_REQUIRED = "hitl_required"
    BLOCKED = "blocked"

def evaluate(action, capabilities, git_policy=None):
    """Evaluar accion contra capabilities. Sin LLM."""

    # HITL patterns: substring match
    for pattern in capabilities.hitl_required:
        if pattern in action or action in pattern:
            return Decision.HITL_REQUIRED, f"matches: {pattern}"

    # Git policy
    if git_policy and action.startswith("git "):
        return _evaluate_git(action, git_policy)

    # Command execution
    if action.startswith("execute:"):
        cmd = action.split(":", 1)[1].strip()
        return _evaluate_command(cmd, capabilities)

    # Path access
    if action.startswith("read:") or action.startswith("write:"):
        access, path = action.split(":", 1)
        patterns = capabilities.read if access == "read" else capabilities.write
        return _evaluate_path(path.strip(), patterns)

    return Decision.AUTO_APPROVE, "no restriction"

def _evaluate_command(cmd, capabilities):
    base_cmd = cmd.split()[0]

    # Blocked wins over allowed
    for blocked in capabilities.execute.blocked:
        if base_cmd == blocked or cmd.startswith(blocked):
            return Decision.BLOCKED, f"'{base_cmd}' is blocked"

    for allowed in capabilities.execute.allowed:
        if base_cmd == allowed or cmd.startswith(allowed):
            return Decision.AUTO_APPROVE, f"'{base_cmd}' is allowed"

    # Not in any list -> require human approval
    return Decision.HITL_REQUIRED, f"'{base_cmd}' not in allowed list"

def _evaluate_path(path, patterns):
    for pattern in patterns:
        if fnmatch(path, pattern):
            return Decision.AUTO_APPROVE, f"matches: {pattern}"
    return Decision.BLOCKED, "no matching pattern"
```

## Configuracion (YAML)

```yaml
capabilities:
  read:
    - /home/user/projects/**
    - /opt/my-agent/**
  write:
    - /opt/my-agent/output/**
    - /tmp/agent-workspace/**
  execute:
    allowed: [git, python, npm, pytest, ruff]
    blocked: [rm, sudo, apt, curl, wget, docker]
  hitl_required:
    - git push
    - git merge
    - file delete outside /tmp

git_policy:
  commit: auto_approve
  push: hitl_required
  merge: hitl_required
```

## Principios de diseno

1. **Blocked wins over allowed**: Si un comando esta en ambas listas, se bloquea
2. **Unknown = HITL**: Si algo no esta en ninguna lista, pedir aprobacion
3. **Glob patterns para paths**: fnmatch permite `**` para directorios recursivos
4. **Substring match para HITL**: Simple y predecible
5. **Separation of concerns**: Policy decide, executor ejecuta. Nunca al reves.

## Cuando usarlo

- Agente con acceso a filesystem y/o comandos del sistema
- Necesitas un audit trail de decisiones
- Las reglas de seguridad son fijas y no cambian por contexto
- Quieres que el agente no dependa del LLM para seguridad

## Variaciones

1. **RBAC**: Agrega roles de usuario para diferentes niveles de acceso
2. **Time-based**: Politicas que cambian segun hora del dia
3. **Context-aware**: Combina con el LLM para casos ambiguos (pero el engine tiene ultima palabra)
4. **Audit-only**: Mode donde todo se aprueba pero se logea la decision

## Conceptos relacionados

- [Human-in-the-Loop](../04-human-in-the-loop/) - Donde van las decisiones HITL_REQUIRED
- [Always-On Event Loop](../01-always-on-event-loop/) - Donde se integra el engine
