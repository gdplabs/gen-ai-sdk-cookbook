import asyncio
import os

from dotenv import load_dotenv
from gllm_core.schema import Chunk
from gllm_retrieval.reranker import build_reranker

load_dotenv()

reranker = build_reranker(
    "tei",
    config={
        "url": os.environ.get("TEI_URL", "https://your-tei-endpoint.com/rerank"),
        "credentials": {"username": "your-username", "password": "your-password"},
        "timeout": 10,
    },
)

chunks = [
    Chunk(id="1", content="Python is a programming language"),
    Chunk(id="2", content="Machine learning uses algorithms to learn from data"),
]


async def main():
    try:
        reranked = await reranker.rerank(chunks, "What is machine learning?")
        for chunk in reranked:
            print(chunk.content)
    finally:
        await reranker.close()


if "TEI_URL" in os.environ:
    asyncio.run(main())
else:
    print("Built a TEIReranker. Set TEI_URL in .env to rerank.")
