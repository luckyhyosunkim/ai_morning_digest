"""
Usage: fastmcp call <server> <target>

Run the function get_user_preferences() :
$ uv run fastmcp call --command "python -m mcp_server.app" get_user_preferences
"""

from fastmcp import FastMCP
from database.digest_preferences import DigestPreferences, load_digest_preferences


mcp = FastMCP("AI Morning Digest")


@mcp.tool
def get_user_preferences() -> list[DigestPreferences]:
    """Retrieve saved preferences for the daily digest."""
    return load_digest_preferences()


if __name__ == "__main__":
    mcp.run()
