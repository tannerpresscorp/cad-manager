"""A coding agent for this repository. Start it with: python -m agent"""

import argparse
import asyncio
import os
import sys

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    ClaudeSDKClient,
    ClaudeSDKError,
    HookMatcher,
    ResultMessage,
    TextBlock,
    ToolUseBlock,
)

from agent.permissions import (
    ASK_FIRST_TOOLS,
    READ_TOOLS,
    SECRET_READ_RULES,
    ask_user,
    check_tool,
    printable,
)
from agent.project_tools import ROOT, project_server

INSTRUCTIONS = """
You are the coding agent for cad-manager, a Django project.
- Read README.md and the relevant code before you change anything.
- Keep changes small and match the existing style.
- Add or update tests when behavior changes.
- After a change, call the run_tests tool and report the real result.
- Python packages are locked with hashes. Follow the README to change them.
- Never read or print secrets.
"""


def build_options(model: str | None, budget: float) -> ClaudeAgentOptions:
    return ClaudeAgentOptions(
        cwd=ROOT,
        model=model,
        # Start from Claude Code's own coding instructions, then add ours.
        system_prompt={
            "type": "preset",
            "preset": "claude_code",
            "append": INSTRUCTIONS,
        },
        # Load only this repo's settings (such as CLAUDE.md), not personal ones.
        setting_sources=["project"],
        strict_mcp_config=True,
        # `tools` is every built-in tool the agent has.
        # `allowed_tools` is what it may use without asking.
        tools=READ_TOOLS + ASK_FIRST_TOOLS,
        # Tests run project code, so they ask first. Nothing is pre-approved.
        allowed_tools=[],
        disallowed_tools=SECRET_READ_RULES,
        mcp_servers={"project": project_server()},
        permission_mode="default",
        hooks={"PreToolUse": [HookMatcher(hooks=[check_tool])]},
        can_use_tool=ask_user,
        # Safety stops. The budget covers one run of this program.
        max_turns=50,
        max_budget_usd=budget,
    )


async def run_task(client: ClaudeSDKClient, task: str) -> bool:
    """Send one task, print the work as it happens, and say if it succeeded."""
    await client.query(task)
    succeeded = False
    async for message in client.receive_response():
        if isinstance(message, AssistantMessage):
            for block in message.content:
                if isinstance(block, TextBlock):
                    print(f"\n{printable(block.text)}")
                elif isinstance(block, ToolUseBlock):
                    print(f"[{block.name}]")
        elif isinstance(message, ResultMessage):
            succeeded = not message.is_error
            if message.is_error:
                details = message.errors or [message.result or message.subtype]
                print(f"\nStopped: {printable('; '.join(details))}", file=sys.stderr)
            if message.total_cost_usd is not None:
                print(f"\n(Estimated cost so far: ${message.total_cost_usd:.4f})")
    return succeeded


async def chat(client: ClaudeSDKClient) -> int:
    """Take tasks one at a time until you type exit."""
    print("What should I work on? Type 'exit' to quit.")
    while True:
        try:
            task = (await asyncio.to_thread(input, "\n> ")).strip()
        except EOFError:
            return 0
        if task.lower() in {"exit", "quit"}:
            return 0
        if task:
            await run_task(client, task)


async def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m agent", description=__doc__)
    parser.add_argument("task", nargs="*", help="leave empty to chat")
    parser.add_argument("--model", help="Claude model to use")
    parser.add_argument(
        "--budget",
        type=float,
        default=5.0,
        help="stop near this many US dollars (default: 5)",
    )
    args = parser.parse_args()

    if not os.environ.get("ANTHROPIC_API_KEY"):
        print(
            "Set ANTHROPIC_API_KEY first. See 'Coding agent' in README.md.",
            file=sys.stderr,
        )
        return 2

    try:
        async with ClaudeSDKClient(build_options(args.model, args.budget)) as client:
            if args.task:
                return 0 if await run_task(client, " ".join(args.task)) else 1
            return await chat(client)
    except ClaudeSDKError as error:
        print(f"The agent could not run: {error}", file=sys.stderr)
        return 1
    return 1


if __name__ == "__main__":
    try:
        sys.exit(asyncio.run(main()))
    except KeyboardInterrupt:
        sys.exit(130)
