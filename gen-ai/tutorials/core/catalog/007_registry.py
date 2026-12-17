"""Component registry: store a class by name or import path, and load it back.

References:
    [1] https://gdplabs.gitbook.io/sdk/gen-ai-sdk/tutorials/core/catalog#component-registry
"""

from gllm_core.catalog import CatalogItem, ComponentCatalog, ComponentRegistry, ModelCatalog
from gllm_core.exceptions import CoreValueError

from wiring import KeywordSummarizer, Summarizer, build_keyword_summarizer


def main():
    # A registered class, classmethod or builder function is stored by its registered name.
    registry = ComponentRegistry()
    registry.register(Summarizer, KeywordSummarizer, KeywordSummarizer.short, build_keyword_summarizer)
    registry.register(OldSummarizer=Summarizer)  # an old name that still loads the class
    print(registry.to_reference(KeywordSummarizer.short))
    print(registry.to_class("OldSummarizer"))
    print(registry.to_class("KeywordSummarizer.short"))

    # A class that is not registered is stored by its shortest public import path, when `to_class` loads it back.
    # `allowed` names the application packages that a stored path may point at.
    open_registry = ComponentRegistry(allowed=("wiring",))
    reference = open_registry.to_reference(Summarizer)
    print(reference, open_registry.to_class(reference))

    # A path loads only a `Component` class from an SDK package (`gllm_*`) or an allowed package.
    for text in ("wiring:Summarizer", "gllm_core.schema:Chunk"):
        try:
            ComponentRegistry().to_class(text)
        except CoreValueError as error:
            print(error)

    # A factory must be a public classmethod.
    try:
        registry.to_class("Summarizer.summarize")
    except CoreValueError as error:
        print(error)

    # A function is never loaded by path, and cannot be stored before it is registered.
    try:
        open_registry.to_reference(build_keyword_summarizer)
    except CoreValueError as error:
        print(error)

    # A catalog item stores the string, and the catalog resolves it with its registry.
    catalog = ComponentCatalog(
        ModelCatalog(),
        [CatalogItem(name="keyword_summarizer", component_class=registry.to_reference(KeywordSummarizer))],
        registry=registry,
    )
    print(catalog.get("keyword_summarizer"))


if __name__ == "__main__":
    main()
