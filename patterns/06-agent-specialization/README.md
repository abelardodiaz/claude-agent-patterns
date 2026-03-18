# Pattern 06: Agent Specialization

## Problema

Cuando un proyecto necesita multiples "expertos" (arquitecto, developer, QA, etc.), un solo agente generalista produce resultados mediocres en cada area. Necesitas que cada agente:
- Tenga un dominio claro y acotado
- Sepa que NO puede hacer (limitaciones explicitas)
- Pueda delegar a otros agentes cuando algo esta fuera de su scope
- Produzca output estandarizado que otros agentes puedan consumir

## Solucion

Un template estandarizado para definir agentes especializados como archivos Markdown. Cada agente tiene:

```
+----------------------------------+
| Agent: backend-architect         |
+----------------------------------+
| Dominio:                         |
|   - Diseno de APIs               |
|   - Modelos de datos             |
|   - Arquitectura de servicios    |
+----------------------------------+
| Limitaciones:                    |
|   - NO implementa frontend      |
|   - NO decide UI/UX             |
|   - NO hace testing E2E         |
+----------------------------------+
| Cross-references:                |
|   -> frontend-developer          |
|   -> qa-criteria-validator       |
|   -> backend-test-architect      |
+----------------------------------+
| Output:                          |
|   - Decisiones arquitectonicas   |
|   - Modelos y schemas            |
|   - API contracts                |
+----------------------------------+
```

## Template estandarizado

```markdown
# {Nombre del Agente}

## Rol
[Descripcion de 1-2 oraciones del proposito del agente]

## Dominio
- [Area de expertise 1]
- [Area de expertise 2]
- [Area de expertise 3]

## Stack
- [Tecnologia 1]: [Version y uso]
- [Tecnologia 2]: [Version y uso]

## Responsabilidades
1. [Tarea principal 1]
2. [Tarea principal 2]
3. [Tarea principal 3]

## Limitaciones (CRITICO)
- NO [cosa que este agente no debe hacer]
- NO [otra cosa fuera de scope]
- NO [tercera limitacion]
- Delegar a [{otro-agente}] cuando [condicion]

## Cross-References
- [{agente-1}]: Para [contexto]
- [{agente-2}]: Para [contexto]

## Output esperado
### Para investigacion/diseno:
- [Tipo de documento 1]
- [Tipo de documento 2]

### Para implementacion:
- [Tipo de artefacto 1]
- [Tipo de artefacto 2]

## Formato de delegacion
Al delegar trabajo a otro agente, usar:
  Agente: {nombre}
  Tarea: {descripcion concisa}
  Contexto: {archivo de contexto o referencia}
  Output esperado: {que debe producir}
```

## Por que funciona

1. **Limitaciones explicitas** evitan que un agente "se salga de su carril". Sin esto, el agente de backend termina opinando sobre UI.

2. **Cross-references** crean una red de delegacion. El arquitecto sabe que cuando necesita testing, debe pedirlo al QA validator.

3. **Output estandarizado** permite que un agente consuma el output de otro sin ambiguedad.

4. **Dominio acotado** mejora la calidad: un agente que solo piensa en arquitectura de backend produce mejores decisiones que uno generalista.

## Ejemplo de red de agentes

```
                    +------------------+
                    |  qa-criteria-    |
                    |  validator       |
                    +--------+---------+
                             ^
                             |
  +-----------+    +---------+--------+    +------------------+
  | shadcn-ui |<-->| hexagonal-       |<-->| backend-test-    |
  | architect |    | backend-architect|    | architect        |
  +-----------+    +---------+--------+    +------------------+
       ^                     ^
       |                     |
  +----+------+    +---------+--------+
  | frontend- |    | frontend-test-   |
  | developer |    | engineer         |
  +-----------+    +------------------+
```

## Cuando usarlo

- Proyectos que requieren multiples areas de expertise
- Cuando la calidad importa mas que la velocidad
- Features complejas que cruzan boundaries (frontend + backend + testing)
- Equipos que quieren un workflow de "research first, implement later"

## Cuando NO usarlo

- Tareas simples que un solo agente resuelve bien
- Prototipos rapidos donde la calidad no es prioridad
- Si no tienes un workflow para coordinar los agentes (ver Pattern 07)

## Variaciones

1. **Dynamic agents**: Generar definiciones de agentes on-the-fly basado en el proyecto
2. **Hierarchical**: Agente coordinator que decide que especialistas invocar
3. **Peer review**: Agentes que revisan el output de otros antes de integrarlo
4. **Domain-specific**: Adaptar el template para tu dominio (ML, devops, mobile, etc.)

## Conceptos relacionados

- [Hybrid Workflow](../07-hybrid-workflow/) - Como coordinar los agentes
- [File-Based State](../08-file-based-state/) - Como persistir el estado del workflow
