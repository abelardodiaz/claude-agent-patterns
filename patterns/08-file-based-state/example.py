"""File-Based State Management - Ejemplo minimo.

Demuestra como leer, actualizar y resumir estado desde archivos Markdown.

Ejecutar:
    python example.py
"""

import re
import tempfile
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class PhaseStatus:
    name: str
    status: str
    tasks: list[tuple[bool, str]] = field(default_factory=list)

    @property
    def progress(self) -> str:
        if not self.tasks:
            return self.status
        done = sum(1 for d, _ in self.tasks if d)
        total = len(self.tasks)
        return f"{done}/{total}"

    @property
    def current_task(self) -> str | None:
        for done, desc in self.tasks:
            if not done:
                return desc
        return None


class SessionManager:
    """Manager para context session files."""

    def __init__(self, session_dir: str = ".sessions"):
        self.session_dir = Path(session_dir)
        self.session_dir.mkdir(parents=True, exist_ok=True)

    def create_session(self, name: str, content: str) -> Path:
        """Crear un nuevo session file."""
        path = self.session_dir / f"{name}.md"
        path.write_text(content, encoding="utf-8")
        return path

    def read_session(self, path: str | Path) -> dict:
        """Leer un session file y extraer estado."""
        content = Path(path).read_text(encoding="utf-8")

        # Status global
        status_match = re.search(r'\*\*Status\*\*:\s*(.+)', content)
        global_status = status_match.group(1).strip() if status_match else "Unknown"

        # Fases
        phases = []
        phase_blocks = re.split(r'(?=## Phase \d+)', content)

        for block in phase_blocks:
            header = re.match(r'## Phase (\d+):\s*(.+)', block)
            if not header:
                continue

            phase_num = header.group(1)
            phase_name = header.group(2).strip()

            # Status de la fase
            status_match = re.search(r'### Status:\s*\[?([\w\s]+)\]?', block)
            phase_status = status_match.group(1).strip() if status_match else "Unknown"

            # Tasks (checkboxes)
            tasks = []
            for task_match in re.finditer(r'- \[([ x])\] (.+)', block):
                done = task_match.group(1) == "x"
                desc = task_match.group(2).strip()
                tasks.append((done, desc))

            phases.append(PhaseStatus(
                name=f"Phase {phase_num}: {phase_name}",
                status=phase_status,
                tasks=tasks,
            ))

        return {
            "status": global_status,
            "phases": phases,
        }

    def update_task(self, path: str | Path, task_desc: str, done: bool = True) -> None:
        """Marcar un task como completado/pendiente."""
        content = Path(path).read_text(encoding="utf-8")

        if done:
            old = f"- [ ] {task_desc}"
            new = f"- [x] {task_desc}"
        else:
            old = f"- [x] {task_desc}"
            new = f"- [ ] {task_desc}"

        if old not in content:
            print(f"  [warning] Task no encontrado: '{task_desc}'")
            return

        content = content.replace(old, new, 1)
        Path(path).write_text(content, encoding="utf-8")

    def update_phase_status(self, path: str | Path, phase_num: int, new_status: str) -> None:
        """Actualizar el status de una fase."""
        content = Path(path).read_text(encoding="utf-8")

        # Buscar y reemplazar el status de la fase
        pattern = rf'(## Phase {phase_num}:.*?\n### Status:\s*)\[?[\w\s]+\]?'
        replacement = rf'\g<1>{new_status}'
        content = re.sub(pattern, replacement, content, count=1)

        Path(path).write_text(content, encoding="utf-8")

    def print_summary(self, path: str | Path) -> None:
        """Imprimir resumen del estado."""
        state = self.read_session(path)

        print(f"\n  Status global: {state['status']}")
        print(f"  Fases: {len(state['phases'])}")
        print()

        for phase in state["phases"]:
            current = phase.current_task
            marker = " <-- CURRENT" if current and phase.status == "In Progress" else ""
            print(f"  {phase.name} [{phase.status}] ({phase.progress}){marker}")

            for done, desc in phase.tasks:
                check = "x" if done else " "
                arrow = " <--" if desc == current and not done else ""
                print(f"    [{check}] {desc}{arrow}")


EXAMPLE_SESSION = """# Advanced Search - Context & Planning

## Feature Overview
Implementar busqueda avanzada con filtros multiples y resultados paginados.

## Plan Status
**Status**: In Progress
**Created**: 2025-01-15
**Last Updated**: 2025-01-16 14:30

## Phase 1: Research & Design

### Status: Completed

- [x] QA criteria validator
- [x] Backend architect
- [x] Frontend developer
- [x] UI architect

## Phase 2: Testing Strategies

### Status: Completed

- [x] Backend test plan
- [x] Frontend test plan

## Phase 3: Implementation

### Status: In Progress

- [x] Backend models + migrations
- [x] Backend services + APIs
- [ ] Frontend components
- [ ] Frontend integration
- [ ] Integration tests

## Phase 4: Validation

### Status: Pending

- [ ] QA criteria re-check
- [ ] UI/UX review
"""


def demo():
    """Demostrar file-based state management."""
    print("=== File-Based State Management Demo ===")

    # Crear directorio temporal para la demo
    with tempfile.TemporaryDirectory() as tmpdir:
        manager = SessionManager(tmpdir)

        # Crear session
        path = manager.create_session("search", EXAMPLE_SESSION)
        print(f"\n--- Session creada: {path.name} ---")

        # Leer estado actual
        print("\n--- Estado actual ---")
        manager.print_summary(path)

        # Simular progreso: completar "Frontend components"
        print("\n--- Actualizando: Frontend components -> done ---")
        manager.update_task(path, "Frontend components", done=True)
        manager.print_summary(path)

        # Completar otra task
        print("\n--- Actualizando: Frontend integration -> done ---")
        manager.update_task(path, "Frontend integration", done=True)
        manager.print_summary(path)

        # Verificar que el archivo se puede leer despues de updates
        state = manager.read_session(path)
        phase3 = [p for p in state["phases"] if "3" in p.name][0]
        remaining = sum(1 for done, _ in phase3.tasks if not done)
        print(f"\n  Tasks restantes en Phase 3: {remaining}")


if __name__ == "__main__":
    demo()
