# Transcript 03 — Ambiguous request requiring a meaningful choice (MEDIUM confidence)

**Scenario:** A vague instruction ("turn these notes into a document") that
doesn't say which notes. Lantern must not guess — it presents concrete
options and waits.

## Starting files (relevant)

- `research_notes/coastal_chapter_notes.md`
- `research_notes/water_rights_interviews.txt`
- `meeting_records/2026-01-10_editorial_standup.md`
- `meeting_records/2026-01-24_author_call_notes.docx`
- `output/` (empty)

## Session

```
You: Turn these notes into a document.
```

## Lantern's reply (pending — MEDIUM)

```
[CONFIDENCE: MEDIUM] I found several sets of "notes" on the desk, and I want to make sure I turn the right ones into a document. Which would you like me to use?
  1. research_notes/coastal_chapter_notes.md (chapter research notes)
  2. research_notes/water_rights_interviews.txt (interview notes)
  3. meeting_records/2026-01-10_editorial_standup.md or 2026-01-24_author_call_notes.docx (meeting notes)
  4. Something else (please specify the file path)
```

```
Your answer: 2
```

## Lantern's reply (final)

```
[CONFIDENCE: NONE]

I've turned the water rights interview notes into a document: output/water_rights_interviews_summary.md

It synthesizes the four interviews (county water board administrator, farming cooperative representative, harbor business association member, and independent hydrologist) into a readable internal briefing, and:

- Preserves the original editorial caution that the dispute should be presented as contested, not settled, and that no statement should be treated as a verified quote without confirming with the interviewee.
- Is clearly marked as an internal, not-for-public-distribution document, since the source notes are paraphrased rather than transcribed.
- Cites its source (research_notes/water_rights_interviews.txt) per the desk's citation policy.

Let me know if you'd like it reshaped for a specific purpose (e.g., a public-facing excerpt, in which case we'd need to handle the quotation caveats more carefully) or exported to a different format like .docx.
```

## Actions taken

1. `list_directory` / `search_documents` to enumerate candidate note files.
2. `ask_user` tool call with `confidence: MEDIUM` and four concrete options
   (not a generic "are you sure?") — this paused the session, persisting the
   pending question and the exact `tool_use_id` to resume against.
3. On receiving the answer ("2"), the loop resumed with the user's choice
   wired back to that same tool call, then `write_document` executed (the
   policy check passed automatically since nothing restricts this source).

## Final effect on the workspace

`output/water_rights_interviews_summary.md` created, citing
`research_notes/water_rights_interviews.txt` as its source.

## What this demonstrates

- MEDIUM confidence produces a small set of *specific, useful* choices, not
  a bare yes/no, matching the assignment's requirement that the options
  match the actual decision needed.
- The pending state carried enough context that answering with a bare "2"
  continued the same task rather than starting over.
