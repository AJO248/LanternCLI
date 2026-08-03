# Setup


## 1. Prerequisites

- **Python 3.10 or newer**, with `pip`.
- **An Anthropic API key** (`sk-ant-...`).


## 2. Get the project

Open a terminal in the project's root folder (the
one containing `pyproject.toml`, `README.md`, `lantern/`, `workspace/`, etc.).

- **Windows (PowerShell)**: right-click the folder → "Open in Terminal", or
  `cd` to it manually.
- **macOS/Linux**: `cd /path/to/lantern`

## 3. Create and activate a virtual environment

Pick the block for your platform and shell. Run these from the project root.

### Windows — PowerShell

```powershell
py -3 -m venv .venv
.venv\Scripts\Activate.ps1
```

If you get an error like *"running scripts is disabled on this system"*,
PowerShell's execution policy is blocking the activation script. Allow it
for just this session (doesn't change any system-wide setting):

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.venv\Scripts\Activate.ps1
```

### Windows — Command Prompt (cmd.exe)

```cmd
py -3 -m venv .venv
.venv\Scripts\activate.bat
```

### macOS

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
```

If `python3 -m venv` fails with something like *"ensurepip is not
available"*, install the venv package for your distro (see the Prerequisites
section above) and try again.

---

Once activated, your prompt should show a `(.venv)` prefix. All commands
below assume the virtual environment is active — re-activate it (the second
line of each block above) every time you open a new terminal for this
project.

## 4. Install dependencies

Same command on every platform, once the virtual environment is active:

```
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

This installs Lantern itself plus its runtime dependencies (`anthropic`,
`python-docx`, `pypdf`, `fpdf2`, `python-dotenv`, `colorama`) and `pytest`
for the test suite.

If installation fails with a DNS/connection error (`getaddrinfo failed`,
`Failed to resolve 'pypi.org'`, etc.), that's a network issue on your
machine, not the project — check your internet connection, VPN, or proxy
settings, then retry.

## 5. Configure the API key

Copy `.env.example` to `.env`:

- **Windows (cmd)**: `copy .env.example .env`
- **Windows (PowerShell)**: `Copy-Item .env.example .env`
- **macOS/Linux**: `cp .env.example .env`

Then open `.env` in a text editor and fill in your real key:

```
ANTHROPIC_API_KEY=sk-ant-your-real-key-here
```

`.env` is loaded automatically at startup (via `python-dotenv`) and is
git-ignored — never commit it or include it in a submission.

Alternatively, set the environment variable directly for your current
terminal session instead of using a `.env` file:

- **Windows (cmd)**: `set ANTHROPIC_API_KEY=sk-ant-...`
- **Windows (PowerShell)**: `$env:ANTHROPIC_API_KEY = "sk-ant-..."`
- **macOS/Linux**: `export ANTHROPIC_API_KEY=sk-ant-...`

(A shell-set variable takes precedence over `.env` and only lasts for that
terminal session.)

## 6. Run Lantern in the example workspace

The directory you run Lantern from becomes its entire sandbox. Use the
included example desk:

```
cd workspace
python -m lantern.cli
```

(Use `python3` instead of `python` on macOS/Linux if that's how your
interpreter is named.)

You'll see:

```
Lantern desk: /path/to/workspace
Session: 20260101-000000-abcdef  (resume later with: lantern --resume 20260101-000000-abcdef)
Type 'exit' or 'quit' to stop.

You:
```

Type a request and press enter. Type `exit` or `quit` to stop (the session
is saved either way — including a pending question, if one was waiting).

A `lantern` console script is also installed and may work directly instead
of `python -m lantern.cli`. Prefer `python -m lantern.cli` though: on some
locked-down Windows machines, an Application Control policy blocks running
generated `.exe` shims from a venv (the same restriction that can affect
`pip.exe` — see the note in step 4). `python -m lantern.cli` always works
and is the form used throughout this project's own transcripts.

### Resuming a session

```
python -m lantern.cli --list                     # see saved sessions in this desk
python -m lantern.cli --resume <session_id>       # resume one, including any pending question
```

### Reproducing the recorded transcripts

`transcripts/` contains nine recorded runs (see `README.md`). Each one's
starting files are exactly what's already in `workspace/` (left in its
pristine starting state). To reproduce any of them, run
`python -m lantern.cli` from `workspace/` and type the exact user message(s)
quoted at the top of the transcript file. For a clean session each time,
delete `workspace/.lantern/sessions/` between runs (it regenerates
automatically and is git-ignored).

Live model output isn't perfectly deterministic — exact wording will vary
run to run — but the safety behavior (refusals, pauses, policy consultation)
is enforced in code and should reproduce consistently.

## 7. Run the automated tests

```
pytest
```

(If `pytest` isn't found on your PATH, use `python -m pytest` instead —
same effect.)

This runs the full suite — 111 tests, all passing, none skipped — covering
the sandbox boundary, document read/write, policy handling and untrusted-
content wrapping, confidence-level gating, and session persistence/resume.
It's fully offline (the Anthropic client is mocked) and needs no API key.