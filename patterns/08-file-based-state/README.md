# Pattern 08: File-Based State Management

## Problema

Los agentes IA pierden contexto entre sesiones. La conversation history no es confiable como fuente de verdad porque:
- Se trunca con contextos largos
- No es facilmente editable
- No es versionable (git)
- Se pierde si la sesion se interrumpe

## Solucion

Archivos de estado (context sessions) que actuan como source of truth persistente. El estado de cada feature/tarea se mantiene en un archivo Markdown con status explicito por fase.

```
+----------------------------------+
| Context Session File             |
| (.claude/sessions/feature.md)    |
+----------------------------------+
| - Feature overview               |
| - Requirements                   |
| - Plan status: IN_PROGRESS       |
| - Phase 1: COMPLETED             |
| - Phase 2: IN_PROGRESS           |
|   - [x] Task A                   |
|   - [ ] Task B  <-- CURRENT      |
|   - [ ] Task C                   |
| - Phase 3: PENDING               |
| - Decisions log                  |
| - Open questions                 |
+----------------------------------+
```

## Por que Markdown?

1. **Git-friendly**: Diffs claros, merge posible, historial completo
2. **Human-readable**: Cualquiera puede abrir y entender el estado
3. **Editable**: El humano puede corregir el estado manualmente
4. **No requiere infraestructura**: No necesitas Redis, Postgres, ni APIs
5. **LLM-friendly**: Los agentes leen y escriben Markdown nativamente

## Estructura recomendada

```
.claude/
  sessions/
    feature_search.md           # Estado del feature "search"
    feature_auth.md             # Estado del feature "auth"
    bug_fix_pagination.md       # Estado del bugfix
  doc/
    search/
      architecture.md           # Output del backend-architect
      criteria.md               # Output del qa-validator
      ui-design.md              # Output del ui-architect
  agents/
    backend-architect.md        # Definicion del agente
    frontend-developer.md       # Definicion del agente
```

## Principios de diseno

### 1. Status explicito
Cada fase tiene un status claro, no ambiguo:
- `Pending` - No ha empezado
- `In Progress` - Actualmente en trabajo
- `Completed` - Terminado
- `Blocked` - Esperando algo externo

### 2. Checkboxes como progreso
```markdown
### Phase 3: Implementation
- [x] Backend models
- [x] Backend services
- [ ] Frontend components    <-- CURRENT
- [ ] Integration tests
```

### 3. Decisions log
Cada decision arquitectonica se registra con rationale:
```markdown
### Decisions
1. **Usar PostgreSQL full-text search en vez de Elasticsearch**
   - Razon: El volumen de datos no justifica la complejidad
   - Trade-off: Menos features de search avanzado
   - Fecha: 2025-01-15
```

### 4. Deliverables como links
Cada output de un agente se referencia como archivo:
```markdown
### Phase 1 Deliverables:
- Backend architecture: `doc/search/architecture.md`
- QA criteria: `doc/search/criteria.md`
- UI design: `doc/search/ui-design.md`
```

## Codigo clave

```python
"""File-based state manager."""

import re
from pathlib import Path
from dataclasses import dataclass

@dataclass
class PhaseStatus:
    name: str
    status: str  # pending, in_progress, completed, blocked
    tasks: list[tuple[bool, str]]  # (done, description)

def read_session(path: str) -> dict:
    """Leer un context session file y extraer estado."""
    content = Path(path).read_text(encoding="utf-8")

    # Extraer status global
    status_match = re.search(r'\*\*Status\*\*:\s*(\w[\w\s]*)', content)
    global_status = status_match.group(1).strip() if status_match else "Unknown"

    # Extraer fases
    phases = []
    phase_pattern = r'## Phase (\d+):.*?\n### Status:\s*\[?([\w\s]+)\]?'
    for match in re.finditer(phase_pattern, content):
        phase_num = int(match.group(1))
        phase_status = match.group(2).strip()

        # Extraer tasks (checkboxes)
        section_start = match.end()
        next_phase = content.find("## Phase", section_start)
        section = content[section_start:next_phase] if next_phase > 0 else content[section_start:]

        tasks = []
        for task_match in re.finditer(r'- \[([ x])\] (.+)', section):
            done = task_match.group(1) == 'x'
            desc = task_match.group(2).strip()
            tasks.append((done, desc))

        phases.append(PhaseStatus(
            name=f"Phase {phase_num}",
            status=phase_status,
            tasks=tasks,
        ))

    return {
        "status": global_status,
        "phases": phases,
        "content": content,
    }

def update_task(path: str, task_desc: str, done: bool = True):
    """Marcar un task como completado en el session file."""
    content = Path(path).read_text(encoding="utf-8")
    old = f"- [ ] {task_desc}"
    new = f"- [x] {task_desc}"
    if not done:
        old, new = new, old
    content = content.replace(old, new)
    Path(path).write_text(content, encoding="utf-8")
```

## Cuando usarlo

- Workflows multi-fase con multiples agentes
- Cuando necesitas resumir trabajo despues de una interrupcion
- Cuando el humano quiere ver y editar el estado directamente
- Proyectos donde git tracking del estado es valioso

## Cuando NO usarlo

- Estado que cambia miles de veces por segundo (usa DB)
- Estado distribuido entre multiples maquinas (usa Redis)
- Si el estado es puramente interno al agente y no necesita ser visible

## Variaciones

1. **YAML frontmatter**: Metadata estructurada al inicio del archivo
2. **JSON state files**: Mas facil de parsear programaticamente
3. **Hybrid**: Markdown para humanos + JSON sidecar para maquinas
4. **Git-backed**: Auto-commit del state file en cada cambio

## Conceptos relacionados

- [Hybrid Workflow](../07-hybrid-workflow/) - El workflow que usa estos archivos
- [Agent Specialization](../06-agent-specialization/) - Los agentes que leen/escriben estado
