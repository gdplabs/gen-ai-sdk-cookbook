import asyncio
import os

from gllm_core.schema import Chunk
from gllm_retrieval.reranker import build_reranker

tei_url = os.environ.get("TEI_URL", "https://your-tei-endpoint.com/rerank")

reranker = build_reranker(
    f"tei/{tei_url}",
    credentials={"username": "your-username", "password": "your-password"},
    config={"timeout": 10},
)

chunks = [
    Chunk(id="1", content="Python is a programming language"),
    Chunk(id="2", content="Machine learning uses algorithms to learn from data"),
]

if "TEI_URL" in os.environ:
    reranked = asyncio.run(reranker.rerank(chunks, "What is machine learning?"))
    for chunk in reranked:
        print(chunk.content)
