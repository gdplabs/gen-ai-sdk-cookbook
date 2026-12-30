"""Pass application context to the decision-model guardrail.

References:
    [1] https://gdplabs.gitbook.io/sdk/gen-ai-sdk/tutorials/security-and-privacy/guardrail#policy-based-decision-model-checks-default-engine
"""

import asyncio
import os

from dotenv import load_dotenv
from gllm_guardrail import DMGuardrailEngine, DMGuardrailEngineConfig, GuardrailManager


async def main() -> None:
    """Send engine-level and request-level context with a check."""
    load_dotenv()
    engine = DMGuardrailEngine.from_config(
        model_id="openrouter/typesafe/jev-1.14",
        credentials=os.environ["OPENROUTER_API_KEY"],
        engine_config=DMGuardrailEngineConfig(context={"tenant": "northwind"}),
    )
    try:
        result = await engine.check_input(
            "Can you review this request?",
            context={"request_id": "req-17"},
        )
        print(result.is_safe, result.reason)

        guardrail = GuardrailManager(engine=engine)
        result = await guardrail.check_content(
            "Can you review this request?",
            engine_kwargs={"context": {"request_id": "req-18"}},
        )
        print(result.is_safe, result.reason)
    finally:
        await engine.dm_invoker.release_resources()


if __name__ == "__main__":
    asyncio.run(main())
