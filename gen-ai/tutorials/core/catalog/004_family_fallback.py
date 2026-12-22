"""Family fallback: a chain of one family that has `with_fallbacks` uses the family's own fallback.

References:
    [1] https://gdplabs.gitbook.io/sdk/gen-ai-sdk/tutorials/core/catalog#family-fallback
"""

import asyncio

from gllm_core.catalog import ComponentCatalog, ComponentConfig, FallbackComponentConfig, ModelCatalog
from gllm_core.schema import Component, main


class Formatter(Component):
    """A family of components. It has its own fallback, `with_fallbacks`."""

    def with_fallbacks(self, fallbacks: list["Formatter"]) -> "FallbackFormatter":
        return FallbackFormatter(self, fallbacks)

    @main
    async def format(self, text: str) -> str:
        raise NotImplementedError


class UpperFormatter(Formatter):
    @main
    async def format(self, text: str) -> str:
        return text.upper()


class BrokenFormatter(Formatter):
    @main
    async def format(self, text: str) -> str:
        raise RuntimeError("broken")


class FallbackFormatter(Formatter):
    """The family's fallback. It can run its own checks, such as the output mode of each candidate."""

    def __init__(self, primary: Formatter, fallbacks: list[Formatter]) -> None:
        self.candidates = [primary, *fallbacks]

    @main
    async def format(self, text: str) -> str:
        for candidate in self.candidates[:-1]:
            try:
                return await candidate.run(text=text)
            except RuntimeError:
                continue
        return await self.candidates[-1].run(text=text)


async def main_func():
    catalog = ComponentCatalog(
        ModelCatalog(),
        [
            ComponentConfig(name="broken", factory=BrokenFormatter),
            ComponentConfig(name="upper", factory=UpperFormatter),
            FallbackComponentConfig(name="formatter", primary="broken", fallbacks=("upper",)),
        ],
    )
    formatter = catalog.get("formatter")
    print(type(formatter).__name__)  # FallbackFormatter, not FallbackComponent
    print(await formatter.run(text="catalog"))


if __name__ == "__main__":
    asyncio.run(main_func())
