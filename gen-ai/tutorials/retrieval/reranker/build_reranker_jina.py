import asyncio
import os

from dotenv import load_dotenv
from gllm_core.schema import Chunk
from gllm_retrieval.reranker import build_reranker

load_dotenv()

reranker = build_reranker(
    "jina",
    config={
        "model": "jina-reranker-v3",
        "credentials": os.environ.get("JINA_API_KEY", "your-jina-api-key"),
        "top_n": 2,
    },
)

chunks = [
    Chunk(id="1", content="Python is a programming language"),
    Chunk(id="2", content="Machine learning uses algorithms to learn from data"),
    Chunk(id="3", content="Deep learning is a subset of machine learning"),
]


async def main():
    try:
        reranked = await reranker.rerank(chunks, "What is machine learning?")
        for chunk in reranked:
            print(chunk.content)
    finally:
        await reranker.close()


if "JINA_API_KEY" in os.environ:
    asyncio.run(main())
else:
    print("Built a JinaReranker. Set JINA_API_KEY in .env to rerank.")
