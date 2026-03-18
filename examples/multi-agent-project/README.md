# Ejemplo: Multi-Agent Project

Un setup multi-agente minimo que combina 3 patterns:

- **Pattern 06**: [Agent Specialization](../../patterns/06-agent-specialization/) - Agentes con dominio definido
- **Pattern 07**: [Hybrid Workflow](../../patterns/07-hybrid-workflow/) - Fases paralelas y secuenciales
- **Pattern 08**: [File-Based State](../../patterns/08-file-based-state/) - Estado persistente en archivos

## Estructura

```
multi-agent-project/
  agents/
    architect.md          # Agente: Backend Architect
    developer.md          # Agente: Frontend Developer
    qa.md                 # Agente: QA Validator
  context-session-template.md   # Template para nuevas features
  README.md               # Este archivo
```

## Como usar

### 1. Crear un context session para tu feature

Copia `context-session-template.md` y llena los campos:

```bash
cp context-session-template.md sessions/mi-feature.md
```

### 2. Fase de Research (paralelo)

Invoca cada agente con el contexto de tu feature:

```
# En paralelo:
- Invocar QA validator con: sessions/mi-feature.md
- Invocar Architect con: sessions/mi-feature.md
- Invocar Developer con: sessions/mi-feature.md
```

Cada agente produce su output y se actualiza el session file.

### 3. Fase de Implementation (secuencial)

Siguiendo el orden definido en el session file:

```
# En secuencia:
1. Backend models + migrations (output del architect)
2. Backend services + APIs
3. Frontend components (output del developer)
4. Integration
```

### 4. Fase de Validation (paralelo)

Re-invocar QA para verificar los criterios de aceptacion.

## Flujo visual

```
  Feature Request
        |
        v
  [Create Session File]
        |
        v
  Phase 1: Research         [PARALELO]
    +-- QA Validator
    +-- Backend Architect
    +-- Frontend Developer
        |
        v
  Phase 2: Implementation   [SECUENCIAL]
    1. Backend
    2. Frontend
    3. Integration
        |
        v
  Phase 3: Validation       [PARALELO]
    +-- QA re-check
        |
        v
  Session: COMPLETED
```

## Adaptacion

Estos agentes son templates. Para tu proyecto:

1. Ajusta el **Stack** en cada agente a tu tecnologia
2. Agrega/remueve agentes segun tus necesidades
3. Modifica el template de session para tu workflow
4. Define tus propios criterios de calidad en el QA agent
