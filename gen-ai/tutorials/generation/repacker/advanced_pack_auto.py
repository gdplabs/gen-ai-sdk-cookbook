"""Repacker: over-budget chunks with pack and automatic batching.

Reference: https://gdplabs.gitbook.io/sdk/gen-ai-sdk/tutorials/generation/repacker#advanced-handling-over-budget-chunks-with-pack
"""

import asyncio

from gllm_core.schema import Chunk
from gllm_generation.repacker.repacker import Repacker


async def main() -> None:
    """Compare the truncate and keep strategies with automatic batching."""
    chunks = [Chunk(content=text) for text in ("a", "bb", "c" * 50, "dd", "e")]

    repacker = Repacker(pack="truncate", size_limit=5, batch_size="auto")
    result = await repacker.repack(chunks)
    print(
        [[c.content for c in batch] for batch in result]
    )  # [['a', 'bb'], ['dd', 'e']]

    repacker = Repacker(pack="keep", size_limit=5, batch_size="auto")
    result = await repacker.repack(chunks)
    print(
        [[len(c.content) for c in batch] for batch in result]
    )  # [[1, 2], [50], [2, 1]]


if __name__ == "__main__":
    asyncio.run(main())
