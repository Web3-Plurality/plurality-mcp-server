"""Fail if any tool lacks a title or required annotations.

Run: uv run python scripts/check_tool_metadata.py
"""
import asyncio
import sys

from plurality_mcp_server.app import mcp_app

EXPECTED_TOOL_COUNT = 19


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
    print(f"{len(tools)} tools checked")
    for p in problems:
        print("FAIL", p)
    if len(tools) != EXPECTED_TOOL_COUNT:
        print(f"FAIL expected {EXPECTED_TOOL_COUNT} tools, found {len(tools)}")
    return 1 if problems or len(tools) != EXPECTED_TOOL_COUNT else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
