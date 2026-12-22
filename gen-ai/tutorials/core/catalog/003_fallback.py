"""Fallback: backup models for one component, and backup components in a FallbackComponentConfig.

References:
    [1] https://gdplabs.gitbook.io/sdk/gen-ai-sdk/tutorials/core/catalog#two-kinds-of-fallback
"""

import asyncio

from gllm_core.catalog import ComponentCatalog, ComponentConfig, FallbackComponentConfig, Model, ModelCatalog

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
            ComponentConfig(
                name="summarizer_with_backup_model",
                factory=Summarizer,
                models={"lm": "down_lm", "fallback_lms": ("backup_lm",)},
            ),
            # Backup components: try `lm_summarizer`, then `keyword_summarizer`.
            ComponentConfig(name="lm_summarizer", factory=Summarizer, models={"lm": "down_lm"}),
            ComponentConfig(name="keyword_summarizer", factory=KeywordSummarizer),
            FallbackComponentConfig(name="safe_summarizer", primary="lm_summarizer", fallbacks=("keyword_summarizer",)),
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
