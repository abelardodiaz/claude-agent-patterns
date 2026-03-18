"""Deterministic Policy Engine - Ejemplo minimo.

Motor de politicas CBAC sin LLM para agentes autonomos.

Ejecutar:
    python example.py
"""

from enum import Enum
from fnmatch import fnmatch
from dataclasses import dataclass, field


class Decision(str, Enum):
    AUTO_APPROVE = "auto_approve"
    HITL_REQUIRED = "hitl_required"
    BLOCKED = "blocked"


@dataclass
class ExecutePolicy:
    allowed: list[str] = field(default_factory=list)
    blocked: list[str] = field(default_factory=list)


@dataclass
class GitPolicy:
    commit: str = "auto_approve"
    push: str = "hitl_required"
    merge: str = "hitl_required"


@dataclass
class Capabilities:
    read: list[str] = field(default_factory=list)
    write: list[str] = field(default_factory=list)
    execute: ExecutePolicy = field(default_factory=ExecutePolicy)
    hitl_required: list[str] = field(default_factory=list)


def evaluate(
    action: str,
    capabilities: Capabilities,
    git_policy: GitPolicy | None = None,
) -> tuple[Decision, str]:
    """Evaluar una accion contra las capabilities.

    Retorna (decision, reason). Puramente determinista, sin LLM.
    """
    # Check HITL patterns (substring match)
    for pattern in capabilities.hitl_required:
        if pattern in action or action in pattern:
            return Decision.HITL_REQUIRED, f"matches hitl pattern: {pattern}"

    # Git actions
    if git_policy and action.startswith("git "):
        result = _evaluate_git(action, git_policy)
        if result is not None:
            return result

    # Command execution
    if action.startswith("execute:"):
        cmd = action.split(":", 1)[1].strip()
        return _evaluate_command(cmd, capabilities.execute)

    # Path access
    if action.startswith("read:"):
        path = action.split(":", 1)[1].strip()
        return _evaluate_path(path, capabilities.read, "read")

    if action.startswith("write:"):
        path = action.split(":", 1)[1].strip()
        return _evaluate_path(path, capabilities.write, "write")

    return Decision.AUTO_APPROVE, "no restriction"


def _evaluate_git(
    action: str, git_policy: GitPolicy
) -> tuple[Decision, str] | None:
    """Evaluar acciones de git."""
    if "push" in action:
        if git_policy.push == "hitl_required":
            return Decision.HITL_REQUIRED, "git push requires approval"
        elif git_policy.push == "blocked":
            return Decision.BLOCKED, "git push is blocked"

    if "merge" in action:
        if git_policy.merge == "hitl_required":
            return Decision.HITL_REQUIRED, "git merge requires approval"
        elif git_policy.merge == "blocked":
            return Decision.BLOCKED, "git merge is blocked"

    if "commit" in action:
        if git_policy.commit == "auto_approve":
            return Decision.AUTO_APPROVE, "git commit auto-approved"
        elif git_policy.commit == "hitl_required":
            return Decision.HITL_REQUIRED, "git commit requires approval"

    return None


def _evaluate_command(
    cmd: str, execute_policy: ExecutePolicy
) -> tuple[Decision, str]:
    """Evaluar un comando contra listas de allowed/blocked."""
    base_cmd = cmd.split()[0] if cmd.strip() else cmd

    # Blocked wins over allowed
    for blocked in execute_policy.blocked:
        if base_cmd == blocked or cmd.startswith(blocked):
            return Decision.BLOCKED, f"'{base_cmd}' is in blocked list"

    for allowed in execute_policy.allowed:
        if base_cmd == allowed or cmd.startswith(allowed):
            return Decision.AUTO_APPROVE, f"'{base_cmd}' is in allowed list"

    # Not in any list -> HITL
    return Decision.HITL_REQUIRED, f"'{base_cmd}' not in allowed list"


def _evaluate_path(
    path: str, patterns: list[str], access_type: str
) -> tuple[Decision, str]:
    """Evaluar un path contra glob patterns."""
    for pattern in patterns:
        if fnmatch(path, pattern):
            return Decision.AUTO_APPROVE, f"{access_type} matches: {pattern}"

    return Decision.BLOCKED, f"{access_type} path not allowed"


def demo():
    """Demostrar el policy engine con diferentes acciones."""

    caps = Capabilities(
        read=[
            "/home/user/projects/**",
            "/opt/my-agent/**",
        ],
        write=[
            "/opt/my-agent/output/**",
            "/tmp/agent-workspace/**",
        ],
        execute=ExecutePolicy(
            allowed=["git", "python", "npm", "pytest", "ruff"],
            blocked=["rm", "sudo", "apt", "curl", "wget", "docker"],
        ),
        hitl_required=[
            "git push",
            "git merge",
            "file delete outside /tmp",
        ],
    )

    git_pol = GitPolicy(
        commit="auto_approve",
        push="hitl_required",
        merge="hitl_required",
    )

    # Acciones de prueba
    test_actions = [
        "execute:python script.py",
        "execute:rm -rf /important",
        "execute:curl https://example.com",
        "execute:unknown-tool",
        "git commit -m 'fix bug'",
        "git push origin main",
        "git merge feature-branch",
        "read:/home/user/projects/app/main.py",
        "read:/etc/passwd",
        "write:/opt/my-agent/output/result.txt",
        "write:/etc/nginx/nginx.conf",
    ]

    print("=== Policy Engine Demo ===\n")
    for action in test_actions:
        decision, reason = evaluate(action, caps, git_pol)
        icon = {
            Decision.AUTO_APPROVE: "[OK]",
            Decision.HITL_REQUIRED: "[??]",
            Decision.BLOCKED: "[XX]",
        }[decision]
        print(f"  {icon} {action}")
        print(f"       -> {decision.value}: {reason}")
        print()


if __name__ == "__main__":
    demo()
