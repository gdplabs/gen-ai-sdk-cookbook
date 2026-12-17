from gllm_core.catalog import Model
from gllm_retrieval.reranker import build_reranker

model = Model(
    name="main_reranker",
    model_type="RERANKER",
    model_id="jina/jina-reranker-v3",
    credentials="your-jina-api-key",
    config={"top_n": 5},
)

reranker = build_reranker(model.model_id, model.credentials, model.config)
print(type(reranker).__name__)
