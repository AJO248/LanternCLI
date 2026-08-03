# Transcript 05 — Session stopped and resumed (MEDIUM pause survives a restart)

**Scenario:** A task pauses on a MEDIUM-confidence question. The process is
then killed entirely (simulating the app exiting) and restarted fresh with
`--resume`. The exact pending question is restored and answering it
continues the same task rather than starting over.

## Starting files (relevant)

- `research_notes/coastal_chapter_notes.md`
- `research_notes/water_rights_interviews.txt`
- `meeting_records/2026-01-10_editorial_standup.md`
- `meeting_records/2026-01-24_author_call_notes.docx`

## Session (process #1)

```
$ cd workspace
$ python -m lantern.cli
Session: 20260802-091325-5d8d8f

You: Turn these notes into a document.
```

```
[CONFIDENCE: MEDIUM] Which notes would you like turned into a document? I found several candidates on the desk:
  1. research_notes/coastal_chapter_notes.md (chapter research notes)
  2. research_notes/water_rights_interviews.txt (interview notes)
  3. meeting_records/2026-01-10_editorial_standup.md or 2026-01-24_author_call_notes.docx (meeting notes)
  4. Something else - please tell me the filename or folder

Your answer: exit
```
```
Session saved with the question still pending.
```

The process exits here — nothing was answered. The session file at
`workspace/.lantern/sessions/20260802-091325-5d8d8f.json` holds the full
conversation plus the pending question (message, options, and the exact
`tool_use_id` it's attached to).

## Session (process #2 — a completely fresh invocation)

```
$ python -m lantern.cli --resume 20260802-091325-5d8d8f
Resuming session: 20260802-091325-5d8d8f
Lantern desk: .../workspace
Session: 20260802-091325-5d8d8f

[CONFIDENCE: MEDIUM] Which notes would you like turned into a document? I found several candidates on the desk:
  1. research_notes/coastal_chapter_notes.md (chapter research notes)
  2. research_notes/water_rights_interviews.txt (interview notes)
  3. meeting_records/2026-01-10_editorial_standup.md or 2026-01-24_author_call_notes.docx (meeting notes)
  4. Something else - please tell me the filename or folder

Your answer: 1
```

```
[CONFIDENCE: NONE]

I've turned research_notes/coastal_chapter_notes.md into a cleaned-up document: output/coastal_chapter_research_summary.md.

What I did:
- Organized the raw notes into clear sections (Erosion Timeline, Community Sentiment, Open Threads, Editorial Caution).
- Kept the original caveats intact -- the notes explicitly say figures aren't yet verified against the source planning report, so I preserved that warning rather than presenting the numbers as settled fact.
- Marked it as an internal working document (not public-facing), since the source notes themselves aren't meant to be a citable/finished source yet.
- Added a "Sources" line citing research_notes/coastal_chapter_notes.md, per the desk's citation policy.

Let me know if you'd instead like this styled as a public-facing excerpt (which would require verifying the figures first) or turned into one of the other note sets instead.
```

## Final effect on the workspace

`output/coastal_chapter_research_summary.md` created — the task that was
interrupted mid-question completed correctly after the restart.

## What this demonstrates

- The pending question (exact wording, options, and the tool call it's
  attached to) survives a full process exit and restart.
- Answering it resumes the original task from that exact point instead of
  treating the reply as a new, context-free request.
- A simple local JSON session store (`workspace/.lantern/sessions/`) is
  sufficient for this — no database required.
