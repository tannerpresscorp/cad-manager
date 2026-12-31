import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

try:
    import claude_agent_sdk  # noqa: F401
except ModuleNotFoundError:
    raise unittest.SkipTest("Install requirements-agent.txt to test the agent.")

from claude_agent_sdk import PermissionResultAllow, PermissionResultDeny

from agent import project_tools
from agent.__main__ import build_options
from agent.permissions import TEST_TOOL, ask_user, check_tool, describe


async def decide(tool, cwd="/repo", **tool_input):
    result = await check_tool(
        {"tool_name": tool, "tool_input": tool_input, "cwd": cwd}, None, None
    )
    return result.get("hookSpecificOutput", {}).get("permissionDecision")


class CheckToolTests(unittest.IsolatedAsyncioTestCase):
    async def test_reads_and_tests_do_not_ask(self):
        self.assertIsNone(await decide("Read", file_path="/repo/manage.py"))
        self.assertIsNone(await decide("Read", file_path="/repo/.env.example"))
        self.assertIsNone(await decide("Grep", pattern="x"))
        self.assertEqual(await decide(TEST_TOOL), "ask")

    async def test_reads_outside_the_repo_ask(self):
        self.assertEqual(await decide("Read", file_path="/etc/hosts"), "ask")
        self.assertEqual(await decide("Glob", pattern="*", path="/home/me"), "ask")
        self.assertEqual(await decide("Grep", pattern="x", path="../other"), "ask")

    async def test_glob_and_grep_cannot_select_env_files(self):
        self.assertEqual(await decide("Glob", pattern="**/.env*"), "deny")
        self.assertEqual(await decide("Glob", pattern="**/.ENV"), "deny")
        self.assertEqual(await decide("Grep", pattern="KEY", glob=".env*"), "deny")

    async def test_everything_else_asks(self):
        self.assertEqual(await decide("Edit", file_path="/repo/manage.py"), "ask")
        self.assertEqual(await decide("Write", file_path="/repo/new.py"), "ask")
        self.assertEqual(await decide("Bash", command="ls"), "ask")
        self.assertEqual(await decide("SomeNewTool"), "ask")

    async def test_env_files_are_denied(self):
        for path in ("/repo/.env", ".env.local", "/workspace/.env"):
            with self.subTest(path=path):
                self.assertEqual(await decide("Read", file_path=path), "deny")
                self.assertEqual(await decide("Edit", file_path=path), "deny")
                self.assertEqual(await decide("Grep", path=path), "deny")
        self.assertEqual(await decide("Grep", pattern="KEY", glob=".env*"), "deny")

    async def test_broad_search_selectors_ask(self):
        self.assertEqual(await decide("Glob", pattern="**/.*"), "ask")
        self.assertEqual(await decide("Grep", pattern="KEY", glob="**/*env*"), "deny")
        self.assertEqual(await decide("Glob", pattern="../**/*"), "ask")

    async def test_env_example_is_not_secret(self):
        self.assertIsNone(await decide("Read", file_path=".env.example"))
        # Searches that name "env" always ask, even for the example file.
        self.assertEqual(
            await decide("Grep", pattern="KEY", glob=".env.example"), "ask"
        )

    async def test_search_asks_when_repo_links_outside(self):
        with (
            tempfile.TemporaryDirectory() as outside,
            tempfile.TemporaryDirectory() as repo,
        ):
            Path(outside, "secret.txt").touch()
            Path(repo, "link").symlink_to(outside, target_is_directory=True)
            self.assertEqual(await decide("Glob", cwd=repo, pattern="*"), "ask")
            self.assertEqual(await decide("Grep", cwd=repo, pattern="x"), "ask")

    async def test_glob_character_classes_ask(self):
        self.assertEqual(await decide("Glob", pattern="**/[.][e]nv"), "ask")
        self.assertEqual(await decide("Glob", pattern="**/[.]env"), "deny")
        self.assertEqual(await decide("Glob", pattern="**/*env*"), "deny")
        self.assertEqual(await decide("Glob", pattern="**/{.env,x}"), "deny")

    async def test_repo_alias_to_env_file_asks(self):
        with tempfile.TemporaryDirectory() as repo:
            Path(repo, ".env").touch()
            Path(repo, "notes.txt").symlink_to(Path(repo, ".env"))
            self.assertEqual(await decide("Glob", cwd=repo, pattern="*.txt"), "ask")

    async def test_hook_fails_closed(self):
        with patch("agent.permissions._check", side_effect=RuntimeError("boom")):
            result = await check_tool({"tool_name": "Read"}, None, None)
        self.assertEqual(result["hookSpecificOutput"]["permissionDecision"], "deny")

    async def test_file_link_outside_does_not_force_asking(self):
        with (
            tempfile.TemporaryDirectory() as outside,
            tempfile.TemporaryDirectory() as repo,
        ):
            Path(outside, "tool").touch()
            Path(repo, "python").symlink_to(Path(outside, "tool"))
            self.assertIsNone(await decide("Glob", cwd=repo, pattern="*"))

    async def test_hard_link_to_env_file_is_denied(self):
        with tempfile.TemporaryDirectory() as repo:
            Path(repo, ".env").touch()
            os.link(Path(repo, ".env"), Path(repo, "notes.txt"))
            self.assertEqual(
                await decide("Read", cwd=repo, file_path="notes.txt"), "deny"
            )
            self.assertEqual(await decide("Glob", cwd=repo, pattern="*.txt"), "ask")

    async def test_symlink_to_env_file_is_denied(self):
        with tempfile.TemporaryDirectory() as folder:
            Path(folder, ".env").touch()
            Path(folder, "notes.txt").symlink_to(Path(folder, ".env"))
            self.assertEqual(
                await decide("Read", cwd=folder, file_path="notes.txt"), "deny"
            )


