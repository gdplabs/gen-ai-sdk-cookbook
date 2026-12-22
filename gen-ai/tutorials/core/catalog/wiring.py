"""Stand-in application code for the catalog tutorial. No provider is called."""

import os

from gllm_core.catalog import ComponentConfig, Model, ModelCatalog
from gllm_core.schema import Component, main


class FakeLM:
    """Stands in for an LM invoker. A model with `config={"down": True}` always fails."""

    def __init__(self, model_id: str, api_key: str | None, down: bool = False) -> None:
        self.model_id = model_id
        self.api_key = api_key
        self.down = down

    def complete(self, prompt: str) -> str:
        if self.down:
            raise RuntimeError(f"{self.model_id} is down")
        return f"[{self.model_id}] {prompt}"


class FakeEM:
    """Stands in for an EM invoker."""

    def __init__(self, model_id: str, api_key: str | None) -> None:
        self.model_id = model_id
        self.api_key = api_key

    def embed(self, text: str) -> list[float]:
        return [float(len(text))]


class Summarizer(Component):
    """Summarizes text with an LM, and tries its backup LMs when the LM fails."""

    def __init__(self, lm: FakeLM, style: str = "short", fallback_lms: list[FakeLM] | None = None) -> None:
        self.lms = [lm, *(fallback_lms or [])]
        self.style = style

    @main
    async def summarize(self, text: str) -> str:
        for position, lm in enumerate(self.lms):
            try:
                return lm.complete(f"{self.style}: {text}")
            except RuntimeError:
                if position == len(self.lms) - 1:
                    raise
        raise RuntimeError("unreachable")


class KeywordSummarizer(Component):
    """Summarizes text without a model, by keeping its first words."""

    def __init__(self, max_words: int = 3) -> None:
        self.max_words = max_words

    @classmethod
    def short(cls) -> "KeywordSummarizer":
        return cls(max_words=1)

    @main
    async def summarize(self, text: str) -> str:
        return " ".join(text.split()[: self.max_words])


def build_keyword_summarizer(max_words: int = 3) -> KeywordSummarizer:
    """A builder function. It is stored by its registered name only."""
    return KeywordSummarizer(max_words=max_words)


class Translator(Component):
    """Needs a `target` input that the summarizers do not accept."""

    @main
    async def translate(self, text: str, target: str) -> str:
        return f"{target}: {text}"


class Embedder(Component):
    """Embeds text with an EM."""

    def __init__(self, em: FakeEM) -> None:
        self.em = em

    @main
    async def embed(self, text: str) -> list[float]:
        return self.em.embed(text)



def resolve_credentials(credentials: str | dict[str, str] | None) -> str | None:
    """Resolves an `env:NAME` reference. Any other value is used as it is. The catalog never does this for you."""
    if isinstance(credentials, str) and credentials.startswith("env:"):
        return os.environ.get(credentials.removeprefix("env:"))
    return credentials if isinstance(credentials, str) else None

def build_model(model: Model) -> FakeLM | FakeEM:
    """Your application decides how each model type is built. Credentials are resolved here, not in the catalog."""
    api_key = resolve_credentials(model.credentials)
    if model.model_type == "LLM":
        return FakeLM(model.model_id, api_key, **model.config)
    return FakeEM(model.model_id, api_key)


def create_component(item: ComponentConfig, model_catalog: ModelCatalog) -> Component:
    """The factory that `ComponentCatalog.get` calls to build each item.

    `item.models` maps an argument name to one model name, or to a tuple of names that become a list.
    """
    kwargs = dict(item.kwargs)
    for argument, names in item.models.items():
        if isinstance(names, str):
            kwargs[argument] = build_model(model_catalog.get(names))
        else:
            kwargs[argument] = [build_model(model_catalog.get(name)) for name in names]
    return item.factory(**kwargs)
