# AI Context Flow MCP Server

**Universal memory for AI agents and tools. Save, organize and search context anywhere.**

[![MCP Registry](https://img.shields.io/badge/MCP_Registry-published-brightgreen)](https://registry.modelcontextprotocol.io/?q=ai-context-flow)
[![Smithery](https://img.shields.io/badge/Smithery-listed-blue)](https://smithery.ai/servers/plurality-network/ai-context-flow)
[![Version](https://img.shields.io/github/v/release/Web3-Plurality/plurality-mcp-server)](https://github.com/Web3-Plurality/plurality-mcp-server/releases)
[![Python](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/)

<!-- mcp-name: network.plurality/ai-context-flow -->

---

An [Model Context Protocol](https://modelcontextprotocol.io/) server that gives any MCP-compatible AI client persistent memory — documents, notes, conversations, and files stored across organized memory buckets with semantic search. Supports OAuth and Personal Access Tokens (PAT) based authentication.

## Why use this?

- **Memory Studio** — a personal knowledge base and second brain where you organize context into memory buckets, review saved content, and manage what your AI agents know.
- **Save important chats** — directly from within Claude, ChatGPT, Cursor, and other AI tools into the relevant memory bucket
- **Shared persistent memory** across all your agents — Claude Code, Lovable, Cursor, OpenClaw and more all access the same context
- **Semantic search** — find relevant memories using natural language, not just keywords
- **Share buckets with other people** — collaborate by giving others access to your context
- **Works everywhere** — any MCP-compatible client can connect

We also have a [Chrome extension](https://chromewebstore.google.com/detail/ai-context-flow-use-your/cfegfckldnmbdnimjgfamhjnmjpcmgnf) called AI Context Flow that lets you capture and use context on any website. It comes with a built-in chat agent (30+ models) that opens as a sidebar on any page — talk to your memories, answer questions from your stored context, and surface connections across everything you've saved. You can use the MCP Server alongside the extension to get full feature set of the product. 

<div align="center">
  <a href="https://www.youtube.com/watch?v=0bC4-hzUiks">
    <img src="https://img.youtube.com/vi/0bC4-hzUiks/sddefault.jpg" alt="Watch the demo" width="600">
  </a>
  <p><em>▶️ Watch the demo</em></p>
</div>


📖 [Full documentation](https://docs.plurality.network/the-plurality-mcp-server) · 🌐 [Website](https://plurality.network/ai-context-flow) · 🧩 [Chrome Extension](https://chromewebstore.google.com/detail/ai-context-flow-use-your/cfegfckldnmbdnimjgfamhjnmjpcmgnf) · 🧠 [Memory Studio](https://app.plurality.network)

---

## Quick connect (production)

Production URL: `https://app.plurality.network/mcp`

The server supports **OAuth 2.1 with PKCE** (for interactive clients) and **Personal Access Tokens** (for headless agents and CI). Most clients handle the OAuth flow automatically.

Works with Claude Desktop, Claude Code, ChatGPT, Cursor, and any MCP-compatible client.

→ **[Step-by-step setup guides for all supported clients](https://docs.plurality.network/the-plurality-mcp-server/connect-your-agents-via-mcp)**

---

## Add a system prompt

The server sends short usage instructions when a client connects. Not every client passes them to the model. If your AI doesn't use your memory when you expect it to, add this text to your app's own instructions:

```
I use AI Context Flow as my memory across AI apps. It holds my projects, clients, documents, notes and earlier decisions, organized in buckets.

When my request touches my work, a project, a person or something we decided before, check AI Context Flow before you answer or guess:
- To find something on a topic, use search_memory. It works best with English queries.
- To find something I name, or to see what I have saved, use get_user_memory_buckets.
- Open the most relevant item with read_context before you rely on its details. For long items, read only the part you need.
- Use what you find without asking me to repeat it, and tell me which item you used.
- If my saved memory and what I tell you now disagree, ask me which is current.

When I ask you to save something:
- Save it to the bucket I name. If I name none, suggest the best fitting bucket or a new one, and check with me.
- If an item on the same topic already exists, update it with replace_context_content instead of saving a copy.
- Give it a short, clear title and keep related points in one item.

If AI Context Flow is not connected, continue normally.
```

Where to add it:

- **Chat apps (Claude, ChatGPT):** the custom instructions in your settings, or the instructions of a single project
- **Claude Code:** `CLAUDE.md` in your project
- **Cursor and other editors:** the rules for your project or user

The text says how to save, not when. If you want a fixed rule, add your own line, for example "Ask me before you save anything" or "Save decisions to my Work bucket". It fits ChatGPT's 1,500-character limit for custom instructions.

---

## Tools

All 19 tools carry MCP annotations (`title`, `readOnlyHint`, `destructiveHint`, `idempotentHint`, `openWorldHint`). Every tool talks only to the AI Context Flow backend (`openWorldHint: false`). Clients such as Claude and ChatGPT run read-only tools without a prompt and ask for confirmation before destructive ones.

### Read

| Tool | Title | Description |
|------|-------|-------------|
| `get_user_memory_buckets` | List memory buckets | List owned and shared memory buckets with their items (or only trashed items) |
| `list_items_in_memory_bucket` | List items in a bucket | List the items in one bucket with metadata (no content) |
| `search_memory` | Search memory | Semantic search across buckets with previews and relevance scores (max 20 results) |
| `read_context` | Read a memory item | Read an item's content, 20 chunks per page by default |
| `get_context_versions` | List item versions | List an item's version history: who edited it, when, and whether each version is restorable |
| `read_context_version` | Read an item version | Read the content of one historical version |
| `get_bucket_activity` | Show bucket activity | Recent activity in a bucket (created, edited, moved, deleted…) and who did it |
| `get_bucket_access` | Show who can access a bucket | List collaborators on a bucket you own and their roles |

### Write

Not destructive: these tools add data and don't overwrite or remove anything.

| Tool | Title | Description |
|------|-------|-------------|
| `save_memory` | Save text to memory | Save text as a new item in a bucket |
| `create_memory_bucket` | Create memory bucket | Create a new, empty bucket |
| `copy_context` | Copy item to another bucket | Copy an item into another bucket; the original stays in place |
| `duplicate_bucket` | Duplicate bucket | Copy a whole bucket and all its items into a new bucket |
| `restore_context` | Restore item from trash | Restore a trashed item within the plan's restore window (idempotent) |

### Edit / delete

Destructive: these tools change or remove existing data, so clients ask for confirmation first.

| Tool | Title | Description |
|------|-------|-------------|
| `update_context_metadata` | Edit item title/description | Change an item's title and/or description (content untouched) |
| `replace_context_content` | Replace item content | Replace an item's whole content; the prior version is kept in history |
| `delete_context` | Move item to trash | Move an item to trash (restorable within the plan's restore window) |
| `move_context` | Move item to another bucket | Move an item to a different bucket |
| `restore_context_to_version` | Roll item back to a version | Make a historical version current again; the current content is archived |
| `rename_bucket` | Rename bucket | Rename a bucket you own |

Failures come back as MCP tool errors (`isError: true`) with a short, actionable message. Invalid IDs and empty inputs are rejected before any backend call.

Run `uv run python scripts/check_tool_metadata.py` to verify every tool has a title and the required annotations, and that the server instructions only name existing tools.

---

## Authentication

The MCP server accepts two auth methods:

| Method | When to use | Browser required? |
|--------|-------------|-------------------|
| **OAuth 2.1 + PKCE** | Interactive clients: Claude Desktop, Web, Code, ChatGPT | Yes (one-time) |
| **Personal Access Token (PAT)** | Headless agents, CI runners, custom integrations, n8n, LangChain | No |

### Using a Personal Access Token

1. Sign in to the [dashboard](https://app.plurality.network), open **Connect via MCP → Manage tokens**
2. Click **Create token**, give it a name and optional expiry, copy the `plur_pat_…` value
3. Configure your client to send it as a Bearer token:

```
Authorization: Bearer plur_pat_...
```

PATs require a **paid plan**. They auto-revoke at expiry, can be rotated with a configurable grace period (default 7 days), and can be immediately revoked from the dashboard. They are stored hashed and never appear in logs.

### OAuth details

The server uses [Ory Hydra](https://www.ory.sh/hydra/) as the OAuth2/OIDC provider:

| Property | Value |
|----------|-------|
| Algorithm | RS256 |
| Issuer | `https://app.plurality.network` (prod) |
| Scope | `openid offline_access mcp:tools` |
| Access token TTL | 15 minutes |
| Refresh token TTL | 720 hours |
| Discovery | `https://app.plurality.network/.well-known/oauth-authorization-server` |
| Dynamic Client Registration | `https://app.plurality.network/register` |

<details>
<summary><strong>OAuth2 flow (step by step)</strong></summary>

1. **Client discovers auth server** — fetches `/.well-known/oauth-protected-resource` from Traefik
2. **Client registers** — calls `/register` (Dynamic Client Registration) to get `client_id`/`client_secret`. The API Gateway proxies this to Hydra, injecting the `mcp:tools` scope
3. **User authenticates** — browser opens Hydra's login flow, which redirects to the frontend's login/consent pages
4. **Token issued** — Hydra returns a JWT access token (RS256, 15min TTL) with the user's ID as the `sub` claim and `mcp:tools` scope
5. **Authenticated requests** — client includes `Authorization: Bearer <token>` on all MCP requests
6. **MCP server validates** — JWT signature verified locally against Hydra's JWKS public keys (cached 1 hour), `mcp:tools` scope is checked
7. **API Gateway access** — MCP server forwards the Bearer token when calling API Gateway endpoints for data retrieval and storage

</details>

---

## Privacy & data handling

- **What is stored:** only content the user explicitly saves through `save_memory` (and edits made through the edit tools). The server stores exactly the text the client passes in and never reads a client's chat history.
- **What this server keeps:** nothing. It is stateless. It forwards each authenticated request to the AI Context Flow backend, which stores memory buckets with encryption at rest.
- **Logs:** request logs record method, path, status code and user ID. Access tokens and Personal Access Tokens never appear in logs, not even partially.
- **Shared buckets:** collaborators on a shared bucket can see each other's names or emails in version history, activity and access lists.
- **Deletion:** users can delete items, buckets or their whole account in [Memory Studio](https://app.plurality.network). See the [data deletion instructions](https://plurality.network/data-delete-instructions/).

Full details: [Privacy Policy](https://plurality.network/privacy-policy/) · [Terms of Service](https://plurality.network/user-terms-of-service/) · [Support](https://plurality.network/support/)

---

## Architecture

```
MCP Client (Claude Code, Cursor, etc.)
    │
    │  OAuth2 + Streamable HTTP
    ▼
Traefik (:5050)           ← single entrypoint for clients
    ├── /mcp              → MCP Server (:5051)
    ├── /.well-known/*    → API Gateway or Hydra
    ├── /oauth2/*         → Hydra (:4444)
    └── /register         → API Gateway (DCR proxy)
                                │
                                │ Bearer token
                                ▼
                          API Gateway (:5000)
                                │
                                ▼
                          Vector Service (:8000)
```

**Traefik** is the single entrypoint. It routes OAuth traffic to Hydra and MCP protocol traffic to the MCP server. The MCP server validates JWTs locally via Hydra's JWKS keys, then forwards the Bearer token to the API Gateway for data access. The API Gateway handles authentication, DCR proxying, and routes vector/search operations to the Vector Service.

---

## Local development setup

### Prerequisites

- Python 3.11+
- [uv](https://docs.astral.sh/uv/) (Python package manager)
- Docker and Docker Compose
- Running **API Gateway** (plurality-backend-api): Handles authentication, OAuth metadata, DCR proxying, and database access
- Running **Vector Service** (plurality-ai-service): Handles semantic search and vector database operations

### 1. Install dependencies

```bash
cd plurality-mcp-server
pip install uv
uv sync
```

### 2. Configure environment

```bash
cp .env.example .env
```

Default values work for local development — no changes needed if the API Gateway runs on `:5000`:

```
HYDRA_ISSUER=http://localhost:5050
MCP_RESOURCE_URL=http://localhost:5050
BACKEND_API_URL=http://localhost:5000
```

### 3. Start Docker services (Hydra + Traefik)

```bash
cd ory-hydra
docker compose up -d
```

This starts:

| Service | Port | Purpose |
|---------|------|---------|
| **PostgreSQL** | 5433 | Hydra's database |
| **Hydra** | 4444, 4445 | OAuth2/OIDC provider (public + admin) |
| **Traefik** | 5050 | Reverse proxy / routing |

Wait for services to be healthy: `docker compose ps`

### 4. Start the MCP server

```bash
uv run uvicorn main:mcp_server --host 0.0.0.0 --port 5051 --reload
```

> **Port 5051**, not 5050. Traefik listens on 5050 and proxies `/mcp` to the MCP server on 5051.

### 5. Verify

```bash
# Health check (direct)
curl http://localhost:5051/health

# OAuth metadata (via Traefik)
curl http://localhost:5050/.well-known/oauth-protected-resource

# Traefik dashboard (for debugging routes)
open http://localhost:8080
```

### Local client configuration

<details>
<summary><strong>Claude Code</strong></summary>

```bash
claude mcp add --transport http plurality-memory http://localhost:5050/mcp
```

Then authenticate via `/mcp` inside Claude Code.

</details>

<details>
<summary><strong>Claude Code — VS Code Extension</strong></summary>

Authenticate first in the terminal using the steps above. Then add `.mcp.json` to your project root:

```json
{
  "mcpServers": {
    "plurality-memory": {
      "type": "http",
      "url": "http://localhost:5050/mcp"
    }
  }
}
```

> The VS Code extension may not trigger the OAuth browser flow automatically. Complete authentication via the terminal first.

</details>

<details>
<summary><strong>Claude Desktop</strong></summary>

Edit your config file:

- **macOS:** `~/Library/Application Support/Claude/claude_desktop_config.json`
- **Windows:** `%APPDATA%\Claude\claude_desktop_config.json`

```json
{
  "mcpServers": {
    "plurality-memory": {
      "command": "npx",
      "args": ["mcp-remote", "http://localhost:5050/mcp"]
    }
  }
}
```

Restart Claude Desktop fully, then authenticate when the browser opens.

</details>

<details>
<summary><strong>MCP Inspector (debugging)</strong></summary>

```bash
npx @modelcontextprotocol/inspector
```

Enter `http://localhost:5050/mcp` as the server URL. The inspector walks through the OAuth flow and lets you call tools interactively.

</details>

> **Note:** ChatGPT is not supported for local development — it requires publicly reachable OAuth endpoints.

---

## Project structure

```
plurality-mcp-server/
├── main.py                             # Entry point
├── pyproject.toml                      # Dependencies (managed by uv)
├── .env.example                        # Environment template
├── src/plurality_mcp_server/
│   ├── app.py                          # FastMCP app + middleware stack
│   ├── instructions.py                 # Usage instructions sent to clients on connect
│   ├── config.py                       # Env vars, shared HTTP client, context vars
│   ├── auth.py                         # JWT validation via Hydra JWKS + scope check
│   └── tools.py                        # MCP tool definitions (read + write)
├── scripts/
│   ├── check_tool_metadata.py          # Verifies tool titles/annotations and server instructions
│   └── build_chatgpt_plugin.py         # Builds the ChatGPT plugin ZIP into dist/
├── chatgpt-plugin/                     # OpenAI plugin package (plugin.json, mcp.json, assets/)
└── ory-hydra/
    ├── docker-compose.yml              # Hydra + Traefik + PostgreSQL
    ├── hydra.yml                       # Hydra OAuth2/OIDC config
    ├── traefik.yml                     # Traefik static config
    └── dynamic.yml                     # Traefik routing rules
```

---

## Troubleshooting

<details>
<summary><strong>MCP client gets 401 Unauthorized</strong></summary>

- Check that Hydra is running: `curl http://localhost:4444/.well-known/openid-configuration`
- Check that the JWT hasn't expired (15min TTL)
- Verify `HYDRA_ISSUER` matches the issuer in the token's `iss` claim
- Ensure the token has the `mcp:tools` scope

</details>

<details>
<summary><strong>MCP client gets 502 Bad Gateway</strong></summary>

- The MCP server isn't running on port 5051
- Check Traefik logs: `docker compose -f ory-hydra/docker-compose.yml logs traefik`

</details>

<details>
<summary><strong>Tools fail with "Authentication expired or invalid"</strong></summary>

- The API Gateway needs to accept Hydra JWTs — ensure `jwks-rsa` is installed and the OAuth auth middleware is deployed

</details>

<details>
<summary><strong>OAuth flow redirects to localhost:3000 but nothing is there</strong></summary>

- Hydra is configured with `login: http://localhost:3000/login` — this points to the AI Context Flow web app (Memory Studio). Start the frontend or update `hydra.yml` URLs.

</details>

<details>
<summary><strong>DCR returns unexpected scope or missing mcp:tools</strong></summary>

- The API Gateway's DCR proxy injects `mcp:tools` into the allowed scopes. Ensure the API Gateway is running and the `/register` route is reachable.

</details>

---

## Links

- 📖 [Documentation](https://docs.plurality.network/the-plurality-mcp-server)
- 🌐 [Website](https://plurality.network)
- 🧩 [Chrome Extension](https://chromewebstore.google.com/detail/ai-context-flow-use-your/cfegfckldnmbdnimjgfamhjnmjpcmgnf)
- 🧠 [Memory Studio](https://app.plurality.network)
- 📦 [MCP Registry](https://registry.modelcontextprotocol.io/?q=ai-context-flow)
- 🔧 [Smithery](https://smithery.ai/servers/plurality-network/ai-context-flow)
- 🔒 [Privacy Policy](https://plurality.network/privacy-policy/)
- 📄 [Terms of Service](https://plurality.network/user-terms-of-service/)
- 🛟 [Support](https://plurality.network/support/)

## License

[MIT](LICENSE)

The MIT license covers the code in this repository only. It does not cover the AI Context Flow backend, AI services or other Plurality Network software, and it grants no rights to the Plurality Network or AI Context Flow names and logos.

---
