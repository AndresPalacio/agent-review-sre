"""Load, render, and compose prompts at the model boundary."""

from importlib.resources import files
from typing import Any

from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder, PromptTemplate


def load_prompt(package: str, resource: str) -> str:
    """Read a repository-owned package resource, dropping terminal line breaks."""
    return files(package).joinpath(resource).read_text(encoding="utf-8").rstrip("\r\n")


def render_prompt(template: str, **variables: Any) -> str:
    """Substitute variables into a trusted template in a single pass."""
    return PromptTemplate.from_template(template, template_format="f-string").format(**variables)


def compose_prompt(*parts: str, separator: str = "\n") -> str:
    """Join already rendered prompt parts without interpreting their content."""
    return separator.join(parts)


def build_chat_prompt(instructions: str) -> ChatPromptTemplate:
    """Bind system instructions and leave history and the human payload for invocation."""
    return ChatPromptTemplate.from_messages(
        [
            ("system", "{instructions}"),
            MessagesPlaceholder("history", optional=True),
            ("human", "{payload}"),
        ]
    ).partial(instructions=instructions)
