"""Fallback: backup models for one component, and backup components in a FallbackChain.

References:
    [1] https://gdplabs.gitbook.io/sdk/gen-ai-sdk/tutorials/core/catalog#two-kinds-of-fallback
"""

import asyncio

from gllm_core.catalog import CatalogItem, ComponentCatalog, FallbackChain, Model, ModelCatalog

from wiring import KeywordSummarizer, Summarizer, create_component


async def main():
    model_catalog = ModelCatalog(
        [
            Model(name="down_lm", model_type="LLM", model_id="openai/gpt-5-nano", config={"down": True}),
            Model(name="backup_lm", model_type="LLM", model_id="openai/gpt-5-mini"),
        ]
    )
    component_catalog = ComponentCatalog(
        model_catalog,
        [
            # A backup model for the same component: the factory passes it as `fallback_lms`.
            CatalogItem(
                name="summarizer_with_backup_model",
                component_class=Summarizer,
                model="down_lm",
                fallback_models=["backup_lm"],
            ),
            # Backup components: try `lm_summarizer`, then `keyword_summarizer`.
            CatalogItem(name="lm_summarizer", component_class=Summarizer, model="down_lm"),
            CatalogItem(name="keyword_summarizer", component_class=KeywordSummarizer),
            FallbackChain(name="safe_summarizer", primary="lm_summarizer", fallbacks=["keyword_summarizer"]),
        ],
    )
    text = "The catalog builds components by name"

    with_backup_model = component_catalog.get("summarizer_with_backup_model", factory=create_component)
    print(await with_backup_model.run(text=text))

    chain = component_catalog.get("safe_summarizer", factory=create_component)
    print(type(chain).__name__, chain.built)  # nothing is built yet
    print(await chain.run(text=text))
    print(chain.built)  # both were tried, in order


if __name__ == "__main__":
    asyncio.run(main())
