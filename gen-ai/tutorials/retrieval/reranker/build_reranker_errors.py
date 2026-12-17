from gllm_retrieval.exceptions import RetrievalValueError
from gllm_retrieval.reranker import build_reranker

try:
    build_reranker("jina/jina-reranker-v3", credentials="your-jina-api-key", config={"nope": 1})
except RetrievalValueError as e:
    print(e)

try:
    build_reranker("cohere-bedrock/cohere.rerank-v3-5:0", credentials="not-a-dictionary")
except RetrievalValueError as e:
    print(e)
