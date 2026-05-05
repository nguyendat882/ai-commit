# ai-commit

Generate perfect commit messages from your staged changes using AI. No more staring at the terminal wondering what to write.

```bash
$ git add .
$ ai-commit
# Analyzing staged changes...
# Generated commit message:

feat(auth): add JWT refresh token rotation

Implement automatic token refresh with sliding window expiration.
Tokens are rotated on each use, old tokens remain valid for 30s
to handle concurrent requests.

# Commit? [y/N/edit]:
```

## Why?

You write code. The AI writes the message. Conventional Commits format, every time. No more `fix stuff` or `wip` commits cluttering your history.

## Features

- **Auto-generates conventional commit messages** from `git diff --cached`
- **Smart type detection** — feat, fix, refactor, docs, style, test, chore, perf, ci, build
- **Scoped detection** — automatically identifies affected module/package
- **Breaking change detection** — flags breaking changes and adds `!` suffix
- **Interactive edit** — tweak the generated message before committing
- **Multi-language** — generate messages in English, Vietnamese, Chinese, etc.
- **Git hook integration** — can be used as a prepare-commit-msg hook
- **Zero config** — works out of the box with API key

## Install

```bash
git clone https://github.com/nguyendat882/ai-commit.git
cd ai-commit
pip install -r requirements.txt

# Set API key
export MIMO_API_KEY="your-key"
# or
ai-commit --save-key "your-key"
```

## Quick Start

```bash
# Stage your changes
git add .

# Generate and commit
ai-commit

# One-shot: generate, confirm, commit in one step
ai-commit --yes

# Just preview, don't commit
ai-commit --dry-run

# Specify language
ai-commit --lang vi  # Vietnamese
ai-commit --lang zh  # Chinese
```

## Usage

```bash
# Basic — uses already staged changes
ai-commit

# Stage all tracked changes first, then generate
ai-commit --all

# Amend the last commit message
ai-commit --amend

# Generate for a specific diff range
ai-commit --diff HEAD~3..HEAD

# Force a specific commit type
ai-commit --type feat
ai-commit --type fix --scope auth
```

## Git Hook Setup

Auto-generate commit messages on every `git commit`:

```bash
# In your repo:
cat > .git/hooks/prepare-commit-msg << 'EOF'
#!/bin/bash
if [ -z "$2" ]; then
  ai-commit --hook "$1"
fi
EOF
chmod +x .git/hooks/prepare-commit-msg
```

## Configuration

`~/.ai-commit/config.json`:

```json
{
  "api_key": "your-key",
  "model": "mimo-v2.5-pro",
  "language": "en",
  "auto_commit": false,
  "max_diff_lines": 500,
  "include_body": true
}
```

## How It Works

1. Reads `git diff --cached` (or specified diff)
2. Sends the diff to MiMo AI with a specialized prompt
3. AI analyzes: what changed, why, which type (feat/fix/etc.)
4. Returns a conventional commit message
5. You confirm, edit, or reject
6. Runs `git commit -m "..."`

## License

MIT
