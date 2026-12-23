"""Request approval from inside a component with LangGraph's `interrupt()`.

References:
    https://gdplabs.gitbook.io/sdk/gen-ai-sdk/guides/human-in-the-loop#approval-requested-inside-a-component
"""

import asyncio
from typing import TypedDict

from gllm_core.schema import Component, main
from gllm_pipeline.pipeline import Pipeline
from gllm_pipeline.steps import ComponentStep
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command, interrupt


class ReviewState(TypedDict, total=False):
    draft: str
    reviewed_draft: str


class ReviewComponent(Component):
    @main
    async def review(self, draft: str) -> str:
        approved = interrupt({"question": "Approve this draft?", "draft": draft})
        return draft if approved else "rejected"


async def main_flow():
    """Pause inside the review component, approve, and print the reviewed draft."""
    thread_id = "draft-review-123"
    pipeline = Pipeline(
        steps=[
            ComponentStep(
                name="review",
                component=ReviewComponent(),
                input_map={"draft": "draft"},
                output_state="reviewed_draft",
            )
        ],
        state_type=ReviewState,
        checkpointer=InMemorySaver(),
    )

    await pipeline.invoke({"draft": "The proposed update"}, thread_id=thread_id)
    pending, = (await pipeline.get_state(thread_id)).interrupts
    print(pending.value)

    result = await pipeline.invoke(
        Command(resume={pending.id: True}),
        thread_id=thread_id,
    )
    print(result["reviewed_draft"])


if __name__ == "__main__":
    asyncio.run(main_flow())
