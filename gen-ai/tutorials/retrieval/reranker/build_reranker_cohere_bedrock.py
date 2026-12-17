import asyncio
import os

from gllm_core.schema import Chunk
from gllm_retrieval.reranker import build_reranker

reranker = build_reranker(
    "cohere-bedrock/cohere.rerank-v3-5:0",
    credentials={
        "access_key_id": os.environ.get("AWS_ACCESS_KEY_ID", "your-access-key-id"),
        "secret_access_key": os.environ.get("AWS_SECRET_ACCESS_KEY", "your-secret-access-key"),
    },
    config={"region_name": "us-east-1"},
)

chunks = [
    Chunk(id="1", content="Python is a programming language"),
    Chunk(id="2", content="Machine learning uses algorithms to learn from data"),
]

if "AWS_ACCESS_KEY_ID" in os.environ:
    reranked = asyncio.run(reranker.rerank(chunks, "What is machine learning?"))
    for chunk in reranked:
        print(chunk.content)
