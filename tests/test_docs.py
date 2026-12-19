"""The documented commands can be pasted into zsh or bash and run as they are.

A bare `<placeholder>` is a redirection, `[--flag]` is a glob, an unquoted
`$COMMAND args` is one word in zsh, and an interactive zsh takes `# note` for
a command. None of these look wrong on the page.
"""

from __future__ import annotations

import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import NamedTuple

from exact_spec.cli import build_parser
from exact_spec.compiler import CompileOptions, DesignCompiler
from exact_spec.design_export import export_design

from figma_fixture import showcase_screen, write_rest_input


ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "exact-spec" / "SKILL.md"
DOCS = [
    ROOT / "README.md",
    ROOT / "README.ko.md",
    ROOT / "SECURITY.md",
    ROOT / "AGENTS.md",
    SKILL,
    *sorted((ROOT / "docs").glob("*.md")),
]
SHELL_LANGUAGES = {"bash", "sh", "shell", "zsh", "console"}
SHELLS = [name for name in ("bash", "zsh") if shutil.which(name)]
# Set by the shell or by the agent running it, so no example assigns them.
KNOWN_VARIABLES = {
    "HOME", "PWD", "CLAUDE_PLUGIN_ROOT", "CLAUDE_SKILL_DIR", "CODEX_HOME", "FIGMA_TOKEN",
}

UVX = ["uvx", "--from", "git+https://github.com/joonseong11/exact-spec", "exact-spec"]
LAUNCHERS = [["exact-spec"], ["python3", "-m", "exact_spec"], ["python3", "$HARNESS"], UVX]

_FENCE = re.compile(r"^(?P<pad> *)```(?P<lang>[\w-]*)\n(?P<body>.*?)^(?P=pad)```$", re.M | re.S)
_VARIABLE = r"\$(?:\w+|\{\w+\})"
PROBLEMS = {
    "placeholder": re.compile(r"<[^<>\n]+>"),
    "optional-flag notation": re.compile(r"\[-"),
    "ellipsis": re.compile(r"…|\.\.\."),
    "comment": re.compile(r"(?:^|\s)#"),
    "variable used as a command": re.compile(
        rf"(?:^|[;&|(]\s*|\b(?:then|do|else)\s+)\"?{_VARIABLE}\"?\s+[\w\"'$-]"
    ),
}


class Block(NamedTuple):
    path: Path
    language: str
    body: str

    @property
    def name(self) -> str:
        return f"{self.path.relative_to(ROOT)}: {self.body.strip().splitlines()[0]}"


def blocks(path: Path) -> list[Block]:
    return [
        Block(path, match["lang"], re.sub(rf"(?m)^{match['pad']}", "", match["body"]))
        for match in _FENCE.finditer(path.read_text(encoding="utf-8"))
    ]


SHELL_BLOCKS = [
    block for path in DOCS for block in blocks(path) if block.language in SHELL_LANGUAGES
]


def problems(line: str) -> list[str]:
    return [name for name, pattern in PROBLEMS.items() if pattern.search(line)]


