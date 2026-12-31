"""Decide what the agent may do alone and what needs a yes from you."""

import asyncio
import difflib
import os
import re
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


def _file_selector(tool: str, tool_input: dict) -> str:
    """The text that picks which files a search reads. Grep's content pattern is not one."""
    if tool == "Glob":
        return str(tool_input.get("pattern") or "")
    if tool == "Grep":
        return str(tool_input.get("glob") or "")
    return ""


def touches_secrets(tool: str, tool_input: dict, cwd: str) -> bool:
    """True if a file tool points at a local .env file, directly or by symlink."""
    for value in _path_values(tool_input):
        path = Path(cwd, value)
        if _is_env_file(path) or _is_env_file(path.resolve()):
            return True
    selector = _file_selector(tool, tool_input).lower()
    # Any selector that names "env" could match a .env file, even with
    # brackets or braces standing in for the dot.
    return "env" in selector and selector != ".env.example"


# Selectors that could reach dotfiles, names containing "env", or paths
# outside the repo. These always ask, because the hook can't prove them safe.
_RISKY_SELECTOR = re.compile(r"(^|[/\\])\.|\.\.|env|^[/~]|[\\\[\]{}?]", re.IGNORECASE)


def leaves_repo(tool_input: dict, cwd: str) -> bool:
    """True if a file or search path resolves outside the repository."""
    root = Path(cwd).resolve()
    for value in _path_values(tool_input):
        resolved = Path(cwd, value).resolve()
        if resolved != root and root not in resolved.parents:
            return True
    return False


def _inode(path: Path) -> tuple[int, int] | None:
    try:
        info = path.stat()
    except OSError:
        return None
    return info.st_dev, info.st_ino


def _env_identities(base: Path) -> set[tuple[int, int]]:
    """Device and inode of every .env file in the repo, so hard links can be spotted."""
    found = set()
    for folder, _, filenames in os.walk(base):
        for name in filenames:
            path = Path(folder, name)
            if _is_env_file(path) and (ident := _inode(path)) is not None:
                found.add(ident)
    return found


def has_env_alias(root: str) -> bool:
    """True if a file under another name is a hard link or symlink to a .env file."""
    base = Path(root).resolve()
    envs = _env_identities(base)
    if not envs:
        return False
    for folder, _, filenames in os.walk(base):
        for name in filenames:
            path = Path(folder, name)
            if not _is_env_file(path) and _inode(path) in envs:
                return True
    return False


def has_outside_symlink(root: str) -> bool:
    """True if the repo contains a symlink that leads outside it.

    Glob can follow a link to a folder and reach files the hook never checked,
    so while one exists, every search asks first. Links to single files are
    not checked. Checked on every search, because an approved command can
    create a link at any time.
    """
    base = Path(root).resolve()
    for folder, dirnames, filenames in os.walk(base):
        for name in dirnames + filenames:
            link = Path(folder, name)
            if not link.is_symlink():
                continue
            target = link.resolve()
            if link.is_dir() and target != base and base not in target.parents:
                return True
            # An alias to a .env file inside the repo is a secret too.
            if _is_env_file(target):
                return True
    return False


def search_is_safe(tool: str, tool_input: dict, cwd: str) -> bool:
    """Glob and Grep run without asking only for plain selectors inside the repo."""
    selector = _file_selector(tool, tool_input)
    if _RISKY_SELECTOR.search(selector) or leaves_repo(tool_input, cwd):
        return False
    root = str(Path(cwd).resolve())
    return not (has_outside_symlink(root) or has_env_alias(root))


def _decision(choice: str, reason: str) -> dict:
    return {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": choice,
            "permissionDecisionReason": reason,
        }
    }


async def check_tool(hook_input: Any, tool_use_id: Any, context: Any) -> Any:
    """Run before every tool call. If the check itself fails, the call is denied."""
    try:
        return _check(hook_input)
    except Exception:  # noqa: BLE001 - any failure must block the call
        return _decision(
            "deny", "The permission check failed, so this call was blocked."
        )


def _is_env_alias_read(tool_input: dict, cwd: str) -> bool:
    base = Path(cwd).resolve()
    envs = _env_identities(base)
    return any(_inode(Path(cwd, value)) in envs for value in _path_values(tool_input))


def _check(hook_input: dict) -> Any:
    tool = hook_input["tool_name"]
    if tool == TEST_TOOL:
        return _decision(
            "ask", "Running the tests executes project code, so it needs approval."
        )
    tool_input, cwd = hook_input["tool_input"], hook_input["cwd"]
    if tool != "Bash" and touches_secrets(tool, tool_input, cwd):
        return _decision("deny", "Local .env files hold secrets and are off limits.")
    if tool == "Read" and _is_env_alias_read(tool_input, cwd):
        return _decision("deny", "This file is another name for a .env file.")
    if tool == "Read" and not leaves_repo(tool_input, cwd):
        return {}
    if tool in ("Glob", "Grep") and search_is_safe(tool, tool_input, cwd):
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
