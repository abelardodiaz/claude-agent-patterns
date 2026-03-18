# Claude Agent Patterns

**Patterns de produccion para agentes IA autonomos con Claude Code.**

> Production patterns for autonomous AI agents with Claude Code.

---

## Que es esto?

Una coleccion de 8 patterns extraidos de agentes IA reales en produccion. Cada pattern incluye documentacion detallada, diagramas ASCII y ejemplos funcionales que puedes copiar y adaptar.

Estos patterns resuelven problemas concretos que aparecen cuando construyes agentes que:
- Corren 24/7 como daemons
- Toman decisiones sin supervision humana constante
- Necesitan proteccion contra loops infinitos
- Requieren aprobacion humana para acciones criticas
- Coordinan multiples agentes especializados

## Patterns

| # | Pattern | Origen | Descripcion |
|---|---------|--------|-------------|
| 01 | [Always-On Event Loop](patterns/01-always-on-event-loop/) | Daemon | Daemon asyncio con multiples fuentes de eventos y graceful shutdown |
| 02 | [Anti-Recursion Guard](patterns/02-anti-recursion-guard/) | Daemon | 4 capas de proteccion contra loops infinitos |
| 03 | [Deterministic Policy Engine](patterns/03-deterministic-policy-engine/) | Daemon | Control de acceso sin LLM (CBAC) |
| 04 | [Human-in-the-Loop](patterns/04-human-in-the-loop/) | Daemon | Aprobacion interactiva con timeout |
| 05 | [Job Queue State Machine](patterns/05-job-queue-state-machine/) | Daemon | Cola con retry, backoff y dead letter queue |
| 06 | [Agent Specialization](patterns/06-agent-specialization/) | Multi-Agent | Agentes con dominio definido y template estandarizado |
| 07 | [Hybrid Workflow](patterns/07-hybrid-workflow/) | Multi-Agent | Workflow paralelo/secuencial con context sessions |
| 08 | [File-Based State](patterns/08-file-based-state/) | Multi-Agent | Estado persistente en archivos que sobrevive interrupciones |

## Ejemplos integrados

| Ejemplo | Patterns | Descripcion |
|---------|----------|-------------|
| [Minimal Daemon](examples/minimal-daemon/) | 01 + 02 + 05 | Daemon funcional minimo con event loop, anti-recursion y job queue |
| [Multi-Agent Project](examples/multi-agent-project/) | 06 + 07 + 08 | Setup multi-agente con workflow hibrido y state management |

## Por que estos patterns?

La mayoria de la documentacion sobre agentes IA se enfoca en el prompting o en frameworks abstractos. Pero cuando pones un agente en produccion, los problemas reales son:

- **Como evitar que el agente entre en un loop infinito?** (Pattern 02)
- **Como decidir que puede hacer sin preguntar?** (Pattern 03)
- **Como manejar errores sin perder trabajo?** (Pattern 05)
- **Como coordinar 10+ agentes sin caos?** (Patterns 06, 07, 08)

Estos patterns vienen de agentes corriendo en produccion real, no de demos.

## Como usar

1. **Navega** los patterns que te interesen
2. **Lee** el README de cada uno para entender problema, solucion y variaciones
3. **Copia** los `example.py` como punto de partida
4. **Adapta** a tu stack y necesidades

Los ejemplos usan solo la stdlib de Python (+ asyncio). No requieren dependencias externas.

## Stack

- **Python 3.12+** - asyncio para concurrencia
- **SQLite** - persistencia ligera (via aiosqlite en produccion)
- **Claude Code** - ejecucion headless de agentes

## Contribuir

Contribuciones bienvenidas. Si tienes patterns de agentes en produccion:

1. Fork el repo
2. Agrega tu pattern en `patterns/NN-nombre/`
3. Incluye README.md con: Problema, Solucion, Diagrama, Ejemplo
4. Asegurate que los ejemplos son ejecutables standalone
5. Abre un PR

## Licencia

MIT - ver [LICENSE](LICENSE)
