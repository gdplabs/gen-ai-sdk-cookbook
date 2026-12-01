"""Delete and clear objects with the blob capability.

Reference: https://gdplabs.gitbook.io/sdk/gen-ai-sdk/tutorials/data-store#8-blob-methods
"""

import asyncio
import os

from dotenv import load_dotenv
from gllm_datastore.data_store.object_storage.data_store import ObjectStorageDataStore


async def main() -> None:
    """Delete single keys, then clear everything left under a prefix."""
    load_dotenv()
    store = ObjectStorageDataStore(
        endpoint_url=os.getenv("MINIO_ENDPOINT_URL", "http://localhost:9000"),
        bucket_name=os.getenv("MINIO_BUCKET", "my-bucket"),
        access_key=os.getenv("MINIO_ACCESS_KEY", "minioadmin"),
        secret_key=os.getenv("MINIO_SECRET_KEY", "minioadmin"),
        create_bucket=True,
    ).with_blob()
    for name in ("summary.pdf", "draft.pdf", "notes.txt"):
        await store.blob.put(f"reports/2026/{name}", b"example bytes")

    await store.blob.delete(["reports/2026/summary.pdf", "reports/2026/draft.pdf"])
    print(await store.blob.list(prefix="reports/2026/"))

    await store.blob.clear("reports/2026/")  # everything left under the prefix
    print(await store.blob.list(prefix="reports/2026/"))


if __name__ == "__main__":
    asyncio.run(main())
