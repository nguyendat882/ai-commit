#!/usr/bin/env python3
"""ai-commit — generate conventional commit messages from git diff using AI."""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

import requests

DEFAULT_BASE_URL = "https://api.xiaomimimo.com/v1"
DEFAULT_MODEL = "mimo-v2.5-pro"
CONFIG_DIR = Path.home() / ".ai-commit"
CONFIG_FILE = CONFIG_DIR / "config.json"

COLORS = {
    "blue": "\033[94m",
    "green": "\033[92m",
    "yellow": "\033[93m",
    "red": "\033[91m",
    "dim": "\033[90m",
    "reset": "\033[0m",
    "bold": "\033[1m",
    "cyan": "\033[96m",
}

SYSTEM_PROMPT = """You are a commit message generator. Given a git diff, produce a commit message following the Conventional Commits specification.

Format:
<type>(<scope>): <subject>

<body>

<footer>

Rules:
- type MUST be one of: feat, fix, docs, style, refactor, perf, test, chore, ci, build
- scope is optional, use the primary module/component affected
- subject is imperative mood, lowercase, no period, max 72 chars
- body explains WHAT and WHY (not HOW), wrap at 72 chars
- footer references issues: Closes #123, Fixes #456
- If breaking changes exist, add ! after type/scope: feat(api)!: remove deprecated endpoint
- For breaking changes, add "BREAKING CHANGE: <description>" in footer

Language: {language}

Output ONLY the commit message. No markdown fences, no explanation, no extra text."""


def colorize(text: str, color: str) -> str:
    return f"{COLORS.get(color, '')}{text}{COLORS['reset']}"


def load_config() -> dict:
    if CONFIG_FILE.exists():
        with open(CONFIG_FILE) as f:
            return json.load(f)
    return {}


def save_config(config: dict):
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    with open(CONFIG_FILE, "w") as f:
        json.dump(config, f, indent=2)


def get_api_key(cli_key: str | None) -> str:
    key = cli_key or os.environ.get("MIMO_API_KEY") or load_config().get("api_key")
    if not key:
        print(colorize("Error: No API key found.", "red"))
        print("Set via: --api-key flag, MIMO_API_KEY env var, or ~/.ai-commit/config.json")
        sys.exit(1)
    return key


def run_git(args: list[str], check: bool = True) -> str:
    result = subprocess.run(["git"] + args, capture_output=True, text=True, check=check)
    return result.stdout.strip()


def get_staged_diff() -> str:
    diff = run_git(["diff", "--cached", "--stat"])
    if not diff:
        print(colorize("No staged changes found. Stage files with 'git add' first.", "red"))
        sys.exit(1)
    return run_git(["diff", "--cached"])


def get_diff_range(range_str: str) -> str:
    diff = run_git(["diff", range_str, "--stat"])
    if not diff:
        print(colorize(f"No changes found in range: {range_str}", "red"))
        sys.exit(1)
    return run_git(["diff", range_str])


def get_staged_files() -> list[str]:
    output = run_git(["diff", "--cached", "--name-only"])
    return output.splitlines() if output else []


def call_mimo(api_key: str, base_url: str, model: str, diff: str,
              language: str, max_tokens: int, temperature: float,
              commit_type: str | None, scope: str | None) -> str:
    system = SYSTEM_PROMPT.format(language=language)

    user_msg = f"Git diff:\n\n{diff}"
    if commit_type:
        user_msg += f"\n\nForce commit type: {commit_type}"
    if scope:
        user_msg += f"\nForce scope: {scope}"

    max_diff_chars = 15000
    if len(user_msg) > max_diff_chars:
        user_msg = user_msg[:max_diff_chars] + "\n\n[diff truncated]"

    url = f"{base_url}/chat/completions"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user_msg},
        ],
        "max_tokens": max_tokens,
        "temperature": temperature,
        "stream": False,
    }

    resp = requests.post(url, headers=headers, json=payload, timeout=60)
    resp.raise_for_status()
    data = resp.json()
    return data["choices"][0]["message"]["content"].strip()


def strip_markdown_fences(text: str) -> str:
    lines = text.strip().splitlines()
    if lines and lines[0].startswith("```"):
        lines = lines[1:]
    if lines and lines[-1].strip() == "```":
        lines = lines[:-1]
    return "\n".join(lines).strip()


def interactive_edit(message: str) -> str | None:
    print(colorize("\nEdit the message (empty line to keep as-is, Ctrl+C to cancel):", "dim"))
    print(colorize("---", "dim"))
    edited_lines = []
    try:
        for line in message.splitlines():
            new = input(f"  {line}\n  > ").strip()
            edited_lines.append(new if new else line)
    except KeyboardInterrupt:
        print(colorize("\nCancelled.", "dim"))
        return None
    return "\n".join(edited_lines).strip()


def do_commit(message: str, amend: bool = False):
    args = ["commit", "-m", message]
    if amend:
        args.append("--amend")
    try:
        output = run_git(args, check=True)
        print(colorize(output, "green"))
    except subprocess.CalledProcessError as e:
        print(colorize(f"git commit failed: {e.stderr.strip()}", "red"))
        sys.exit(1)


