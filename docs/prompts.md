# Construcción y organización de prompts

Los prompts se versionan en Git junto al dominio que los utiliza. LangGraph coordina los
flujos; Deep Agents administra los agentes autónomos; `fin_graph.llm.prompting` carga y compone
las instrucciones con las APIs de LangChain. No se necesita un gestor remoto ni Jinja2.

## Dónde guardar el texto

| Texto | Ubicación |
|---|---|
| Supervisor de chat | `src/fin_graph/agents/chat/prompts/supervisor.md` |
| Supervisor e hijos del solver | `src/fin_graph/agents/solver/prompts/*.md` |
| Plantilla compartida por las personas | `src/fin_graph/agents/analysis/prompts/persona.md` |
| Instrucción corta del supervisor genérico | `src/fin_graph/agents/common/prompts.py` |
| Instrucciones editables por el optimizador | `src/fin_graph/workflows/analysis/prompts.py` |
| Políticas y segundo intento de análisis | `src/fin_graph/workflows/analysis/policies.py` |

Para un prompt largo, crear un archivo `.md` en el directorio `prompts` del dominio. Su contenido
es exactamente el texto que recibirá el modelo: los títulos y saltos de línea también cuentan.
Los archivos actuales conservan la redacción y los espacios de los prompts originales.
Después de editar un prompt, reiniciar la aplicación para reconstruir los agentes con el nuevo
texto. No hay recarga automática de agentes ya construidos.

`load_prompt(package, resource)` usa `importlib.resources`, por lo que funciona desde el paquete
instalado y no depende del directorio de trabajo. Lee UTF-8 y elimina solamente los saltos de
línea al final del archivo. Los nombres de paquete y recurso los fija el código del proyecto;
no son entradas del usuario. Los `.md` forman parte del wheel y tienen pruebas de empaquetado.

## Cargar, parametrizar y componer

```python
from fin_graph.llm.prompting import compose_prompt, load_prompt, render_prompt

template = load_prompt("fin_graph.agents.solver", "prompts/child.md")
instructions = render_prompt(template, role="fundamentals")
system_text = compose_prompt(instructions, "Answer concisely.", separator="\n\n")
```

`render_prompt` usa `PromptTemplate` con formato `f-string`: las variables son `{nombre}` y una
variable faltante produce un error. Para escribir llaves literales directamente en una plantilla,
usar `{{` y `}}`. Las llaves que vienen dentro de un **valor insertado**, por ejemplo un JSON,
se conservan sin escaparlas. No volver a renderizar el resultado.

`compose_prompt` une partes ya renderizadas con un separador explícito. No interpreta variables,
recorta espacios, descarta partes ni agrega instrucciones. Así cada dominio controla el orden y
el texto de sus políticas.

Las plantillas son recursos confiables del repositorio. Los datos del usuario, noticias,
evidencias y resultados de herramientas se pasan como valores o mensajes; nunca se convierten
en código de plantilla. Esta separación no sustituye la validación de herramientas y permisos.

## Llamadas directas al modelo

```python
import json

from fin_graph.llm.prompting import build_chat_prompt

prompt = build_chat_prompt(system_text)
messages = prompt.invoke(
    {
        "history": [],
        "payload": json.dumps({"ticker": "AAPL", "evidence": []}, ensure_ascii=False),
    }
).to_messages()
```

`build_chat_prompt` devuelve un `ChatPromptTemplate` con instrucciones ligadas mediante
`partial`, un `MessagesPlaceholder("history", optional=True)` y el mensaje humano `{payload}`.
El historial es una lista de mensajes, no texto concatenado: conserva roles, llamadas a
herramientas y sus identificadores. No incluir de nuevo en `payload` la pregunta si ya forma
parte del historial. Para las llamadas sin conversación puede omitirse `history`.

`structured_call` usa esta construcción para el intento nativo y el reintento JSON. Sus modelos
Pydantic, selección de salida estructurada para Ollama, validación y fallback siguen siendo los
mismos. El JSON Schema se obtiene del modelo Pydantic; no se mantiene una copia en Markdown.

## Agentes y contexto de ejecución

Para Deep Agents, pasar el texto renderizado como `system_prompt`. El agente administra su
historial; no envolver de nuevo ese historial con `build_chat_prompt` en cada iteración.

| Información | Mecanismo |
|---|---|
| Instrucciones estables del agente | `system_prompt` al construirlo |
| Historial, evidencias y resultados que evolucionan | Estado del grafo y mensajes |
| Clientes, actor y configuración de una ejecución | `context_schema` y `Runtime.context` |
| Preferencias persistentes entre conversaciones | Store, cuando el producto lo necesite |
| Identidad del hilo y opciones operativas | `RunnableConfig`, incluido `configurable.thread_id` |

El producto conserva `RunContext`; el solver conserva `PilotContext`. El contexto se entrega
mediante `context=` en cada `invoke`/`ainvoke`, también al reanudar con `Command(resume=...)`:
LangGraph no lo guarda en los checkpoints. Seleccionar explícitamente cualquier campo que deba
ver el modelo; no serializar el contexto completo, que contiene clientes y otros recursos.

Si una futura instrucción depende del estado o contexto de la ejecución, LangChain ofrece
`@dynamic_prompt`. Para ampliar el mensaje ensamblado por Deep Agents, usar
`wrap_model_call`/`awrap_model_call`, conservar los `content_blocks` de
`request.system_message` y entregar la copia con `request.override(system_message=...)`.
No sustituir accidentalmente las instrucciones que agregan las herramientas y otros middleware,
ni persistir el bloque dinámico agregándolo al historial. Si existe masking, la composición debe
ocurrir antes de enmascarar la solicitud al modelo. La reorganización actual no añade
personalización ni modifica el orden de los middleware.

Las reglas financieras, permisos, herramientas permitidas y aprobaciones se aplican en código.
Una instrucción de sistema no es un control de autorización.

## Compatibilidad con el optimizador

Las seis constantes editables de análisis permanecen como asignaciones literales en su módulo
Python. `EXTRACT_PROMPT` también conserva su ubicación. El harness usa `ast.Assign` y
`ast.literal_eval` para exportar cambios, y sustituye temporalmente los valores del módulo en
un proceso aislado.

Por eso los consumidores leen `prompts.PLAN_PROMPT`, etc., al realizar cada llamada. No usar
`from ...prompts import PLAN_PROMPT`, registros renderizados al importar ni una caché global
de las variantes. Las políticas comunes se componen fuera de esas superficies editables.
Los agentes y workflows de producción no importan el paquete opcional `optimization`.

## Verificación

```powershell
uv run --extra app --extra harness pytest tests/llm tests/agents tests/workflows/analysis tests/optimization/harness/test_surfaces_runner.py tests/optimization/harness/test_artifacts.py tests/spikes/test_context_on_resume.py -q
uv run --extra app pytest tests/packaging/test_clean_install.py -q
uv run lint-imports
```

Las pruebas de empaquetado construyen el wheel y cargan los prompts desde una extracción fuera
del repositorio. Requieren Node.js/npm por el build de la interfaz incluido en el wheel.

Referencias: [plantillas de LangChain](https://reference.langchain.com/python/langchain-core/prompts/chat/ChatPromptTemplate),
[contexto de Deep Agents](https://docs.langchain.com/oss/python/deepagents/context-engineering) y
[middleware de LangChain](https://docs.langchain.com/oss/python/langchain/middleware/custom).
