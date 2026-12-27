#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = ["fastmcp==3.4.7", "websockets==16.1.1"]
# ///
"""Phone exposes diagnostics only. Only the dashboard initiates tests."""
import sys

from fastmcp import FastMCP

from phone.audio import status

mcp = FastMCP("Phone")


@mcp.tool(annotations={"readOnlyHint": True, "openWorldHint": False})
def get_audio_health() -> dict:
    """Check audio paths and stream counts. This cannot verify a voice identity or call."""
    return status()


if __name__ == "__main__":
    if sys.argv[1:] == ["--http"]:
        mcp.run(transport="http", host="0.0.0.0", port=8000, path="/mcp",
                stateless_http=True, json_response=True, show_banner=False,
                uvicorn_config={"access_log": False})
    else:
        mcp.run(show_banner=False)
