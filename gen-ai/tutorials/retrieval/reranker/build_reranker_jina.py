import asyncio
import os

from gllm_core.schema import Chunk
from gllm_retrieval.reranker import build_reranker

reranker = build_reranker(
    "jina/jina-reranker-v3",
    credentials=os.environ.get("JINA_API_KEY", "your-jina-api-key"),
    config={"top_n": 2},
)

chunks = [
    Chunk(id="1", content="Python is a programming language"),
    Chunk(id="2", content="Machine learning uses algorithms to learn from data"),
    Chunk(id="3", content="Deep learning is a subset of machine learning"),
]

# Building the reranker makes no network call. Only `rerank` does.
if "JINA_API_KEY" in os.environ:
    reranked = asyncio.run(reranker.rerank(chunks, "What is machine learning?"))
    for chunk in reranked:
        print(chunk.content)
