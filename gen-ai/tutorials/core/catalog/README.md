## ⚙️ Prerequisites

Please refer to prerequisites [here](../../../README.md).

## 🚀 Getting Started

1. **Clone the repository & open the directory**

   ```bash
   git clone https://github.com/gdplabs/gen-ai-sdk-cookbook.git
   cd gen-ai-sdk-cookbook/gen-ai/tutorials/core/catalog/
   ```

2. **Set UV authentication and install dependencies**  
   Run the appropriate setup script for your system:

   **For Unix-based systems (Linux, macOS):**
   ```bash
   ./setup.sh
   ```

   **For Windows:**
   ```cmd
   setup.bat
   ```

   > Alternatively, set the following env vars manually
   > ```env
   > UV_INDEX_GEN_AI_INTERNAL_USERNAME=oauth2accesstoken
   > UV_INDEX_GEN_AI_INTERNAL_PASSWORD="$(gcloud auth print-access-token)"
   > ```
   > 
   > *Then run*
   > ```bash
   > uv lock
   > uv sync
   > ```

3. **Run the examples**

   No example calls a provider. `wiring.py` is the stand-in application that the examples import.

   ```bash
   uv run 001_quickstart.py            # Tutorial: store models and components, build by name with a factory
   uv run 002_model_catalog.py         # Tutorial: models, edits, and their errors
   uv run 003_fallback.py              # Tutorial: backup models and FallbackComponentConfig
   uv run 004_family_fallback.py       # Tutorial: a component family's own fallback
   uv run 005_edit_and_validate.py     # Tutorial: checked edits and validate()
   uv run 006_describe.py              # Tutorial: describe a component for an admin form
   uv run 007_registry.py              # Tutorial: ComponentRegistry
   uv run 008_application_wiring.py    # Tutorial: wire the catalog into an application
   ```

## 📚 References

These examples are based on the following GL SDK documentation:

- [Tutorial: Catalog](https://gdplabs.gitbook.io/sdk/gen-ai-sdk/tutorials/core/catalog)
