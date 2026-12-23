"""Wire the catalogs into an application: stored rows, a registry, a factory with request context, and admin edits.

References:
    [1] https://gdplabs.gitbook.io/sdk/gen-ai-sdk/tutorials/core/catalog#wire-the-catalog-into-an-application
"""

import asyncio
from functools import partial
from typing import Any

from gllm_core.catalog import ComponentCatalog, ComponentCatalogEntry, ComponentConfig, ComponentRegistry, FallbackComponentConfig, Model, ModelCatalog
from gllm_core.exceptions import CoreValueError
from gllm_core.schema import Component

from wiring import KeywordSummarizer, Summarizer, create_component

MODEL_ROWS = [
    {"name": "fast_lm", "model_type": "LLM", "model_id": "openai/gpt-5-nano", "credentials": "env:OPENAI_API_KEY"},
    {"name": "strong_lm", "model_type": "LLM", "model_id": "openai/gpt-5-mini", "credentials": "env:OPENAI_API_KEY"},
]
ENTRY_ROWS = [
    {"kind": "component", "name": "summarizer", "factory": "Summarizer", "models": {"lm": "fast_lm"}},
    {"kind": "component", "name": "keyword_summarizer", "factory": "KeywordSummarizer"},
    {"kind": "fallback", "name": "safe_summarizer", "primary": "summarizer", "fallbacks": ("keyword_summarizer",)},
]


def row_to_entry(row: dict[str, Any]) -> ComponentCatalogEntry:
    """The `kind` field tells a stored item from a stored chain."""
    return FallbackComponentConfig(**row) if row["kind"] == "fallback" else ComponentConfig(**row)


def create_for_request(item: ComponentConfig, model_catalog: ModelCatalog, *, picked_model: str | None) -> Component:
    """The catalog passes no request data to a factory, so the application binds it with `partial`."""
    if "lm" in item.models and picked_model is not None:
        item = item.model_copy(update={"models": {**item.models, "lm": picked_model}})
    return create_component(item, model_catalog)


async def main():
    registry = ComponentRegistry()
    registry.register(Summarizer, KeywordSummarizer)
    model_catalog = ModelCatalog([Model(**row) for row in MODEL_ROWS])
    component_catalog = ComponentCatalog(model_catalog, [row_to_entry(row) for row in ENTRY_ROWS], registry=registry)

    # Per request: bind the request data into the factory, then get by name.
    factory = partial(create_for_request, picked_model="strong_lm")
    summarizer = component_catalog.get("safe_summarizer", factory=factory)
    print(await summarizer.run(text="The user picked the strong model"))

    # Admin edit: the catalog checks the row first. Save the row only when the change was accepted.
    new_row = {"kind": "component", "name": "translator", "factory": "Summarizer", "models": {"lm": "missing_lm"}}
    try:
        component_catalog.add(row_to_entry(new_row))
    except CoreValueError as error:
        print(error)  # show the listed problems to the admin, and do not save the row
    print(component_catalog.validate() or "no problems")


if __name__ == "__main__":
    asyncio.run(main())
