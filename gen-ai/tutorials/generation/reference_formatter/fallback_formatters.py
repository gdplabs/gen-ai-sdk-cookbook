"""Reference Formatter: fallback formatters.

Reference: https://gdplabs.gitbook.io/sdk/gen-ai-sdk/tutorials/generation/reference-formatter#fallback-formatters
"""

import asyncio

from dotenv import load_dotenv
from gllm_core.schema import Chunk
from gllm_generation.reference_formatter import LMReferenceFormatter


async def main() -> None:
    """Format references with a backup formatter ready in case the first one fails."""
    load_dotenv()
    candidate_chunks = [
        Chunk(content="Tigers live in Sumatra.", metadata={"file_name": "tiger.txt"}),
        Chunk(
            content="Jakarta is the capital of Indonesia.",
            metadata={"file_name": "indonesia.txt"},
        ),
    ]

    primary = LMReferenceFormatter.from_preset("openai/gpt-5-nano")
    backup = LMReferenceFormatter.from_preset("openai/gpt-5-mini")
    ref_formatter = primary.with_fallbacks([backup])

    references = await ref_formatter.format_reference(
        response="Tigers live in Sumatra.", chunks=candidate_chunks
    )
    print(references)


if __name__ == "__main__":
    asyncio.run(main())
