# Pattern 07: Hybrid Parallel-Sequential Workflow

## Problema

Al coordinar multiples agentes especializados, algunas tareas se pueden ejecutar en paralelo (research) pero otras deben ser secuenciales (implementacion depende de diseno). Necesitas un workflow que:
- Maximice paralelismo donde sea posible
- Imponga orden donde sea necesario
- Sea visible (saber en que fase estas)
- Sea resumable (sobreviva interrupciones)

## Solucion

Un workflow de fases donde cada fase tiene su propia estrategia de ejecucion:

```
Fase 0: Feature Request
  |
  v
Fase 1: Research & Design        [PARALELO]
  |  +-- QA Criteria Validator
  |  +-- Backend Architect
  |  +-- Frontend Developer
  |  +-- UI Architect
  |
  v
Fase 2: Testing Strategies       [PARALELO]
  |  +-- Backend Test Architect
  |  +-- Frontend Test Engineer
  |
  v
Fase 3: Implementation           [SECUENCIAL]
  |  1. Backend models + migrations
  |  2. Backend services + APIs
  |  3. Frontend components
  |  4. Frontend integration
  |
  v
Fase 4: Validation               [PARALELO]
  |  +-- QA Criteria re-check
  |  +-- UI/UX review
  |
  v
Fase 5: Deployment                [SECUENCIAL]
     1. Staging deploy + test
     2. Production deploy
```

## Por que hibrido?

| Fase | Tipo | Razon |
|------|------|-------|
| Research | Paralelo | Los agentes investigan independientemente |
| Testing strategies | Paralelo | Backend y frontend testing son independientes |
| Implementation | Secuencial | Frontend depende de APIs del backend |
| Validation | Paralelo | QA y UX review son independientes |
| Deployment | Secuencial | Staging antes de produccion |

## Coordinacion via Context Session

El estado del workflow se mantiene en un archivo de "context session" (ver [Pattern 08](../08-file-based-state/)):

```markdown
# Feature: Advanced Search

## Plan Status
Status: Implementation
Created: 2025-01-15
Last Updated: 2025-01-16 14:30

## Phase 1: Research & Design
### Status: Completed
- [x] qa-criteria-validator -> criteria.md
- [x] backend-architect -> architecture.md
- [x] frontend-developer -> components.md
- [x] ui-architect -> ui-design.md

## Phase 3: Implementation
### Status: In Progress
- [x] Backend models + migrations
- [x] Backend services + APIs
- [ ] Frontend components        <-- CURRENT
- [ ] Frontend integration
```

## Timeline tipico

```
   t=0h        t=4h        t=8h       t=12h      t=16h
    |           |           |          |          |
    v           v           v          v          v
   [Request] [Research]  [Testing] [Implement] [Validate]
              4 agents    2 agents   Sequential  2 agents
              parallel    parallel    1-by-1     parallel
              ~2-4h       ~1-2h      ~4-6h      ~1-2h
```

## Reglas del workflow

1. **No saltar fases**: Implementacion NO empieza hasta que Research este completo
2. **Deliverables como gates**: Cada fase produce documentos que son input de la siguiente
3. **Re-check on change**: Si algo cambia en Phase 1, re-evaluar impacto en Phase 3
4. **Context session = source of truth**: No depender de conversation history

## Cuando usarlo

- Features complejas que cruzan multiples dominios
- Equipos que valoran "research first, implement later"
- Proyectos donde la calidad justifica el overhead de coordinacion
- Cuando multiples especialistas agregan valor real

## Cuando NO usarlo

- Bugs simples o cambios de una linea
- Prototipos donde la velocidad importa mas que la calidad
- Cuando solo necesitas un tipo de expertise

## Variaciones

1. **Pipeline**: Cada fase produce un artefacto que alimenta la siguiente sin intervencion humana
2. **Kanban**: Sin fases fijas, cada agente toma el siguiente item de la cola
3. **Iterative**: Ciclos cortos de research-implement-validate en vez de fases largas
4. **Human gates**: Aprobacion humana requerida entre fases

## Conceptos relacionados

- [Agent Specialization](../06-agent-specialization/) - Los agentes que ejecutan cada fase
- [File-Based State](../08-file-based-state/) - Como persistir el estado del workflow
