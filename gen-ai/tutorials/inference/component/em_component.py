"""EM Component: a custom embedding-model component.

Reference: https://gdplabs.gitbook.io/sdk/gen-ai-sdk/tutorials/inference/component#em-component
"""

import asyncio

from dotenv import load_dotenv
from gllm_core.schema import main as component_main
from gllm_inference.component import EMComponent


class ClosestTextComponent(EMComponent):
    """Find the candidate text closest to a query."""

    @component_main
    async def find_closest(self, query: str, candidates: list[str]) -> str:
        """Embed the query and candidates, then return the most similar candidate."""
        self._check_accepted_input(query)
        query_vector = await self._invoke_em(self._to_em_content(query))
        candidate_vectors = await self._invoke_em(candidates)
        scores = self._calculate_similarities(query_vector, candidate_vectors)
        return candidates[scores.index(max(scores))]


async def main() -> None:
    """Find the candidate closest to a query."""
    load_dotenv()
    component = ClosestTextComponent.from_config(
        model_id="openai/text-embedding-3-small"
    )
    try:
        closest = await component.run(
            query="Where is the Eiffel Tower?",
            candidates=[
                "Paris is the capital of France.",
                "Tokyo is the capital of Japan.",
            ],
        )
        print(closest)
    finally:
        await component.em_invoker.release_resources()


if __name__ == "__main__":
    asyncio.run(main())
