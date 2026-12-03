"""Reference Formatter: falling back between formatters.

Reference: https://gdplabs.gitbook.io/sdk/gen-ai-sdk/tutorials/generation/reference-formatter#falling-back-between-formatters
"""

import asyncio

from dotenv import load_dotenv
from gllm_core.schema import Chunk
from gllm_generation.reference_formatter import (
    DMReferenceFormatter,
    LMReferenceFormatter,
)
from gllm_inference.exceptions import APIConnectionError, APITimeoutError


async def main() -> None:
    """Use a language-model formatter when the decisions-model formatter fails."""
    load_dotenv()
    candidate_chunks = [
        Chunk(
            content="Indonesia is a country in Southeast Asia.",
            metadata={"file_name": "indonesia.txt"},
        ),
        Chunk(
            content="Malaysia is a country in Southeast Asia.",
            metadata={"file_name": "malaysia.txt"},
        ),
    ]
    response = "Indonesia is a country in Southeast Asia."

    primary_formatter = DMReferenceFormatter.from_config(
        model_id="openrouter/typesafe/jev-1.14", threshold=0.7
    )
    backup_formatter = LMReferenceFormatter.from_config(model_id="openai/gpt-6-luna")
    ref_formatter = primary_formatter.with_fallbacks(
        [backup_formatter],
        fallback_on_exceptions=(APITimeoutError, APIConnectionError),
    )
    references = await ref_formatter.format_reference(
        response=response, chunks=candidate_chunks
    )
    print(references)


if __name__ == "__main__":
    asyncio.run(main())
