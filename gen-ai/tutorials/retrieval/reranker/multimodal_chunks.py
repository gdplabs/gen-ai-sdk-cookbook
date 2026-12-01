"""Reranker: multimodal chunks.

Reference: https://gdplabs.gitbook.io/sdk/gen-ai-sdk/tutorials/retrieval/reranker#multimodal-chunks
"""

import asyncio
from pathlib import Path

from dotenv import load_dotenv
from gllm_core.schema import Chunk
from gllm_retrieval.reranker import SimilarityReranker


async def main() -> None:
    """Rank an image chunk and a text chunk against a query."""
    load_dotenv()
    image = Path(__file__).parent / "data" / "dog.png"
    chunks = [
        Chunk(content="Jakarta is the capital of Indonesia."),
        Chunk(content=image.read_bytes()),
    ]
    reranker = SimilarityReranker.from_config(model_id="voyage/voyage-multimodal-3.5")
    try:
        print(await reranker.rerank(chunks, "A photo of a dog"))
    finally:
        await reranker.em_invoker.release_resources()


if __name__ == "__main__":
    asyncio.run(main())
