"""Schema: attachment type.

Reference: https://gdplabs.gitbook.io/sdk/gen-ai-sdk/tutorials/inference/schema#attachment-type
"""

import asyncio
from pathlib import Path

from gllm_inference.schema import Attachment, AttachmentType


async def main() -> None:
    """Read the type derived from an attachment's MIME type."""
    attachment = Attachment.from_path(
        str(Path(__file__).parent / "data" / "sample.png")
    )
    print(attachment.type == AttachmentType.IMAGE)  # True


if __name__ == "__main__":
    asyncio.run(main())
