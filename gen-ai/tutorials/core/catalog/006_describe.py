"""Describe a component: its arguments and the models that fit each, for an admin form.

References:
    [1] https://gdplabs.gitbook.io/sdk/gen-ai-sdk/tutorials/core/catalog#describe-a-component
"""

import asyncio

from gllm_core.catalog import ComponentCatalog, ComponentRegistry, Model, ModelCatalog

from wiring import Summarizer, build_model


async def main():
    model_catalog = ModelCatalog(
        [
            Model(name="fast_lm", model_type="LLM", model_id="openai/gpt-5-nano", credentials="demo-key"),
            Model(name="strong_lm", model_type="LLM", model_id="openai/gpt-5-mini", credentials="demo-key"),
            Model(name="embedder", model_type="EM", model_id="openai/text-embedding-3-small", credentials="demo-key"),
        ]
    )
    registry = ComponentRegistry()
    registry.register(Summarizer)
    catalog = ComponentCatalog(model_catalog, registry=registry)

    # With `build_model`, each model is built once with dummy credentials, and matched to each argument by type.
    for argument in await catalog.describe("Summarizer", build_model=build_model):
        print(argument.name, argument.required, argument.takes_list, argument.models)

    # Without it, only the arguments are listed.
    print((await catalog.describe(Summarizer))[0].models)


if __name__ == "__main__":
    asyncio.run(main())
