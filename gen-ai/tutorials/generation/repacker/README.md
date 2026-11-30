## ⚙️ Prerequisites

Please refer to prerequisites [here](../../../../README.md).

## 🚀 Getting Started

1. **Clone the repository & open the directory**

   ```bash
   git clone https://github.com/gdplabs/gen-ai-sdk-cookbook.git
   cd gen-ai-sdk-cookbook/gen-ai/tutorials/generation/repacker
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
   >
   > ```env
   > UV_INDEX_GEN_AI_INTERNAL_USERNAME=oauth2accesstoken
   > UV_INDEX_GEN_AI_INTERNAL_PASSWORD="$(gcloud auth print-access-token)"
   > ```
   >
   > _Then run_
   >
   > ```bash
   > uv lock
   > uv sync
   > ```

3. **Run the scripts**

   Basic methods and modes:

   ```bash
   uv run repacker.py
   ```

   Advanced — size limits and custom size functions:

   ```bash
   uv run advanced_size_limits.py
   ```

   Advanced — batching with batch_size:

   ```bash
   uv run advanced_batch_size.py
   ```

   Advanced — over-budget chunks with `pack`:

   ```bash
   uv run advanced_pack.py
   ```

   Advanced — over-budget chunks with `pack` and `batch_size="auto"`:

   ```bash
   uv run advanced_pack_auto.py
   ```

## 📚 Reference

These examples are based on the [GL SDK Gitbook documentation Tutorial page](https://gdplabs.gitbook.io/sdk/gen-ai-sdk/tutorials/generation/repacker).