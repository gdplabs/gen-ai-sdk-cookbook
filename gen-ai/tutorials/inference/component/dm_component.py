"""DM Component: a custom decision-model component.

Reference: https://gdplabs.gitbook.io/sdk/gen-ai-sdk/tutorials/inference/component#dm-component
"""

import asyncio

from dotenv import load_dotenv
from gllm_core.schema import main as component_main
from gllm_inference.component import DMComponent
from gllm_inference.schema import DMQuestion


class RefundDetectorComponent(DMComponent):
    """Detect whether a customer message requests a refund."""

    @component_main
    async def detect(self, message: str) -> float:
        """Return the probability that the message requests a refund."""
        self._check_accepted_input(message)
        output = await self._invoke_dm(
            state=self._to_dm_content(message),
            questions={
                "refund_requested": DMQuestion.noul(
                    instructions="Is the customer requesting a refund?"
                ),
            },
        )
        return output.answers["refund_requested"].noul


async def main() -> None:
    """Score one customer message."""
    load_dotenv()
    component = RefundDetectorComponent.from_config(model_id="typesafe/jev-latest")
    try:
        probability = await component.run(message="I would like to return my order.")
        print(probability)
    finally:
        await component.dm_invoker.release_resources()


if __name__ == "__main__":
    asyncio.run(main())
