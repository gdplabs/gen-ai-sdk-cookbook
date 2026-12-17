"""Quickstart: store models and components in catalogs, and build a component by name.

References:
    [1] https://gdplabs.gitbook.io/sdk/gen-ai-sdk/tutorials/core/catalog#quickstart
"""

import asyncio

from gllm_core.catalog import CatalogItem, ComponentCatalog, Model, ModelCatalog
from gllm_core.exceptions import CoreValueError

from wiring import KeywordSummarizer, Summarizer, create_component


async def main():
    model_catalog = ModelCatalog(
        [
            Model(name="fast_lm", model_type="LLM", model_id="openai/gpt-5-nano", credentials="demo-key"),
            Model(name="backup_lm", model_type="LLM", model_id="openai/gpt-5-mini", credentials="demo-key"),
        ]
    )
    component_catalog = ComponentCatalog(
        model_catalog,
        [
            CatalogItem(name="summarizer", component_class=Summarizer, model="fast_lm", component_kwargs={"style": "short"}),
            CatalogItem(name="keyword_summarizer", component_class=KeywordSummarizer),
        ],
    )

    summarizer = component_catalog.get("summarizer", factory=create_component)
    print(await summarizer.run(text="The catalog builds components by name."))

    # An item without a model needs no factory. An item with a model does, because the catalog builds no model.
    keyword_summarizer = component_catalog.get("keyword_summarizer")
    print(await keyword_summarizer.run(text="The catalog builds components by name."))
    try:
        component_catalog.get("summarizer")
    except CoreValueError as error:
        print(error)


if __name__ == "__main__":
    asyncio.run(main())
