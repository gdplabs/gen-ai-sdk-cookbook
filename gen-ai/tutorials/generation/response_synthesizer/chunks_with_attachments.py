"""Response Synthesizer: chunks with attachments.

Reference: https://gdplabs.gitbook.io/sdk/gen-ai-sdk/tutorials/generation/response-synthesizer#chunks-with-attachments
"""

import asyncio
from pathlib import Path

from dotenv import load_dotenv
from gllm_core.schema import Chunk
from gllm_generation.response_synthesizer import ResponseSynthesizer


async def main() -> None:
    """Answer from image and text chunks with the stuff, refine and map-reduce strategies."""
    load_dotenv()
    image = Path(__file__).parent / "data" / "dog.png"
    chunks = [
        Chunk(content=image.read_bytes()),
        Chunk(content="This photo was taken in Sumatra."),
    ]
    model_id = "openai/gpt-5-nano"
    synthesizers = (
        ResponseSynthesizer.preset.stuff(model_id=model_id),
        ResponseSynthesizer.preset.refine(model_id=model_id),
        ResponseSynthesizer.preset.map_reduce(
            map_model_id=model_id, reduce_model_id=model_id
        ),
    )
    for synthesizer in synthesizers:
        print(
            await synthesizer.synthesize(
                query="Which animal is shown, and where?", chunks=chunks
            )
        )


if __name__ == "__main__":
    asyncio.run(main())