class AskUserTests(unittest.IsolatedAsyncioTestCase):
    async def ask(self, **answer):
        with patch("builtins.input", **answer), patch("builtins.print"):
            return await ask_user("Bash", {"command": "ls"}, None)

    async def test_only_yes_allows(self):
        self.assertIsInstance(await self.ask(return_value="Y"), PermissionResultAllow)
        for answer in ("", "n", "maybe"):
            self.assertIsInstance(
                await self.ask(return_value=answer), PermissionResultDeny
            )

    async def test_no_terminal_means_no(self):
        self.assertIsInstance(
            await self.ask(side_effect=EOFError), PermissionResultDeny
        )

    def test_control_characters_are_visible(self):
        self.assertIn("\\x1b[2K", describe("Bash", {"command": "rm x\x1b[2K"}))


class RunTestsToolTests(unittest.IsolatedAsyncioTestCase):
    async def test_failure_is_reported(self):
        results = AsyncMock(side_effect=[(True, "check ok\n"), (False, "FAILED")])
        with patch.object(project_tools, "run_manage", results):
            result = await project_tools.run_tests.handler({})
        self.assertTrue(result["is_error"])
        self.assertEqual(result["content"][0]["text"], "check ok\nFAILED")

    async def test_failed_check_skips_the_tests(self):
        results = AsyncMock(return_value=(False, "bad settings"))
        with patch.object(project_tools, "run_manage", results):
            result = await project_tools.run_tests.handler({})
        self.assertTrue(result["is_error"])
        results.assert_awaited_once_with("check")

    async def test_manage_hides_the_key_and_env_file_setting(self):
        with patch.dict(
            "os.environ",
            {"ANTHROPIC_API_KEY": "secret", "DJANGO_ENV_FILE": "/workspace/.env"},
        ):
            passed, output = await project_tools.run_manage(
                "shell",
                "-c",
                "import os; print('ANTHROPIC_API_KEY' in os.environ,"
                " 'DJANGO_ENV_FILE' in os.environ)",
            )
        self.assertTrue(passed, output)
        self.assertIn("False False", output)

    async def test_test_run_gets_no_secrets(self):
        with patch.dict(
            "os.environ",
            {"DJANGO_SECRET_KEY": "secret", "DJANGO_ENV_FILE": "/workspace/.env"},
        ):
            passed, output = await project_tools.run_manage(
                "shell", "-c", "import os; print(sorted(os.environ))"
            )
        self.assertTrue(passed, output)
        self.assertNotIn("DJANGO_SECRET_KEY", output)
        self.assertNotIn("DJANGO_ENV_FILE", output)


class OptionsTests(unittest.TestCase):
    def test_edit_tools_are_never_preapproved(self):
        options = build_options(None, 1.0)
        self.assertEqual(options.allowed_tools, [])
        self.assertEqual(options.permission_mode, "default")
