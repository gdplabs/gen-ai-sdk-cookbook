"""DM Router: routing attachments.

Reference: https://gdplabs.gitbook.io/sdk/gen-ai-sdk/tutorials/orchestration/routing/dm-router#attachments
"""

import asyncio
from pathlib import Path

from dotenv import load_dotenv
from gllm_inference.dm_invoker import build_dm_invoker
from gllm_inference.schema import Attachment
from gllm_pipeline.router import DMRouter


async def main() -> None:
    """Route a text and an image together."""
    load_dotenv()
    dm_invoker = build_dm_invoker(model_id="openai/gpt-6-luna")
    router = DMRouter(
        dm_invoker=dm_invoker,
        route_criteria={"billing": "Receipts and invoices", "general": None},
        default_route="general",
    )
    image = Attachment.from_path(str(Path(__file__).parent / "data" / "dog.png"))
    try:
        print(await router.route(["Please check this", image]))
    finally:
        await dm_invoker.release_resources()


if __name__ == "__main__":
    asyncio.run(main())
