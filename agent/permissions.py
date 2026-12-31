"""Decide what the agent may do alone and what needs a yes from you."""

import asyncio
import difflib
from pathlib import Path
from typing import Any

from claude_agent_sdk import PermissionResultAllow, PermissionResultDeny

READ_TOOLS = ["Read", "Glob", "Grep"]
TEST_TOOL = "mcp__project__run_tests"
ASK_FIRST_TOOLS = ["Edit", "Write", "Bash"]

# A second layer for searches that cover a whole folder.
SECRET_READ_RULES = [
    "Read(**/.env)",
    "Read(**/.env.local)",
    "Read(**/.env.development)",
    "Read(**/.env.production)",
]


def _is_env_file(path: Path) -> bool:
    name = path.name.lower()
    return name == ".env" or (name.startswith(".env.") and name != ".env.example")


def _path_values(tool_input: dict) -> list[str]:
    return [
        str(tool_input[key]) for key in ("file_path", "path") if tool_input.get(key)
    ]


def touches_secrets(tool_input: dict, cwd: str) -> bool:
    """True if a file tool points at, or searches for, a local .env file."""
    for value in _path_values(tool_input):
        path = Path(cwd, value)
        if _is_env_file(path) or _is_env_file(path.resolve()):
            return True
    # Glob searches by `pattern`. Grep narrows files with `glob`.
    for key in ("pattern", "glob"):
        selector = str(tool_input.get(key) or "").lower()
        if ".env" in selector and selector.strip() != ".env.example":
            return True
    return False


def leaves_repo(tool_input: dict, cwd: str) -> bool:
    """True if a file or search path resolves outside the repository."""
    root = Path(cwd).resolve()
    for value in _path_values(tool_input):
        resolved = Path(cwd, value).resolve()
        if resolved != root and root not in resolved.parents:
            return True
    return False


def _decision(choice: str, reason: str) -> dict:
    return {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": choice,
            "permissionDecisionReason": reason,
        }
    }


async def check_tool(hook_input: Any, tool_use_id: Any, context: Any) -> Any:
    """Run before every tool call, including calls Claude Code would auto-approve."""
    tool = hook_input["tool_name"]
    if tool == TEST_TOOL:
        return {}
    tool_input, cwd = hook_input["tool_input"], hook_input["cwd"]
    if tool != "Bash" and touches_secrets(tool_input, cwd):
        return _decision("deny", "Local .env files hold secrets and are off limits.")
    if tool in READ_TOOLS and not leaves_repo(tool_input, cwd):
        # Reads and searches inside the repo are allowed.
        return {}
    return _decision("ask", "Reads outside the repo, edits and commands need approval.")


def printable(text: str) -> str:
    """Show control characters as codes, so text can't disguise a request."""
    return "".join(
        char if char.isprintable() or char in "\n\t" else f"\\x{ord(char):02x}"
        for char in text
    )


def describe(tool: str, tool_input: dict) -> str:
    """Show exactly what will happen if you say yes."""
    if tool == "Bash":
        return printable(f"Run command:\n{tool_input.get('command', '')}")
    if tool == "Edit":
        diff = difflib.unified_diff(
            tool_input.get("old_string", "").splitlines(),
            tool_input.get("new_string", "").splitlines(),
            "before",
            "after",
            lineterm="",
        )
        every = " (every match)" if tool_input.get("replace_all") else ""
        return printable(
            f"Edit {tool_input.get('file_path')}{every}\n" + "\n".join(diff)
        )
    if tool == "Write":
        return printable(
            f"Write the whole file {tool_input.get('file_path')}\n"
            f"{tool_input.get('content', '')}"
        )
    return printable(f"{tool}: {tool_input}")


async def ask_user(tool, tool_input, context):
    """Ask in the terminal. Anything except y or yes means no."""
    print(f"\n--- Approval needed ---\n{describe(tool, tool_input)}")
    try:
        answer = await asyncio.to_thread(input, "Allow this? [y/N] ")
    except EOFError:
        answer = ""  # No terminal to ask in, so refuse.
    if answer.strip().lower() in {"y", "yes"}:
        return PermissionResultAllow()
    return PermissionResultDeny(message="The user said no. Ask what they want instead.")
