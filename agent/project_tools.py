"""The one custom tool: run this project's checks and tests."""

import asyncio
import os
import sys
from pathlib import Path

from claude_agent_sdk import create_sdk_mcp_server, tool

ROOT = Path(__file__).resolve().parent.parent
TIMEOUT_SECONDS = 300
MAX_OUTPUT = 20_000


async def run_manage(*args: str) -> tuple[bool, str]:
    # Project code doesn't need the API key. DJANGO_ENV_FILE would make
    # settings.py open a local .env file, so drop it too.
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith("ANTHROPIC_") and k != "DJANGO_ENV_FILE"
    }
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
