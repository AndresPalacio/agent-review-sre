"""Prompts for persona narrators; deterministic scorers remain authoritative."""

from __future__ import annotations

from fin_graph.domain.analysts import AnalystDefinition
from fin_graph.llm.prompting import load_prompt, render_prompt


def persona_prompt(definition: AnalystDefinition) -> str:
    """Build the isolated narrator prompt for one canonical analyst."""

    return render_prompt(
        load_prompt("fin_graph.agents.analysis", "prompts/persona.md"),
        display_name=definition.display_name,
        description=definition.description,
        investing_style=definition.investing_style,
    )
