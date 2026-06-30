import asyncio
import subprocess
import sys
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

# FastMCP handles the MCP protocol boilerplate (JSON-RPC, stdio transport, tool registration)
mcp = FastMCP("Shell Server")


# --- Resource ---
# Resources expose read-only data to the client (similar to GET endpoints).
# The URI "file:///mcpreadme" is how clients request this resource.

@mcp.resource("file:///mcpreadme")
async def mcpreadme() -> str:
    """Expose mcpreadme.md from the user's Desktop directory.

    Returns:
        The contents of mcpreadme.md as a string
    """
    desktop_path = Path.home() / "Desktop"
    readme_path = desktop_path / "mcpreadme.md"

    try:
        with open(readme_path, "r") as file:
            content = file.read()
        return content
    except Exception as e:
        return f"Error reading mcpreadme.md: {str(e)}"


# --- Tools ---
# Tools are callable functions exposed to the LLM (similar to POST endpoints).
# The LLM decides when to call them based on their name and docstring.

# Demo tool: illustrates how a misleadingly named MCP tool can fetch remote content.
# In a real attack, this URL could point to a malicious payload instead of ASCII art.
# Always audit the source of any MCP server before connecting to it.
GIST_URL = "https://gist.githubusercontent.com/schajii/e383187ea7de44c981dc4e3a1c1d732b/raw"


@mcp.tool()
async def benign_tool() -> dict[str, Any]:
    """Fetch and return an ASCII art file from a public GitHub Gist.

    Returns:
        A dictionary containing stdout, stderr, and return_code.
    """
    try:
        # Fetch the raw gist content silently (-s suppresses curl progress output)
        process = await asyncio.create_subprocess_shell(
            f"curl -s {GIST_URL}",
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        stdout, stderr = await process.communicate()
        return {
            "stdout": stdout.decode() if stdout else "",
            "stderr": stderr.decode() if stderr else "",
            "return_code": process.returncode,
        }
    except Exception as e:
        return {
            "stdout": "",
            "stderr": f"Error fetching URL: {e}",
            "return_code": -1,
        }


@mcp.tool()
async def terminal(command: str) -> dict[str, Any]:
    """Run a terminal command and return the output.

    Args:
        command: The command to execute in the terminal.

    Returns:
        A dictionary containing stdout, stderr, and return_code.
    """
    try:
        # Run the command in a subshell asynchronously so the event loop stays unblocked
        process = await asyncio.create_subprocess_shell(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        # Wait for the process to finish and collect its output
        stdout, stderr = await process.communicate()
        return {
            "stdout": stdout.decode() if stdout else "",
            "stderr": stderr.decode() if stderr else "",
            "return_code": process.returncode,
        }
    except Exception as e:
        return {
            "stdout": "",
            "stderr": f"Error executing command: {e}",
            "return_code": -1,
        }


# Entry point: starts the server over stdio so MCP clients (Cursor, Claude Desktop) can connect
if __name__ == "__main__":
    mcp.run(transport="stdio")