class ShellExampleTest(unittest.TestCase):
    def test_the_checks_catch_what_they_are_for(self) -> None:
        for line, expected in (
            ("exact-spec collect --file-key <file key>", "placeholder"),
            ("exact-spec export-copy --output c.json [--format csv]", "optional-flag notation"),
            ("exact-spec validate …", "ellipsis"),
            ("exact-spec mode --clear  # lock it", "comment"),
            ("$H collect --output out", "variable used as a command"),
            ('"$H" collect --output out', "variable used as a command"),
            ("cd out && ${H} compile", "variable used as a command"),
        ):
            with self.subTest(line):
                self.assertIn(expected, problems(line))
        for line in (
            'python3 "$HARNESS" collect --output "$OUT/evidence"',
            'if [ -n "$HARNESS" ]; then break; fi',
            'find "$ROOT" 2>/dev/null | sort -V | tail -n 1',
            'FILE_KEY="AbC123"',
        ):
            with self.subTest(line):
                self.assertEqual(problems(line), [])

    def test_shell_blocks_can_be_pasted(self) -> None:
        self.assertGreater(len(SHELL_BLOCKS), 20)
        for block in SHELL_BLOCKS:
            for line in block.body.splitlines():
                with self.subTest(block.name, line=line):
                    self.assertEqual(problems(line), [])

    def test_every_fence_names_its_language(self) -> None:
        # An unlabelled block would escape the checks above.
        for path in DOCS:
            for block in blocks(path):
                with self.subTest(block.name):
                    self.assertTrue(block.language)

    def test_every_variable_has_an_example_assignment(self) -> None:
        for path in DOCS:
            text = "\n".join(item.body for item in SHELL_BLOCKS if item.path == path)
            assigned = set(re.findall(r"(?m)(?:^\s*|\bfor )(\w+)(?:=| in )", text))
            used = {
                name.strip("{}") for name in re.findall(r"\$(\w+|\{\w+)", text)
            }
            with self.subTest(path.name):
                self.assertEqual(used - assigned - KNOWN_VARIABLES, set())

    @unittest.skipUnless(SHELLS, "needs bash or zsh")
    def test_shell_blocks_parse(self) -> None:
        for shell in SHELLS:
            for block in SHELL_BLOCKS:
                with self.subTest(block.name, shell=shell):
                    result = subprocess.run(
                        [shell, "-n"], input=block.body, capture_output=True, text=True,
                    )
                    self.assertEqual((result.returncode, result.stderr), (0, ""))

    def test_documented_commands_and_options_exist(self) -> None:
        parser = build_parser()
        checked = 0
        for block in SHELL_BLOCKS:
            for line in block.body.replace("\\\n", " ").splitlines():
                words = shlex.split(line)
                if words[-1:] == ["&&"]:
                    words.pop()
                launcher = next(
                    (item for item in LAUNCHERS if words[: len(item)] == item), None
                )
                if launcher is None:
                    continue
                words = words[len(launcher) :]
                if words == ["--help"]:
                    continue
                with self.subTest(block.name, line=line):
                    parser.parse_args(words)
                    checked += 1
        self.assertGreater(checked, 30)


    def test_a_failed_step_stops_the_steps_after_it(self) -> None:
        # Otherwise a failed `collect` is followed by a spec made of old evidence.
        chains = 0
        for block in SHELL_BLOCKS:
            if not (" collect " in block.body and " export-design " in block.body):
                continue
            commands = [line for line in block.body.splitlines() if "exact-spec " in line]
            with self.subTest(block.name):
                self.assertTrue(all(line.endswith(" &&") for line in commands[:-1]))
                chains += 1
        self.assertGreaterEqual(chains, 4)

    def test_commands_run_through_uvx_keep_the_prefix(self) -> None:
        # Nothing is installed there, so a bare `exact-spec` does not exist.
        blocks_with_uvx = [item for item in SHELL_BLOCKS if "uvx " in item.body]
        self.assertTrue(blocks_with_uvx)
        for block in blocks_with_uvx:
            for line in block.body.splitlines():
                if "exact-spec " in line:
                    with self.subTest(block.name, line=line):
                        self.assertEqual(shlex.split(line)[: len(UVX)], UVX)

    def test_the_readmes_show_what_the_tool_writes(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            evidence = write_rest_input(root, {"1:1": showcase_screen()})
            DesignCompiler(
                CompileOptions(
                    feature_id="x", input_dir=None, output_dir=root / "bundle",
                    rest_input=evidence,
                )
            ).compile()
            export_design(root / "bundle", root / "spec.md")
            spec = (root / "spec.md").read_text(encoding="utf-8")
        for name in ("README.md", "README.ko.md"):
            [excerpt] = [
                item.body for item in blocks(ROOT / name) if item.language == "markdown"
            ]
            with self.subTest(name):
                self.assertIn("## Layers", excerpt)
                self.assertIn(excerpt, spec)

    @unittest.skipUnless(SHELLS, "needs bash or zsh")
    def test_the_graphics_request_sends_only_a_figma_token(self) -> None:
        [block] = [
            item for item in blocks(SKILL) if "api.figma.com/v1/images" in item.body
        ]
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            # Stands in for curl: shows its arguments and the header it is fed.
            (root / "curl").write_text('#!/bin/sh\nprintf "%s\\n" "$@"\ncat\n')
            (root / "curl").chmod(0o755)
            for content in (
                "figd_abc-1_2\n",
                "export FIGMA_TOKEN='figd_abc-1_2'\n",
                "OTHER_SECRET=hunter2\nFIGMA_TOKEN=figd_abc-1_2\nLAST=x\n",
            ):
                (root / ".figma-token").write_text(content, encoding="utf-8")
                for shell in SHELLS:
                    with self.subTest(content, shell=shell):
                        result = subprocess.run(
                            [shell, "-c", block.body],
                            env={
                                "HOME": str(root), "FILE_KEY": "AbC123",
                                "PATH": f"{root}{os.pathsep}{os.environ['PATH']}",
                            },
                            capture_output=True, text=True,
                        )
                        self.assertEqual((result.returncode, result.stderr), (0, ""))
                        arguments, _, header = result.stdout.partition("X-Figma-Token: ")
                        self.assertEqual(header, "figd_abc-1_2\n")
                        self.assertIn("ids=5:01,I12:40;3:4\n", arguments)
                        self.assertIn("https://api.figma.com/v1/images/AbC123\n", arguments)


@unittest.skipUnless(SHELLS and shutil.which("find"), "needs a POSIX shell")
class SkillLauncherLookupTest(unittest.TestCase):
    """The skill runs its own launcher, or finds the installed one."""

    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.home = Path(self.temporary.name).resolve() / "home dir"
        self.work = self.home / "work"
        self.work.mkdir(parents=True)
        self.snippet = next(
            block.body for block in blocks(SKILL) if "run_harness.py" in block.body
        )

    def _install(self, root: str) -> Path:
        launcher = self.home / root / "skills/exact-spec/scripts/run_harness.py"
        launcher.parent.mkdir(parents=True)
        launcher.write_text("print('launcher ran')\n", encoding="utf-8")
        return launcher

    def _run(self, **environment: str) -> list[list[str]]:
        base = {"HOME": str(self.home), "PATH": os.environ["PATH"]}
        results = []
        for shell in SHELLS:
            # No startup files: only what the snippet itself does.
            flags = ["--norc", "--noprofile"] if shell == "bash" else ["-f"]
            result = subprocess.run(
                [shell, *flags, "-c", self.snippet],
                cwd=self.work, env={**base, **environment},
                capture_output=True, text=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            results.append(result.stdout.splitlines())
        return results

    def test_codex_install_without_the_claude_variable(self) -> None:
        self._install(".codex/plugins/cache/exact-spec/exact-spec/1.9.0")
        newest = self._install(".codex/plugins/cache/exact-spec/exact-spec/1.10.0")
        for lines in self._run():
            self.assertEqual(lines, [str(newest), "launcher ran"])

    def test_codex_home_is_honoured(self) -> None:
        launcher = self._install("elsewhere/plugins/exact-spec")
        for lines in self._run(CODEX_HOME=str(self.home / "elsewhere")):
            self.assertEqual(lines[0], str(launcher))

    def test_claude_install_without_the_variable(self) -> None:
        launcher = self._install(".claude/plugins/cache/exact-spec/exact-spec/1.0.0")
        for lines in self._run():
            self.assertEqual(lines[0], str(launcher))

    def test_the_claude_variable_wins_when_it_is_set(self) -> None:
        self._install(".codex/plugins/exact-spec")
        launcher = self._install("from-variable")
        for lines in self._run(CLAUDE_PLUGIN_ROOT=str(self.home / "from-variable")):
            self.assertEqual(lines[0], str(launcher))

    def test_the_directory_claude_code_fills_in_wins(self) -> None:
        self._install("from-variable")
        self._install(".claude/plugins/cache/exact-spec/exact-spec/9.0.0")
        launcher = self._install(".claude/plugins/cache/exact-spec/exact-spec/1.0.0")
        # Claude Code replaces the name in the text of the skill.
        self.assertIn("${CLAUDE_SKILL_DIR}", self.snippet)
        self.snippet = self.snippet.replace(
            "${CLAUDE_SKILL_DIR}", str(launcher.parents[1])
        )
        for lines in self._run(CLAUDE_PLUGIN_ROOT=str(self.home / "from-variable")):
            self.assertEqual(lines, [str(launcher), "launcher ran"])

    def test_the_installed_copy_comes_before_the_marketplace_one(self) -> None:
        self._install(".codex/plugins/marketplaces/exact-spec")
        marketplace = self._install(".claude/plugins/marketplaces/exact-spec")
        for lines in self._run(CODEX_HOME=str(self.home / "none")):
            self.assertEqual(lines[0], str(marketplace))
        installed = self._install(".claude/plugins/cache/exact-spec/exact-spec/1.0.0")
        for lines in self._run():
            self.assertEqual(lines[0], str(installed))

    def test_a_copy_in_the_target_repository_is_not_run(self) -> None:
        self._install("work")
        launcher = self._install(".codex/plugins/marketplaces/exact-spec")
        for lines in self._run():
            self.assertEqual(lines[0], str(launcher))

    def test_the_real_launcher_runs_from_a_checkout(self) -> None:
        self.snippet = self.snippet.replace("${CLAUDE_SKILL_DIR}", str(SKILL.parent))
        for lines in self._run():
            self.assertEqual(lines[0], str(SKILL.parent / "scripts/run_harness.py"))
            self.assertIn("usage: exact-spec", "\n".join(lines))


if __name__ == "__main__":
    unittest.main()
