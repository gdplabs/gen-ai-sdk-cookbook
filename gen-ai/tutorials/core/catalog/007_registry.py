"""Component registry: store a class by name or import path, and load it back.

References:
    [1] https://gdplabs.gitbook.io/sdk/gen-ai-sdk/tutorials/core/catalog#component-registry
"""

from gllm_core.catalog import ComponentCatalog, ComponentConfig, ComponentRegistry, ModelCatalog
from gllm_core.exceptions import CoreValueError

from wiring import KeywordSummarizer, Summarizer, build_keyword_summarizer


def main():
    # A registered class, classmethod or builder function is stored by its registered name.
    registry = ComponentRegistry()
    registry.register(Summarizer, KeywordSummarizer, KeywordSummarizer.short, build_keyword_summarizer)
    registry.register(OldSummarizer=Summarizer)  # an old name that still loads the class
    print(registry.to_factory_reference(KeywordSummarizer.short))
    print(registry.resolve_factory_reference("OldSummarizer"))
    print(registry.resolve_factory_reference("KeywordSummarizer.short"))

    # A class that is not registered is stored by its shortest public import path, when `resolve_factory_reference` loads it back.
    # `allowed` names the application packages that a stored path may point at.
    open_registry = ComponentRegistry(allowed=("wiring",))
    reference = open_registry.to_factory_reference(Summarizer)
    print(reference, open_registry.resolve_factory_reference(reference))

    # A path loads only a `Component` class from an SDK package (`gllm_*`) or an allowed package.
    for text in ("wiring:Summarizer", "gllm_core.schema:Chunk"):
        try:
            ComponentRegistry().resolve_factory_reference(text)
        except CoreValueError as error:
            print(error)

    # A factory must be a public classmethod.
    try:
        registry.resolve_factory_reference("Summarizer.summarize")
    except CoreValueError as error:
        print(error)

    # A function is never loaded by path, and cannot be stored before it is registered.
    try:
        open_registry.to_factory_reference(build_keyword_summarizer)
    except CoreValueError as error:
        print(error)

    # A catalog item stores the string, and the catalog resolves it with its registry.
    catalog = ComponentCatalog(
        ModelCatalog(),
        [ComponentConfig(name="keyword_summarizer", factory=registry.to_factory_reference(KeywordSummarizer))],
        registry=registry,
    )
    print(catalog.get("keyword_summarizer"))


if __name__ == "__main__":
    main()
