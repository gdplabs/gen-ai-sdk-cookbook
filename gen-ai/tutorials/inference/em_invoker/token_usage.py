"""EM Invoker: token usage.

Reference: https://gdplabs.gitbook.io/sdk/gen-ai-sdk/tutorials/inference/em-invoker#token-usage
"""

import asyncio

from dotenv import load_dotenv
from gllm_inference.em_invoker import OpenAIEMInvoker
from gllm_inference.model import OpenAIEM


async def main() -> None:
    """Print the vectors count, token usage, and duration of one invocation."""
    load_dotenv()
    em_invoker = OpenAIEMInvoker(OpenAIEM.TEXT_EMBEDDING_3_SMALL, output_analytics=True)
    try:
        output = await em_invoker.invoke(["Hello world!", "Good morning!"])

        print(len(output.vectors))
        print(output.token_usage)
        print(output.duration)
    finally:
        await em_invoker.release_resources()


if __name__ == "__main__":
    asyncio.run(main())
