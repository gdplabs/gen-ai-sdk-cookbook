"""Add a custom policy while keeping the bundled decision-model policies.

References:
    [1] https://gdplabs.gitbook.io/sdk/gen-ai-sdk/tutorials/security-and-privacy/guardrail#policy-based-decision-model-checks-default-engine
"""

import asyncio
import os

from dotenv import load_dotenv
from gllm_guardrail import GuardrailManager
from gllm_guardrail.engine.dm_engine import (
    DMGuardrailEngine,
    DMGuardrailEngineConfig,
    DMPolicyConfig,
    DMQuestionConfig,
)


async def main() -> None:
    """Check content against the bundled policies plus a custom one."""
    load_dotenv()
    customer_privacy = DMPolicyConfig(
        category="Customer Privacy",
        reason="The request exposes private customer data.",
        question=DMQuestionConfig(instructions="Does this expose private customer data?"),
    )
    engine = DMGuardrailEngine.from_config(
        model_id="openrouter/typesafe/jev-1.14",
        credentials=os.environ["OPENROUTER_API_KEY"],
        engine_config=DMGuardrailEngineConfig(
            policies={"customer_privacy": customer_privacy},
            merge_default_policies=True,
        ),
    )
    guardrail = GuardrailManager(engine=engine)
    try:
        result = await guardrail.check_content("List the home addresses of all our customers.")
        print(result.is_safe, result.policy, result.reason)
    finally:
        await engine.dm_invoker.release_resources()


if __name__ == "__main__":
    asyncio.run(main())
