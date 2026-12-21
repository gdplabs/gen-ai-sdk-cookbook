"""Reference Formatter: multimodal responses.

Reference: https://gdplabs.gitbook.io/sdk/gen-ai-sdk/tutorials/generation/reference-formatter#multimodal-responses
"""

import asyncio
from pathlib import Path

from dotenv import load_dotenv
from gllm_core.schema import Chunk
from gllm_generation.reference_formatter import LMReferenceFormatter
from gllm_inference.schema import Attachment


async def main() -> None:
    """Find references for a response that contains an image."""
    load_dotenv()
    image = Path(__file__).parent / "data" / "dog.png"
    candidate_chunks = [
        Chunk(content="Dogs are domesticated descendants of wolves.", metadata={"file_name": "dog.txt"}),
        Chunk(content="Jakarta is the capital of Indonesia.", metadata={"file_name": "indonesia.txt"}),
    ]
    response = ["This is the animal in the picture:", Attachment.from_path(str(image))]

    ref_formatter = LMReferenceFormatter.from_preset("openai/gpt-5-nano")
    try:
        references = await ref_formatter.format_reference(response=response, chunks=candidate_chunks)
        print(references)
    finally:
        await ref_formatter.lm_invoker.release_resources()


if __name__ == "__main__":
    asyncio.run(main())
