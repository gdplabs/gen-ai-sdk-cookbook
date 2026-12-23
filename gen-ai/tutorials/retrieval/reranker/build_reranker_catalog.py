from gllm_core.catalog import Model
from gllm_retrieval.reranker import build_reranker

# The type goes in `model_id`'s place: here `config` holds every option, including the model and credentials.
model = Model(
    name="main_reranker",
    model_type="RERANKER",
    model_id="jina/jina-reranker-v3",
    credentials="your-jina-api-key",
    config={"top_n": 5},
)

provider, _, model_name = model.model_id.partition("/")
reranker = build_reranker(provider, {**model.config, "model": model_name, "credentials": model.credentials})
print(type(reranker).__name__)
