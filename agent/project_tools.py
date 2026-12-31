"""The one custom tool: run this project's checks and tests."""

import asyncio
import os
import sys
from pathlib import Path

from claude_agent_sdk import create_sdk_mcp_server, tool

ROOT = Path(__file__).resolve().parent.parent
TIMEOUT_SECONDS = 300
PASS_THROUGH = {
    "PATH",
    "HOME",
    "USER",
    "LANG",
    "LC_ALL",
    "TERM",
    "TMPDIR",
    "VIRTUAL_ENV",
    "DJANGO_ENV",
    "DJANGO_DEBUG",
    "DJANGO_ALLOWED_HOSTS",
}
MAX_OUTPUT = 20_000


async def run_manage(*args: str) -> tuple[bool, str]:
    # Test code runs without approval, so give it only what it needs. Secrets
    # such as DJANGO_SECRET_KEY, API keys and DJANGO_ENV_FILE stay out.
    env = {k: v for k, v in os.environ.items() if k in PASS_THROUGH}
    process = await asyncio.create_subprocess_exec(
        sys.executable,
        "manage.py",
        *args,
        cwd=ROOT,
        env=env,
        stdin=asyncio.subprocess.DEVNULL,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT,
    )
    try:
        output, _ = await asyncio.wait_for(process.communicate(), TIMEOUT_SECONDS)
    except asyncio.TimeoutError:
        process.kill()
        await process.wait()
        return False, f"manage.py {args[0]} stopped after {TIMEOUT_SECONDS} seconds."
    # Failures are summarized last, so keep the end.
    return process.returncode == 0, output.decode(errors="replace")[-MAX_OUTPUT:]


@tool("run_tests", "Run Django's system check and the full test suite.", {})
async def run_tests(args: dict) -> dict:
    passed, text = await run_manage("check")
    if passed:
        passed, test_text = await run_manage("test")
        text += test_text
    return {
        "content": [{"type": "text", "text": text}],
        "is_error": not passed,
    }


def project_server():
    return create_sdk_mcp_server(name="project", tools=[run_tests])
