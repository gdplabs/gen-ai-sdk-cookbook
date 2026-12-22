"""Edit a catalog while it runs. Every change is checked first, and nothing changes if a check fails.

References:
    [1] https://gdplabs.gitbook.io/sdk/gen-ai-sdk/tutorials/core/catalog#edit-and-validate
"""

import asyncio

from gllm_core.catalog import ComponentCatalog, ComponentConfig, FallbackComponentConfig, Model, ModelCatalog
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
            ComponentConfig(name="summarizer", factory=Summarizer, models={"lm": "fast_lm"}),
            ComponentConfig(name="keyword_summarizer", factory=KeywordSummarizer),
            ComponentConfig(name="translator", factory=Translator),
            ComponentConfig(name="embedder", factory=Embedder, models={"em": "embedder"}),
            FallbackComponentConfig(name="safe_summarizer", primary="summarizer", fallbacks=("keyword_summarizer",)),
        ],
    )

    # An edit applies to the next `get`. `update` returns the entry it replaced.
    replaced = catalog.update(ComponentConfig(name="summarizer", factory=Summarizer, models={"lm": "strong_lm"}))
    print(replaced.models, "->", catalog.get_entry("summarizer").models)

    # A failed change lists its problems, and the catalog stays as it was.
    show("unknown model", lambda: catalog.add(ComponentConfig(name="a", factory=Summarizer, models={"lm": "missing_lm"})))
    show(
        "unknown argument",
        lambda: catalog.add(ComponentConfig(name="b", factory=Summarizer, kwargs={"tone": "dry"})),
    )
    show("unknown entry", lambda: catalog.add(FallbackComponentConfig(name="c", primary="summarizer", fallbacks=("missing",))))
    show(
        "inputs differ",
        lambda: catalog.add(FallbackComponentConfig(name="d", primary="keyword_summarizer", fallbacks=("translator",))),
    )
    show(
        "return types differ",
        lambda: catalog.add(FallbackComponentConfig(name="e", primary="keyword_summarizer", fallbacks=("embedder",))),
    )
    show("used by a chain", lambda: catalog.remove("summarizer"))
    show("same name", lambda: catalog.add(ComponentConfig(name="summarizer", factory=Summarizer)))

    # Some rules are checked as soon as the entry is created.
    show("argument without model", lambda: ComponentConfig(name="f", factory=Summarizer, models={"lm": ()}))
    show("same model twice", lambda: ComponentConfig(name="g", factory=Summarizer, models={"fallback_lms": ("fast_lm", "fast_lm")}))
    show("chain without fallback", lambda: FallbackComponentConfig(name="h", primary="summarizer", fallbacks=()))

    # A chain can contain a chain, but not itself.
    catalog.add(FallbackComponentConfig(name="outer", primary="safe_summarizer", fallbacks=("keyword_summarizer",)))
    show(
        "cycle",
        lambda: catalog.update(FallbackComponentConfig(name="safe_summarizer", primary="outer", fallbacks=("summarizer",))),
    )

    # The component catalog does not watch the model catalog. Run `validate()` after changing it.
    model_catalog.remove("strong_lm")
    print(catalog.validate())
    model_catalog.add(Model(name="strong_lm", model_type="LLM", model_id="openai/gpt-5-mini"))
    print(catalog.validate())

    print(await catalog.get("safe_summarizer", factory=create_component).run(text="the catalog is editable"))


if __name__ == "__main__":
    asyncio.run(main())
