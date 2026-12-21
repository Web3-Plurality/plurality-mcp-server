"""Recognise the calling AI app from its User-Agent header.

The name labels saved items in the web app ("Saved by Claude via MCP"). It is
taken from the request instead of a tool argument, so the model is not asked
for something the task does not need. Never use it for access decisions: a
client can send any User-Agent.
"""

# First match wins, so more specific names come first.
_KNOWN_APPS = (
    ("claude-code", "claude-code"),
    ("claude", "claude"),
    ("anthropic", "claude"),
    ("codex", "codex"),
    ("chatgpt", "chatgpt"),
    ("openai", "chatgpt"),
    ("cursor", "cursor"),
    ("windsurf", "windsurf"),
    ("visual studio code", "vscode"),
    ("vscode", "vscode"),
    ("gemini", "gemini"),
    ("perplexity", "perplexity"),
    ("composio", "composio"),
)


def client_app(user_agent: str) -> str:
    """Return a short app name, or "unknown"."""
    ua = (user_agent or "").lower()
    for needle, name in _KNOWN_APPS:
        if needle in ua:
            return name
    return "unknown"
