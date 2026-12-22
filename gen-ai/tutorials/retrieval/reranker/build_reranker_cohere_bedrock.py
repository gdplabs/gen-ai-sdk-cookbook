import asyncio
import os

from dotenv import load_dotenv
from gllm_core.schema import Chunk
from gllm_retrieval.reranker import build_reranker

load_dotenv()

reranker = build_reranker(
    "cohere-bedrock",
    config={
        "model_name": "cohere.rerank-v3-5:0",
        "region_name": "us-east-1",
        "credentials": {
            "access_key_id": os.environ.get("AWS_ACCESS_KEY_ID", "your-access-key-id"),
            "secret_access_key": os.environ.get("AWS_SECRET_ACCESS_KEY", "your-secret-access-key"),
        },
    },
)

chunks = [
    Chunk(id="1", content="Python is a programming language"),
    Chunk(id="2", content="Machine learning uses algorithms to learn from data"),
]


async def main():
    reranked = await reranker.rerank(chunks, "What is machine learning?")
    for chunk in reranked:
        print(chunk.content)


if "AWS_ACCESS_KEY_ID" in os.environ and "AWS_SECRET_ACCESS_KEY" in os.environ:
    asyncio.run(main())
else:
    print("Built a CohereBedrockReranker. Set AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY in .env to rerank.")
