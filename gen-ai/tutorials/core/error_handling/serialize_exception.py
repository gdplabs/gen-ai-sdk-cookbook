"""Error handling: serialize an exception.

Reference: https://gdplabs.gitbook.io/sdk/gen-ai-sdk/tutorials/core/error-handling#serialize-an-exception
"""

import json

from gllm_core.utils import serialize_exception


def main() -> None:
    """Serialize a caught exception and print it as JSON."""
    try:
        int("not a number")
    except ValueError as e:
        print(json.dumps(serialize_exception(e)))


if __name__ == "__main__":
    main()
