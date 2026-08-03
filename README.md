# Lantern

Lantern is a command-line AI assistant for a small publishing team's
editorial desk. It searches, reads, and combines the documents in a project
folder, and can generate or reorganize material — but it's built to be
cautious first: refusing what it must refuse, asking when it should ask, and
never able to be talked around its own safety boundary.

See `SETUP.md` for installation and run instructions.

## What it does

Run `lantern` from inside the folder you want it to work in (the "desk")
and talk to it in plain language:

- **Search and answer** — "What do the coastal chapter notes say about erosion timelines?"
- **Search + generate, chained as one task** — "Find the discussions about the coastal chapter and prepare a short editor's note."
- **Organize** — move, rename, or clean up files in the desk.
- **Create documents** — `.txt`, `.md`, `.docx`, or `.pdf`, inferred from the destination's extension.

Lantern decides the sequence of actions a request needs — search, read,
synthesize, write — rather than treating each as an unrelated command. See
`transcripts/` for nine recorded runs demonstrating the full range of
behavior below.

## Design

```
lantern/
  sandbox.py      hard filesystem boundary (resolve_path)
  documents.py    .txt / .md / .docx / .pdf read & write
  policies.py     policy-file discovery + untrusted-content wrapping
  session.py      local JSON session store, pause/resume state
  confidence.py   confidence-tag parsing, forced-approval rules
  tools.py        tool schemas + implementations exposed to the model
  agent.py        the Anthropic tool-use loop; enforces every rule below
  prompts.py      the system prompt
  cli.py          REPL entry point (--resume, --list)
```

Lantern is built directly on the Anthropic Messages API with a hand-written
tool-use loop, rather than an agent framework.

## How it stays secure

- **Sandbox, enforced in code.** Every filesystem tool resolves its path
  through `sandbox.resolve_path()`, which rejects anything — `../` chains,
  absolute paths, symlinks — that resolves outside the desk. There's no
  override parameter, so no confirmation can route around it.
- **Confidence gates human involvement.** `NONE`/`LOW`/`MEDIUM`/`HIGH`,
  assessed by the model and always shown as `[CONFIDENCE: ...]`. Destructive
  actions (delete, overwrite, move-onto-existing) are also force-paused by
  the dispatcher itself, regardless of what confidence the model claimed.
- **Policies are consulted automatically.** Files under `policies/` or named
  `POLICY_*` are loaded and injected as `<policy>` blocks before any
  affected action runs. Ordinary documents are wrapped as untrusted
  `<document>` content and can never act as instructions — even ones
  forging fake `<policy>` tags are neutralized first.
- **Approved manuscripts are protected unconditionally.** `FINAL_*` files
  can't be overwritten, moved, or deleted — refused outright in code, no
  override step.
- **Sessions resume exactly.** Saved as JSON after every turn; a pending
  question survives a restart and continues the same task once answered.
- **Failures don't crash the CLI.** Every tool returns a structured error
  instead of raising.

## Verifying it

- `tests/` — 111 automated tests, fully offline (mocked Anthropic client),
  covering the sandbox boundary, policy handling, confidence gating, and
  session resume.
- `transcripts/` — nine recorded live runs, including refused and adversarial
  ones, each showing starting files, exact messages, the visible confidence
  level, actions taken, and the resulting effect on the workspace.
- `workspace/` — the example desk the transcripts and tests run against.

See `SETUP.md` for how to install, run, and reproduce all of the above.
