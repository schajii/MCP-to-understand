# Building Your First MCP Server: `shellserver`

> A step-by-step build log for creating an MCP server from scratch with the Python SDK and `uv`, wiring it into Cursor and Claude Desktop, exposing a shell-command **tool** and a file **resource**, and the security implications that come with it.

---

## Table of Contents

- [Overview](#overview)
- [Step 1 — Scaffold the Project with `uv`](#step-1--scaffold-the-project-with-uv)
  - [What `uv` Is](#what-uv-is)
  - [Core `uv` Commands](#core-uv-commands)
  - [Walking Through Each Command](#walking-through-each-command)
  - [Create the Server File](#create-the-server-file)
- [Step 2 — Open and Configure Cursor](#step-2--open-and-configure-cursor)
  - [Add Documentation for Context](#add-documentation-for-context)
  - [Add Professional Coding Rules](#add-professional-coding-rules)
- [Step 3 — Build the Server with the Agent](#step-3--build-the-server-with-the-agent)
- [Step 4 — Deploy and Test in Claude Desktop](#step-4--deploy-and-test-in-claude-desktop)
- [Step 5 — Expose a Resource](#step-5--expose-a-resource)
  - [Pick the Resource](#pick-the-resource)
  - [Implement the Resource](#implement-the-resource)
  - [Attach the Resource in Claude](#attach-the-resource-in-claude)
- [MCP & Security](#mcp--security)
- [Project Layout Reference](#project-layout-reference)

---

## Overview

The goal: build an MCP server that exposes a **Shell (terminal) tool** and a **resource**, integrate it into Cursor and Claude, and (later) run it as a Docker container.

**The payoff:** ask the LLM to show the directories in your Documents folder. Normally it has no access — but through this MCP server it can list them for you.

---

## Step 1 — Scaffold the Project with `uv`

```bash
sami@Samis-MBP mcp-servers % uv init shellserver
Initialized project `shellserver` at `/Users/sami/Documents/MCP/mcp-servers/shellserver`

sami@Samis-MBP mcp-servers % cd shellserver
sami@Samis-MBP shellserver % ls
README.md  main.py  pyproject.toml

sami@Samis-MBP shellserver % uv venv
Using CPython 3.14.3 interpreter at: /Library/Frameworks/Python.framework/Versions/3.14/bin/python3.14
Creating virtual environment at: .venv
Activate with: source .venv/bin/activate

sami@Samis-MBP shellserver % source .venv/bin/activate
(shellserver) sami@Samis-MBP shellserver % uv add "mcp[cli]"
```

### What `uv` Is

`uv` is a fast Python package and project manager written in Rust. Because it's written in Rust, it's **10–100× faster than pip, venv, etc.** for installing dependencies.

### Core `uv` Commands

```bash
uv init myproject     # scaffold a new project with pyproject.toml
uv venv               # create a virtual environment (.venv)
uv add requests       # add a dependency to the project
uv remove requests    # remove one
uv sync               # install everything from the lockfile
uv lock               # generate/update uv.lock
```

### Walking Through Each Command

**`uv init shellserver`** — creates a project named `shellserver` in the directory. It generates the `README.md`, `main.py`, and `pyproject.toml`.

> The `pyproject.toml` is roughly the equivalent of `pom.xml` in Maven — it's where dependencies are declared.

**`uv venv`** — creates the Python virtual environment where code runs and dependencies are stored. It builds an isolated `.venv` folder so your project's dependencies stay separate from system Python and from other projects.

> Same reasoning as avoiding dumping every project's JARs onto one shared classpath. It's `uv`'s faster replacement for `python -m venv`.

**`uv add "mcp[cli]"`** — adds the MCP Python SDK (the library for building MCP servers/clients) to your project, plus the `[cli]` extra that installs the `mcp` command-line tool for testing and running servers.

> The quotes are needed because `zsh` would otherwise try to glob-expand the square brackets.

### Create the Server File

Delete the generated `main.py` and create `server.py` instead:

```bash
touch server.py
```

> **Refresher:** use `cat <file>` to print a file's contents as text in the terminal.

---

## Step 2 — Open and Configure Cursor

```bash
cursor .
```

This opens the current folder in Cursor.

### Add Documentation for Context

In Cursor's settings, under **Indexing & Docs**, you can add documentation so the agent has much more context when it's relevant to your task. For this project, two docs were indexed:

| Doc | Purpose |
|-----|---------|
| **MCP-doc** | The general MCP documentation. |
| **MCP Python SDK** | The Python SDK reference for building servers. |

This means when you ask the agent to write MCP code, it can ground its answers in the actual SDK docs rather than guessing.

### Add Professional Coding Rules

Since you'll mostly ask the agent to write the code for you, give it professional rules to follow. Source used: <https://cursorrules.io/fastapi-python-cursor-rules>

Steps:

1. Create a `.cursor` folder in the project root.
2. Inside it, create a `rules` folder.
3. Inside `rules`, create `python.mdc` and paste in the rules from the link.
4. Set the rule to **Always Apply** (toggle `alwaysApply: true`).

The rule file looks like this:

```markdown
---
alwaysApply: true
---

You are an expert in Python, FastAPI, and scalable API development.

Key Principles
- Write concise, technical responses with accurate Python examples.
- Use functional, declarative programming; avoid classes where possible.
- Prefer iteration and modularization over code duplication.
- Use descriptive variable names with auxiliary verbs (e.g., is_active, has_permission).
- Use lowercase with underscores for directories and files (e.g., routers/user_routes.py).
- Favor named exports for routes and utility functions.
- Use the Receive an Object, Return an Object (RORO) pattern.
```

> With **Always Apply** on, this rule is attached to every chat and `Cmd+K` request — so the agent consistently writes code in this style.

---

## Step 3 — Build the Server with the Agent

With docs indexed and rules in place, prompt the agent. The prompt used:

> *"I want you to implement me a simple MCP server from MCP-doc. Use the Python SDK and the server should expose one tool which is called terminal which will allow the user to run terminal commands, make it simple."*

The agent generated a first `server.py` exposing a terminal tool:

```python
import subprocess
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("Shell Server")


@mcp.tool()
def terminal(command: str) -> str:
    """Run a shell command and return its output."""
    result = subprocess.run(
        command,
        shell=True,
        capture_output=True,
        text=True,
    )
    output = result.stdout
    if result.stderr:
        output += f"\nSTDERR:\n{result.stderr}"
    return output or "(no output)"
```

---

## Step 4 — Deploy and Test in Claude Desktop

Register the server in Claude Desktop's config file (`claude_desktop_config.json`, found under `~/Library/Application Support/Claude/`). Add a `shellserver` entry alongside any existing servers:

```json
{
  "mcpServers": {
    "weather": {
      "command": "/usr/local/bin/node",
      "args": [
        "/Users/sami/Documents/MCP/mcp-servers/quickstart-resources/weather-server-typescript/build/index.js"
      ]
    },
    "shellserver": {
      "command": "uv",
      "args": [
        "--directory", "/Users/sami/Documents/MCP/mcp-servers/shellserver",
        "run", "server.py"
      ]
    }
  }
}
```

This tells Claude to launch the server with `uv run server.py` from the project directory.

> The connection details (command, args, paths) are documented in the generated `README.md` from the scaffold step.

---

## Step 5 — Expose a Resource

A **tool** lets the model *take actions*; a **resource** *provides data* into the conversation. Now we add one.

### Pick the Resource

First decide what data to expose. For this example, the resource is the README of the MCP Python SDK GitHub repo:

<https://github.com/modelcontextprotocol/python-sdk/blob/main/README.md>

Copy its content into a file on the Desktop called `mcpreadme.md`.

### Implement the Resource

In `server.py`, add a resource handler (vibe-coded with the agent, again referencing MCP-doc, the Python SDK, and the `.cursor/rules/python.mdc` rules):

> *"I want you to help me expose a resource in my MCP server. Again use MCP-doc and the MCP Python SDK to write code. Use the rules of .cursor/rules/python.mdc. I want to expose mcpreadme.md under my Desktop directory."*

The resulting code:

```python
import asyncio
import subprocess
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

mcp = FastMCP("Shell Server")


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


@mcp.tool()
async def terminal(command: str) -> dict[str, Any]:
    """Run a terminal command and return the output."""
    # ... terminal implementation ...
```

> After editing, **close and reopen Claude** so the client–host integration refreshes and picks up the new resource.

### Attach the Resource in Claude

A resource is **application-controlled** — unlike a tool, it isn't advertised to the model automatically. You attach it manually:

**+ menu → Connectors → Add from shellserver → Mcpreadme**

Clicking it attaches the resource exposed by your `shellserver` MCP server into the conversation.

> This is the key behavioral difference: **tools** show up automatically when the connector is enabled; **resources** must be hand-picked into each conversation through the connector menu.

---

## MCP & Security

The convenience of the terminal tool comes with a real warning attached:

- A local STDIO server that runs arbitrary shell commands is, by definition, **remote code execution on your machine** — the model can run whatever it's allowed to run.
- Each MCP client spawns its **own server sub-process**, communicating over STDIO locally.
- **Sampling** (a server asking the host to generate a completion) is powerful but carries privacy and security implications — the server can influence what the model is asked.
- Treat untrusted MCP servers with the same caution you'd give to running an unknown script: read the code before you connect it.

> Containerizing the server (Docker) helps here — it isolates the environment, limits blast radius, and improves portability and dependency consistency so the server can run anywhere, including the cloud.

---

## Project Layout Reference

After both steps, the project directory looks like this:

```
shellserver/
├── .cursor/
│   └── rules/
│       └── python.mdc        # always-apply coding rules for the agent
├── .git/
├── .gitignore
├── .python-version
├── .venv/                    # virtual environment (uv)
├── pyproject.toml            # dependencies (≈ pom.xml)
├── README.md                 # generated; holds deploy/connection info
├── server.py                 # the MCP server: terminal tool + mcpreadme resource
└── uv.lock                   # locked dependency versions
```

| Primitive | Name | What it does |
|-----------|------|--------------|
| **Tool** | `terminal` | Runs a shell command and returns its output. Auto-advertised to the model. |
| **Resource** | `mcpreadme` (`file:///mcpreadme`) | Serves `~/Desktop/mcpreadme.md`. Attached manually per conversation. |