def main():
    config = load_config()

    parser = argparse.ArgumentParser(
        description="ai-commit — generate conventional commit messages using AI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""Examples:
  ai-commit                  Generate message for staged changes
  ai-commit --yes            Auto-commit without confirmation
  ai-commit --dry-run        Preview only, don't commit
  ai-commit --all            Stage all changes first
  ai-commit --lang vi        Generate in Vietnamese
  ai-commit --type fix       Force commit type
  ai-commit --amend          Amend last commit message""",
    )
    parser.add_argument("--api-key", help="MiMo API key (or MIMO_API_KEY env var)")
    parser.add_argument("--model", default=os.environ.get("MIMO_MODEL", config.get("model", DEFAULT_MODEL)),
                        help=f"Model (default: {DEFAULT_MODEL})")
    parser.add_argument("--base-url", default=os.environ.get("MIMO_BASE_URL", config.get("base_url", DEFAULT_BASE_URL)),
                        help="API base URL")
    parser.add_argument("--lang", default=config.get("language", "en"),
                        help="Language for commit message (en, vi, zh, ja, etc.)")
    parser.add_argument("--type", dest="commit_type",
                        help="Force commit type (feat, fix, refactor, etc.)")
    parser.add_argument("--scope", help="Force scope (auth, api, db, etc.)")
    parser.add_argument("--yes", "-y", action="store_true", help="Auto-commit without confirmation")
    parser.add_argument("--dry-run", "-n", action="store_true", help="Preview only, don't commit")
    parser.add_argument("--all", "-a", action="store_true", help="Stage all tracked changes first")
    parser.add_argument("--amend", action="store_true", help="Amend last commit message")
    parser.add_argument("--diff", metavar="RANGE", help="Use specific diff range (e.g., HEAD~3..HEAD)")
    parser.add_argument("--hook", metavar="FILE", help="Used as git hook (internal)")
    parser.add_argument("--max-tokens", type=int, default=config.get("max_tokens", 1024))
    parser.add_argument("--temperature", type=float, default=config.get("temperature", 0.3))
    parser.add_argument("--save-key", metavar="KEY", help="Save API key to config")

    args = parser.parse_args()

    if args.save_key:
        config["api_key"] = args.save_key
        save_config(config)
        print(colorize("API key saved to ~/.ai-commit/config.json", "green"))
        return

    api_key = get_api_key(args.api_key)

    if args.all:
        run_git(["add", "-A"])
        print(colorize("Staged all changes.", "dim"))

    if args.diff:
        diff = get_diff_range(args.diff)
    elif args.amend:
        diff = run_git(["diff", "HEAD~1..HEAD", "--cached"])
        if not diff:
            diff = run_git(["diff", "HEAD~1..HEAD"])
    else:
        diff = get_staged_diff()

    if not diff:
        print(colorize("Nothing to commit.", "red"))
        sys.exit(1)

    files = get_staged_files() if not args.diff else []
    if files:
        print(colorize(f"Analyzing {len(files)} staged file(s)...", "dim"))
        for f in files[:10]:
            print(f"  {colorize(f, 'cyan')}")
        if len(files) > 10:
            print(f"  {colorize(f'... and {len(files) - 10} more', 'dim')}")
    else:
        print(colorize(f"Analyzing diff: {args.diff or 'HEAD~1..HEAD'}...", "dim"))

    print(colorize("Generating commit message...", "dim"))
    try:
        raw = call_mimo(api_key, args.base_url, args.model, diff,
                        args.lang, args.max_tokens, args.temperature,
                        args.commit_type, args.scope)
    except requests.HTTPError as e:
        print(colorize(f"API Error: {e.response.status_code} — {e.response.text}", "red"))
        sys.exit(1)
    except requests.RequestException as e:
        print(colorize(f"Connection Error: {e}", "red"))
        sys.exit(1)

    message = strip_markdown_fences(raw)

    print(colorize("\nGenerated commit message:", "bold"))
    print(colorize("─" * 50, "dim"))
    for line in message.splitlines():
        if line.startswith(("feat", "fix", "docs", "style", "refactor", "perf", "test", "chore", "ci", "build")):
            print(colorize(f"  {line}", "green"))
        elif line.startswith("BREAKING") or line.startswith("Closes") or line.startswith("Fixes"):
            print(colorize(f"  {line}", "yellow"))
        else:
            print(f"  {line}")
    print(colorize("─" * 50, "dim"))

    if args.dry_run:
        print(colorize("\nDry run — not committing.", "dim"))
        return

    if args.hook:
        with open(args.hook, "w") as f:
            f.write(message + "\n")
        return

    if args.yes:
        do_commit(message, amend=args.amend)
        return

    try:
        answer = input(colorize("\nCommit? [y/N/edit]: ", "yellow")).strip().lower()
    except (KeyboardInterrupt, EOFError):
        print(colorize("\nCancelled.", "dim"))
        return

    if answer == "y":
        do_commit(message, amend=args.amend)
    elif answer == "edit":
        edited = interactive_edit(message)
        if edited:
            do_commit(edited, amend=args.amend)
    else:
        print(colorize("Cancelled.", "dim"))


if __name__ == "__main__":
    main()
