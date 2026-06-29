# MCP: Model Context Protocol

> A practical, from-scratch guide to understanding the Model Context Protocol — what problem it solves, how its architecture works, how to build and run servers, and where the ecosystem is heading.

---

## Table of Contents

- [Why MCP?](#why-mcp)
- [What Is MCP?](#what-is-mcp)
- [Core Architecture](#core-architecture)
  - [Host, Client, Server](#host-client-server)
  - [The 1-to-1 Client/Server Rule](#the-1-to-1-clientserver-rule)
- [Transports: Where Does the Server Live?](#transports-where-does-the-server-live)
  - [Local (STDIO)](#local-stdio)
  - [Remote (Streamable HTTP / SSE)](#remote-streamable-http--sse)
  - [The Proxy Workaround](#the-proxy-workaround)
- [Building Servers with the Python SDK](#building-servers-with-the-python-sdk)
  - [Server vs FastMCP vs FastMCP 2.0](#server-vs-fastmcp-vs-fastmcp-20)
  - [Ways to Build a Server](#ways-to-build-a-server)
  - [Ways to Run a Server](#ways-to-run-a-server)
- [Advanced Concepts](#advanced-concepts)
  - [Sampling](#sampling)
  - [Composability](#composability)
- [Tooling: MCP Inspector](#tooling-mcp-inspector)
- [The Future of MCP](#the-future-of-mcp)
- [Related Concepts: SCO & llms.txt](#related-concepts-sco--llmstxt)
- [My Project: A Shell Tool MCP Server](#my-project-a-shell-tool-mcp-server)
- [Resources](#resources)
- [Installation Prerequisites](#installation-prerequisites)

---

## Why MCP?

Say we want to build an AI agent that can read and send email.

To do that, we'd write some code — wrapped as a **tool** — that the agent calls to interact with the Gmail API. This can be done with a framework like LangChain (which actually ships with a built-in Gmail integration). But the key point stands: **we have to implement this ourselves.**

Now imagine our agent is a hit, and other people want the same email functionality in *their* agents.

- Our agent was built as a **Cursor** integration.
- A **Claude** user wants to use it → that needs *another* integration.
- Every new host means **writing the integration code all over again.**

This is the N×M problem: every host × every tool is a new piece of glue code.

MCP solves exactly this — by applying the **fundamental theorem of software engineering**:

> *"We can solve any problem by introducing an extra layer of abstraction."*

Instead of the agent talking directly to bespoke integration code, it talks through the **MCP Protocol** to an **MCP Server** (where the integration code actually lives):

```mermaid
graph TD
    A["Agent (Client)"] -- "MCP Protocol" --> S["MCP Server"]
    S -- "API" --> Slack["Slack"]
    S -- "API" --> Gmail["Gmail"]
    S -- "API" --> DB[("Database")]
```

Write the functionality **once**, expose it over MCP, and **any** MCP-compatible host can use it. → *The possibilities are endless.* :)

---

## What Is MCP?

**MCP is an open protocol that standardizes how applications provide context to LLMs.**

That "context" can be:

- additional information added to the prompt,
- which tool to invoke, or
- the prompt itself.

> In simple terms: **MCP lets your application and the AI talk to each other.**

A few definitions to anchor the vocabulary:

- **Prompt** — what we write to the LLM.
- **Tool** — an application capability that can be invoked (e.g. Google Drive).
- **Context** — how specifically we describe our request to the LLM. *"How long for my package to arrive?"* carries far less context than *"How long for my DHL package, number 765248900, to arrive?"*

**Advantages:**

- A huge library of pre-built integrations your LLM can plug straight into.
- Flexibility to switch between LLMs.
- Encourages best practices for data security.

---

## Core Architecture

### Host, Client, Server

```mermaid
graph LR
    subgraph Host["MCP Host (Claude Desktop, IDE, AI tools)"]
        C1["MCP Client"]
        C2["MCP Client"]
        C3["MCP Client"]
    end

    C1 <-- "MCP Protocol" --> S1["MCP Server A"]
    C2 <-- "MCP Protocol" --> S2["MCP Server B"]
    C3 <-- "MCP Protocol" --> S3["MCP Server C"]

    S1 --> GD["Google Drive"]
    S2 --> PG[("PostgreSQL")]
    S3 --> Web["Web APIs / GitHub / Slack"]
```

**MCP Host** — the application we want to enhance. Examples: Claude Desktop, IDEs (Cursor, Windsurf…), and AI tools/agents that support MCP. These are the apps we give external tools they didn't previously have.

**The right side** — the capabilities we want to expose: a database, a specific Web API, external tools, etc.

**MCP Server** — the component that *exposes* that right-side functionality. To speak the protocol, a server implements a defined set of methods: `listPrompts`, `getPrompt`, `listTools`, `callTool`, and so on.

> **The big win:** implement an MCP server once, and you can connect it to *any* application that supports the protocol. **Write functionality once, use it across many hosts.**

**MCP Client** — to connect servers to hosts, you go through a client. The client lives *inside* the host and talks to the server over the MCP protocol.

### The 1-to-1 Client/Server Rule

There is a strict **1-to-1 connection** between an MCP client and an MCP server. A single client cannot talk to multiple servers.

So if a host wants to use functionality from several servers, it needs **one client per server.**

```mermaid
graph LR
    subgraph Host["MCP Host"]
        CA["MCP Client"]
        CB["MCP Client"]
        CC["MCP Client"]
    end
    CA <--> SA["MCP Server"]
    CB <--> SB["MCP Server"]
    CC <--> SC["MCP Server"]
```

---

## Transports: Where Does the Server Live?

The MCP protocol defines *how* a client connects and talks to a server. But the server has to physically run somewhere — **locally or in the cloud** — and that choice determines the **transport type**.

### Local (STDIO)

Today this is the most popular way to use MCP servers, and historically it's how the protocol got popular. "Local" means the server runs on the **same machine** as the client.

Standard config example:

```json
{
  "mcpServers": {
    "playwright": {
      "command": "npx",
      "args": [
        "@playwright/mcp@latest"
      ]
    }
  }
}
```

A local server uses the **STDIO transport**. The config tells the client how to download the code (if it isn't already present) and how to run it. Above, the `npx` command points at a package; npx fetches and executes it.

A subtlety of local hosting: each MCP client spawns its **own server sub-process**. Same server code, but **different instances / different sub-processes**.

```mermaid
graph LR
    subgraph Machine["Same Machine"]
        Cl1["Client 1"] <-- "STDIO" --> Sv1["Server (sub-process 1)"]
        Cl2["Client 2"] <-- "STDIO" --> Sv2["Server (sub-process 2)"]
    end
```

Because client and server sub-processes share the machine, they communicate over the **STDIO channel**.

> ⚠️ **Security note:** local STDIO servers are essentially **remote code execution** on your machine — treat untrusted servers with caution.

### Remote (Streamable HTTP / SSE)

Now suppose the server runs on a *different* machine (a remote MCP server). Client and server are no longer co-located → **no STDIO channel.**

Instead they communicate over an **HTTP channel** (in MCP this is **Streamable HTTP**), or **SSE** (deprecated, but still used by many clients).

```mermaid
graph LR
    Client["MCP Client (local)"] <-- "Streamable HTTP / SSE" --> Remote["MCP Server (cloud / container)"]
    Remote --> Ext["External APIs / DB"]
```

Running the server remotely — ideally in the cloud, often inside a container — lets a **single server be shared by thousands of clients.** Benefits:

- Heavy computation runs off the local machine, saving local resources.
- Everyone uses the same **updated and maintained** code.
- To connect, the client just needs the **URL**.

### The Proxy Workaround

Problem: not every host supports HTTP directly.

Workaround: introduce a **local proxy**. The proxy talks to the local client over STDIO and forwards to the remote server over HTTP.

```mermaid
graph LR
    Client["MCP Client"] <-- "STDIO" --> Proxy["Local Proxy"]
    Proxy <-- "HTTP" --> Remote["Remote MCP Server"]
```

> Technically you *can* also use the HTTP channel for same-machine (local) communication — STDIO is not a hard requirement for local setups.

---

## Building Servers with the Python SDK

The implementation is, at first glance, straightforward for both STDIO and HTTP — see the official **Python SDK** for developing MCP servers.

### Server vs FastMCP vs FastMCP 2.0

When using the Python SDK, there are two main classes you can build on, plus an external evolution:

```python
# Low Level Server  (uv add "mcp[cli]")
from mcp.server.server import Server

# FastMCP 1.0  (uv add "mcp[cli]")
from mcp.server.fastmcp import FastMCP

# FastMCP 2.0  (uv add fastmcp)
from fastmcp import FastMCP
```

| Class | Package | Notes |
|-------|---------|-------|
| `Server` | `mcp[cli]` | **Low-level** implementation. Full control, more boilerplate. |
| `FastMCP` (1.0) | `mcp[cli]` | Higher-level wrapper. **Recommended** — simplifies development. |
| `FastMCP` (2.0) | `fastmcp` | Separate open-source package. Tons of production-grade features, highly maintained. **The most widely used wrapper for building MCPs.** |

### Ways to Build a Server

1. **Manually** — write hundreds of lines of Python or Node.
2. **AI coding IDE** — generate a server with Cursor or Claude Desktop.
3. **Community servers** — thousands of open-source servers you can use and modify.
4. **Official integrations** — companies (e.g. Cloudflare) maintain their own MCP servers, similar to how each company maintains its own LangChain product for open-source use.

### Ways to Run a Server

- **Locally** via STDIO
- **Remotely** via SSE / HTTP
- Inside a **Docker container**

---

## Advanced Concepts

### Sampling

Sampling lets the **server request the host to generate a completion** — effectively letting the server hand a prompt back to the LLM.

> A very powerful concept — but consider the **privacy and security** implications before using it.

### Composability

Composability means **any application can be both a client and a server** at the same time, allowing chains and graphs of MCP components.

---

## Tooling: MCP Inspector

**MCP Inspector** is an open-source project by Anthropic — an interactive dev tool to **test and debug MCP servers** (observability).

- No installation required — it runs via `npx`.
- Lets you connect to a server (STDIO or HTTP), then list **Resources**, **Resource Templates**, **Prompts**, and **Tools**, fire requests, and watch history + server notifications.

```bash
npx -y @modelcontextprotocol/inspector
```

---

## The Future of MCP

- **A marketplace for MCP** servers.
- **Transition to a Google-style search engine** for discovery.
- **Registry & discovery** — a central registry API where all MCP servers are listed and discoverable by anyone.
- **Verification & official servers** — to prevent malicious code spreading across the huge open-source community. This paves the way for **self-evolving agents that discover new capabilities at runtime.**
- **Native authentication support** (OAuth 2.0).
- The point is: **the possibilities are infinite.**

---

## Related Concepts: SCO & llms.txt

### Search Channel Optimization (SCO)

SCO for AI is the practice of optimizing digital content so it is easily **discoverable, accurately understood, and frequently cited** by AI-driven search engines, LLMs, and AI assistants.

### llms.txt

A standard file that helps LLMs and AI better understand and process website content. It usually lives in the **root directory** of a website and provides a concise, **machine-readable Markdown** summary of the site's most important content and structure.

Its purpose is to give the LLM context to process web content more accurately — and it can even improve SCO by making a site more accessible to AI-driven search engines.

| File | Use it when… | Trade-off |
|------|--------------|-----------|
| `llms.txt` | You have an AI agent or MCP server with a tool (e.g. Firecrawl) that can download website content. | Slower — the host must download the page, then retrieve the info. |
| `llms-full.txt` | You want much more detail. | Much larger file. |

**Example in the wild:** [`langchain-ai/mcpdoc`](https://github.com/langchain-ai/mcpdoc) fetches MCP documentation dynamically from the official site. Based on the user's question it finds the relevant URL (thanks to `llms.txt`) and returns the correct one.

---

## My Project: A Shell Tool MCP Server

**Goal:** create an MCP server from scratch that exposes a **tool** and a **resource**, integrate it into **Cursor** and **Claude**, and run it as a **Docker container.**

**Why containerize the server?**

- Isolates the environment.
- Enhances security.
- Improves portability and consistency of dependencies — so the server can run anywhere, including the cloud.

**The project:** *an MCP server that exposes a Shell (terminal) tool.*

> **Example:** ask the LLM to show the directories in your Documents folder. Normally it has no access — but through the MCP server it can list them for you.

**Open questions:**

- Can we use this online, or only with the desktop app?
- Can we make it appear automatically for every user, with no installation or plugin required?

---

## Resources

- **Quickstart (ready-to-use test):** <https://github.com/modelcontextprotocol/quickstart-resources>
- **Getting started / intro:** <https://modelcontextprotocol.io/docs/getting-started/intro>
- **Cursor docs:** <https://cursor.com/docs>
- **MCP crash course:** <https://github.com/emarco177/mcp-crash-course>
- **MCP server economics (TCO / business models / ROI):** <https://zeo.org/resources/blog/mcp-server-economics-tco-analysis-business-models-roi>
- **Uber Eats MCP server (yes, really):** <https://github.com/ericzakariasson/uber-eats-mcp-server>
- **mcpdoc (dynamic MCP docs via llms.txt):** <https://github.com/langchain-ai/mcpdoc>
- *To explore:* Awesome Copilot, Home Assistant.

---

## Installation Prerequisites

| Tool | Why |
|------|-----|
| **Python 3** | For the more advanced parts of the project. |
| **Cursor** | An AI-powered code editor — a specialized build of VS Code that integrates generative AI deeply into the core experience (not just as a plugin), while keeping all familiar features and plugin compatibility. |
| **Node.js** | Free, open-source, cross-platform JavaScript runtime for servers, web apps, CLI tools, and scripts. Useful for quick tests and better understanding. |

