from __future__ import annotations

from pathlib import Path

import pytest
from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage

from fin_graph.agents.common.testing.scripted_model import tool_call_message
from fin_graph.llm.prompting import build_chat_prompt, compose_prompt, load_prompt, render_prompt


def test_load_prompt_reads_package_resource_outside_working_directory(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.chdir(tmp_path)

    prompt = load_prompt("fin_graph.workflows.analysis.strategy", "skills.md")

    assert prompt.startswith("# Evidence-led equity analysis\n\n")
    assert prompt.endswith("Cite evidence ids exactly.")


def test_render_prompt_preserves_braces_in_inserted_value() -> None:
    assert (
        render_prompt("Evidence: {data}", data='{"key": "{unresolved}"}')
        == 'Evidence: {"key": "{unresolved}"}'
    )


def test_render_prompt_requires_template_variables() -> None:
    with pytest.raises(KeyError, match="data"):
        render_prompt("Evidence: {data}")


def test_compose_prompt_preserves_whitespace_and_literal_braces() -> None:
    assert compose_prompt("  {first}\n", "", " {last} ", separator="\n\n") == (
        "  {first}\n\n\n\n\n {last} "
    )


def test_build_chat_prompt_inserts_history_once_in_order() -> None:
    instructions = 'Use the result of {lookup} for {"ticker": "AAPL"}.'
    payload = '{"date": "{today}"}'
    question = HumanMessage(content="Look up AAPL.")
    call = tool_call_message("lookup", {"ticker": "AAPL"}, "lookup-1")
    result = ToolMessage(content='{"score": 72}', tool_call_id="lookup-1")
    history = [question, call, result]
    prompt = build_chat_prompt(instructions)

    messages = prompt.invoke({"history": history, "payload": payload}).to_messages()

    assert messages == [
        SystemMessage(content=instructions),
        question,
        call,
        result,
        HumanMessage(content=payload),
    ]


def test_build_chat_prompt_keeps_bound_instructions_independent() -> None:
    first = build_chat_prompt("First {instructions}")
    second = build_chat_prompt("Second {instructions}")

    assert first.invoke({"payload": "one"}).to_messages() == [
        SystemMessage(content="First {instructions}"),
        HumanMessage(content="one"),
    ]
    assert second.invoke({"payload": "two"}).to_messages() == [
        SystemMessage(content="Second {instructions}"),
        HumanMessage(content="two"),
    ]
