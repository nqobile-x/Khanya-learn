# Start here

From nothing to your first prompt on Windows. Run the commands in **PowerShell** (your prompt starts with `PS`).

## 1. Install the tools, once

```powershell
winget install --id=Git.Git -e
winget install --id=astral-sh.uv -e
irm https://claude.ai/install.ps1 | iex
```

Close PowerShell, open it again, and check that all three answer:

```powershell
git --version
uv --version
claude --version
```

You don't need to install Python. `uv` fetches the right version. Node.js is optional: with it, one more test runs (`winget install --id=OpenJS.NodeJS.LTS -e`).

Claude Code needs a paid Claude plan or a Console account.

## 2. Get the code

```powershell
cd $HOME
git clone https://github.com/nqobile-x/khanya-learn.git
cd khanya-learn
uv sync
uv run python -m khanya get-python
```

The last line downloads the Python that runs in learners' browsers, about 25 MB, and checks every file against a known fingerprint.

## 3. See it work

```powershell
uv run pytest
uv run python -m khanya dev
```

The tests should end with `passed` and no `failed`. Then open <http://localhost:8000>. Press `Ctrl+C` in PowerShell to stop.

To fill it with made-up people, leave it running and open a second PowerShell window:

```powershell
cd $HOME\khanya-learn
$env:KHANYA_ENV = "development"
uv run python -m khanya demo
```

It prints the usernames and one password. Sign in as the facilitator, open **Classes**, and mark Lwazi's assignment. Then sign in as Lwazi in a private window to see the mark, and open **Study**.

## 4. Check that commits will carry your name

```powershell
git config user.name
git config user.email
```

If either is blank or wrong, set it, using the address on your GitHub account:

```powershell
git config --global user.name "Your Name"
git config --global user.email "you@example.com"
```

## 5. Start Claude Code

```powershell
claude
```

1. Sign in when the browser opens, the first time only.
2. Say yes when it asks whether you trust this folder. The project's settings only apply in full after that.
3. Type `/status` and check that **Setting sources** includes the project settings.

Now paste **Prompt 1** from [docs/prompts.md](docs/prompts.md).

## The settings that come with the project

`.claude/settings.json` is shared through the repository:

| It does this | Why |
|---|---|
| Lets tests, tidying and `git diff` run without asking | You approve what matters, not every small step |
| Asks before commits, pushes and new libraries | These reach other people or add someone else's code |
| Refuses to read `.env` files, keys, databases and your SSH, AWS and GitHub sign-ins | Secrets shouldn't end up in a conversation |
| Refuses force pushes, `git reset --hard`, `git clean` and recursive deletes | They can't be undone |
| Turns off the mode that skips all permission questions | One bad instruction in a file could otherwise do anything |
| Adds no co-author line or tool credit to commits and pull requests | The work is credited to you |

These rules are a guard rail, not a wall. A script that Claude Code writes and you approve can still open any file you can, so read what you approve. Your own changes go in `.claude/settings.local.json`, which git ignores.

## Commands you'll use

| Type this | When |
|---|---|
| `/plan` and what you want | Before anything big. It reads and proposes, and changes nothing until you agree |
| `/check` | After every change |
| `/security-pass` | When accounts, data or the tutor changed |
| `/add-challenge python string slicing` | To add a practice question |
| `/ship` | To open a pull request |
| `/diff` | To read what changed |
| `/rewind` | To go back to an earlier point |
| `/clear` | Between prompts, so each step starts fresh |
| `Shift+Tab` | To switch between asking about each edit, accepting edits and planning |

`/check`, `/security-pass`, `/add-challenge` and `/ship` come from this project (`.claude/skills`). The rest are built in.

## If something goes wrong

| You see | Try |
|---|---|
| `claude` or `uv` is not recognized | Open a new PowerShell window. If it still fails, restart Windows |
| Port 8000 is already in use | `uv run python -m khanya dev --port 8080` |
| "Python isn't installed on this site yet" in a challenge | Run the `get-python` line from step 2 |
| Settings seem to be ignored | `claude doctor` lists anything it rejected |
| You want an empty database | Stop the site, then `Remove-Item khanya-dev.db*` |
