"""Fail if any tool lacks a title or required annotations, or if the server
instructions are missing, too long or name a tool that does not exist.

Run: uv run python scripts/check_tool_metadata.py
"""
import asyncio
import re
import sys

from plurality_mcp_server.app import mcp_app

EXPECTED_TOOL_COUNT = 19
MAX_INSTRUCTIONS_CHARS = 2000
# Words with an underscore in the instructions that are not tool names.
NOT_TOOLS = {"expected_updated_at"}


async def main() -> int:
    tools = await mcp_app.list_tools()
    problems = []
    for t in tools:
        a = t.annotations
        if not t.title:
            problems.append(f"{t.name}: missing title")
        if a is None or a.readOnlyHint is None:
            problems.append(f"{t.name}: missing readOnlyHint")
        elif a.readOnlyHint is False and a.destructiveHint is None:
            problems.append(f"{t.name}: write tool missing destructiveHint")
        if a is not None and a.openWorldHint is None:
            problems.append(f"{t.name}: missing openWorldHint")
        if len(t.name) > 64:
            problems.append(f"{t.name}: name longer than 64 chars")
    instructions = mcp_app.instructions or ""
    if not instructions.strip():
        problems.append("server instructions are missing")
    if len(instructions) > MAX_INSTRUCTIONS_CHARS:
        problems.append(f"server instructions are {len(instructions)} chars, max {MAX_INSTRUCTIONS_CHARS}")
    named = set(re.findall(r"\b[a-z]+(?:_[a-z]+)+\b", instructions)) - NOT_TOOLS
    for name in sorted(named - {t.name for t in tools}):
        problems.append(f"server instructions name an unknown tool: {name}")
    print(f"{len(tools)} tools checked, instructions are {len(instructions)} chars")
    for p in problems:
        print("FAIL", p)
    if len(tools) != EXPECTED_TOOL_COUNT:
        print(f"FAIL expected {EXPECTED_TOOL_COUNT} tools, found {len(tools)}")
    return 1 if problems or len(tools) != EXPECTED_TOOL_COUNT else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
