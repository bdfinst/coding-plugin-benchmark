"""
claude_cli.py — shared helper for one-shot LLM calls (judging a run record,
extracting one from a transcript) routed through the `claude` CLI instead of
the Anthropic API directly.

Why: this reuses whatever auth your normal `claude` session already has
(subscription login, or ANTHROPIC_API_KEY if that's what you use) instead of
requiring a separately funded API key. Note that if ANTHROPIC_API_KEY is set
in the environment it takes precedence over a subscription login — if you
hit "credit balance too low" but your interactive `claude` sessions work
fine, unset it and let the CLI fall back to your login.

Each call is a single headless `claude -p` turn with `--safe-mode` (no
ambient CLAUDE.md/skills/plugins/hooks/MCP) and all built-in tools disabled —
these are pure text-in/text-out judgment calls, not agentic sessions, so
there's nothing for a tool to do and no session worth persisting.
"""
import json
import shutil
import subprocess

DEFAULT_MODEL = "claude-sonnet-4-6"
DEFAULT_TIMEOUT = 180


def available():
    return shutil.which("claude") is not None


def call(prompt, model=DEFAULT_MODEL, timeout=DEFAULT_TIMEOUT):
    """Runs one headless, tool-free `claude -p` turn and returns the result text."""
    command = [
        "claude", "-p",
        "--safe-mode",
        "--tools", "",
        "--no-session-persistence",
        "--output-format", "json",
        "--model", model,
        prompt,
    ]
    try:
        proc = subprocess.run(command, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise RuntimeError(f"claude CLI call timed out after {timeout}s")

    try:
        response = json.loads(proc.stdout)
    except json.JSONDecodeError as e:
        raise RuntimeError(
            f"claude CLI returned unparseable output: {e}\n"
            f"stdout={proc.stdout!r}\nstderr={proc.stderr!r}"
        )

    if response.get("is_error"):
        raise RuntimeError(f"claude CLI call failed: {response.get('result')}")

    return response.get("result", "")


def call_json(prompt, model=DEFAULT_MODEL, timeout=DEFAULT_TIMEOUT):
    """Calls `call()` and parses the result as JSON, stripping markdown fences if present."""
    text = call(prompt, model=model, timeout=timeout).strip()
    text = text.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    return json.loads(text)
