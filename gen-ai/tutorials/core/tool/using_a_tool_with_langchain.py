"""Using a Tool with LangChain: convert a Tool with to_langchain().

References:
    [1] https://gdplabs.gitbook.io/sdk/gen-ai-sdk/tutorials/core/tool#using-a-tool-with-langchain
"""

from gllm_core.schema import tool


@tool
def multiply(a: int, b: int) -> int:
    """Multiply two integers."""
    return a * b


def main():
    """Call a converted tool through the LangChain interface."""
    lc_tool = multiply.to_langchain()
    result = lc_tool.invoke({"a": 6, "b": 7})  # 42
    print(f"LangChain tool result: {result}")


if __name__ == "__main__":
    main()
