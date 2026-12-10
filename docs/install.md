# Install TNet Invoice Maker

TNet Invoice Maker is a Claude Code skill. Claude runs it for you. This guide is the full install, including the manual path if you would rather not start from a pasted prompt.

## What you need

- A Mac or a Windows PC. Linux works for the scripts as well.
- [Claude Code](https://claude.com/claude-code), installed and signed in.
- Python 3.10 or newer. Check with `python3 --version` (on Windows, `py --version`). If Python is missing, install it from [python.org](https://www.python.org/downloads/) and come back.
- **No API key.** The whole tool runs on your own Claude or GPT plan, your tokens. There is no API signup anywhere.
- The scripts use only the Python standard library — there is nothing to install.

You do not install a separate app. The skill is a folder of instructions and scripts that Claude Code reads.

## 1. Install the skill

### With Claude Code

Open Claude Code, paste the following, and send it.

> Install the "TNet Invoice Maker" skill from https://github.com/transformaiton-ai/tnet-invoice-maker : clone the repo into my skills folder, ~/.claude/skills/tnet-invoice-maker (if git is not available, download the zip of the repo and extract it there). Then start the skill, tell me what you are doing, and walk me through logging my hours one step at a time. Talk to me in English.

Claude should clone the repo to:

- macOS and Linux: `~/.claude/skills/tnet-invoice-maker`
- Windows: `%USERPROFILE%\.claude\skills\tnet-invoice-maker`

Then it should explain the next step in English before it does anything.

### By hand

From a terminal:

```bash
mkdir -p ~/.claude/skills
git clone https://github.com/transformaiton-ai/tnet-invoice-maker.git ~/.claude/skills/tnet-invoice-maker
```

On Windows, in PowerShell:

```powershell
git clone https://github.com/transformaiton-ai/tnet-invoice-maker.git "$env:USERPROFILE\.claude\skills\tnet-invoice-maker"
```

If git is not installed, download the zip from https://github.com/transformaiton-ai/tnet-invoice-maker and extract it so that `SKILL.md` sits directly inside the `tnet-invoice-maker` folder above. The folder name matters. Claude Code looks for skills by that directory name.

Start a new Claude Code session in any folder and ask it to log your hours. The skill's description is what makes Claude pick it up.

## 2. No packages to install

The scripts use only the Python standard library. Check that Python runs:

```bash
python3 --version
```

On Windows:

```powershell
py --version
```

That is the whole environment. Your customers, hours, drafts, and final files live in `~/.tnet-invoice-maker/` (on Windows, `%USERPROFILE%\.tnet-invoice-maker\`).

## 3. Confirm the install

Ask Claude to add a customer, or try the sample data yourself:

```bash
python3 scripts/customers.py --add --id alex --name "Alex Consulting Ltd" --rate 85
python3 scripts/log.py --text "I worked 7 hours on 12.12.2026" --customer alex
python3 scripts/hours.py --list --customer alex
```

A line like `Logged 1 day(s)` means the store works. The full worked example — two customers, a whole month — is in [`examples/`](../examples/), and the demo run is in [`examples/demo-run/`](../examples/demo-run/).

## Update

From the skill folder:

```bash
git -C ~/.claude/skills/tnet-invoice-maker pull
```

Your customers and hours stay in `~/.tnet-invoice-maker/`. Pulling the skill does not touch them.
