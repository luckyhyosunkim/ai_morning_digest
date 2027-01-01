"""Run the function add : $ uv run fastmcp call mcp_server/app.py add a=2 b=3"""

from fastmcp import FastMCP

mcp = FastMCP("Demo 🚀")


@mcp.tool
def add(a: int, b: int) -> int:
    """Add two numbers."""
    return a + b


if __name__ == "__main__":
    mcp.run()
