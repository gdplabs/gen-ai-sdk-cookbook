"""Retrying a Tool: retry failed invoke() calls with RetryConfig.

References:
    [1] https://gdplabs.gitbook.io/sdk/gen-ai-sdk/tutorials/core/tool#retrying-a-tool
"""

import asyncio

from gllm_core.retry import RetryConfig
from gllm_core.schema import tool

attempts = 0


@tool(retry_config=RetryConfig(max_retries=2))
async def fetch_status(service: str) -> str:
    """Get the status of a service."""
    global attempts
    attempts += 1
    if attempts < 3:
        raise ConnectionError("temporary failure")
    return f"{service} is healthy"


async def main():
    """Run a tool that succeeds on its third attempt."""
    result = await fetch_status.invoke(service="billing")  # succeeds on the third attempt
    print(f"Result after {attempts} attempts: {result}")


if __name__ == "__main__":
    asyncio.run(main())
