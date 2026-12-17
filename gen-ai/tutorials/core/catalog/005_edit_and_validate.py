"""Edit a catalog while it runs. Every change is checked first, and nothing changes if a check fails.

References:
    [1] https://gdplabs.gitbook.io/sdk/gen-ai-sdk/tutorials/core/catalog#edit-and-validate
"""

import asyncio

from gllm_core.catalog import CatalogItem, ComponentCatalog, FallbackChain, Model, ModelCatalog
from gllm_core.exceptions import CoreValueError
from pydantic import ValidationError

from wiring import Embedder, KeywordSummarizer, Summarizer, Translator, create_component


def show(label: str, action) -> None:
    """Runs a change that should fail, and prints the first line of the error."""
    try:
        action()
    except (CoreValueError, ValidationError) as error:
        print(f"{label}: {str(error).splitlines()[0]}")


async def main():
    model_catalog = ModelCatalog(
        [
            Model(name="fast_lm", model_type="LLM", model_id="openai/gpt-5-nano"),
            Model(name="strong_lm", model_type="LLM", model_id="openai/gpt-5-mini"),
            Model(name="embedder", model_type="EM", model_id="openai/text-embedding-3-small"),
        ]
    )
    catalog = ComponentCatalog(
        model_catalog,
        [
            CatalogItem(name="summarizer", component_class=Summarizer, model="fast_lm"),
            CatalogItem(name="keyword_summarizer", component_class=KeywordSummarizer),
            CatalogItem(name="translator", component_class=Translator),
            CatalogItem(name="embedder", component_class=Embedder, model="embedder"),
            FallbackChain(name="safe_summarizer", primary="summarizer", fallbacks=["keyword_summarizer"]),
        ],
    )

    # An edit applies to the next `get`. `update` returns the entry it replaced.
    replaced = catalog.update(CatalogItem(name="summarizer", component_class=Summarizer, model="strong_lm"))
    print(replaced.model, "->", catalog.get_entry("summarizer").model)

    # A failed change lists its problems, and the catalog stays as it was.
    show("unknown model", lambda: catalog.add(CatalogItem(name="a", component_class=Summarizer, model="missing_lm")))
    show(
        "unknown argument",
        lambda: catalog.add(CatalogItem(name="b", component_class=Summarizer, component_kwargs={"tone": "dry"})),
    )
    show("unknown entry", lambda: catalog.add(FallbackChain(name="c", primary="summarizer", fallbacks=["missing"])))
    show(
        "inputs differ",
        lambda: catalog.add(FallbackChain(name="d", primary="keyword_summarizer", fallbacks=["translator"])),
    )
    show(
        "return types differ",
        lambda: catalog.add(FallbackChain(name="e", primary="keyword_summarizer", fallbacks=["embedder"])),
    )
    show("used by a chain", lambda: catalog.remove("summarizer"))
    show("same name", lambda: catalog.add(CatalogItem(name="summarizer", component_class=Summarizer)))

    # Some rules are checked as soon as the entry is created.
    show("backup without model", lambda: CatalogItem(name="f", component_class=Summarizer, fallback_models=["fast_lm"]))
    show("chain without fallback", lambda: FallbackChain(name="g", primary="summarizer", fallbacks=[]))

    # A chain can contain a chain, but not itself.
    catalog.add(FallbackChain(name="outer", primary="safe_summarizer", fallbacks=["keyword_summarizer"]))
    show(
        "cycle",
        lambda: catalog.update(FallbackChain(name="safe_summarizer", primary="outer", fallbacks=["summarizer"])),
    )

    # The component catalog does not watch the model catalog. Run `validate()` after changing it.
    model_catalog.remove("strong_lm")
    print(catalog.validate())
    model_catalog.add(Model(name="strong_lm", model_type="LLM", model_id="openai/gpt-5-mini"))
    print(catalog.validate())

    print(await catalog.get("safe_summarizer", factory=create_component).run(text="the catalog is editable"))


if __name__ == "__main__":
    asyncio.run(main())
