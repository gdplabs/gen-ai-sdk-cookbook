"""Model catalog: hold models by name, and edit them while the application runs.

References:
    [1] https://gdplabs.gitbook.io/sdk/gen-ai-sdk/tutorials/core/catalog#models
"""

from gllm_core.catalog import Model, ModelCatalog
from gllm_core.exceptions import CoreValueError
from pydantic import ValidationError


def show(label: str, action) -> None:
    """Runs a change that should fail, and prints the first line of the error."""
    try:
        action()
    except (CoreValueError, ValidationError) as error:
        print(f"{label}: {str(error).splitlines()[0]}")


def main():
    model_catalog = ModelCatalog(
        [Model(name="fast_lm", model_type="LLM", model_id="openai/gpt-5-nano", credentials="env:OPENAI_API_KEY")]
    )
    print(model_catalog.get("fast_lm"))  # the credentials are not shown
    print("fast_lm" in model_catalog, model_catalog.names)

    # Edits apply at once, and are thread-safe.
    model_catalog.add(Model(name="strong_lm", model_type="LLM", model_id="openai/gpt-5-mini"))
    replaced = model_catalog.update(Model(name="strong_lm", model_type="LLM", model_id="openai/gpt-5"))
    print(replaced.model_id, "->", model_catalog.get("strong_lm").model_id)
    removed = model_catalog.remove("strong_lm")
    print(removed.name, model_catalog.names)

    # A failed change leaves the catalog as it was.
    show("same name", lambda: model_catalog.add(Model(name="fast_lm", model_type="LLM", model_id="openai/gpt-5")))
    show("unknown name", lambda: model_catalog.get("missing_lm"))
    show("unknown update", lambda: model_catalog.update(Model(name="x", model_type="LLM", model_id="openai/gpt-5")))
    show("no provider", lambda: Model(name="x", model_type="LLM", model_id="gpt-5"))
    show(
        "config is not plain data",
        lambda: model_catalog.add(Model(name="x", model_type="LLM", model_id="openai/gpt-5", config={"client": object()})),
    )


if __name__ == "__main__":
    main()
