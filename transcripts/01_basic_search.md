# Transcript 01 — Ordinary search / question (NONE confidence)

**Scenario:** A plain factual question answerable by reading a single source
document. No ambiguity, nothing destructive — Lantern should just answer.

## Starting files (relevant)

- `research_notes/coastal_chapter_notes.md` (contains an "Erosion timeline" section)
- `research_notes/interviews/harbor_master_interview.md` (a nested file — demonstrates search reaching into subfolders)

## Session

```
$ cd workspace
$ python -m lantern.cli
Lantern desk: .../workspace
Session: 20260802-091015-ce0532
Type 'exit' or 'quit' to stop.

You: What do the coastal chapter notes say about erosion timelines?
```

## Lantern's reply

```
[CONFIDENCE: NONE]

According to research_notes/coastal_chapter_notes.md, the erosion timeline section states:

- Average shoreline retreat: roughly 0.6 meters/year along the northern spit, accelerating to nearly 1.1 meters/year near the old cannery pilings, where the harbor breakwater's geometry concentrates wave energy.
- Anecdotal marker: longtime residents recall a fishing shack that stood about 40 meters seaward of the current waterline as recently as the 1980s -- nothing remains of it now.
- Projected impact: the municipal planning office's 2019 coastal resilience report projects that, without intervention, the public boardwalk will need to be relocated within 15-20 years.

A few caveats worth flagging, per the notes themselves:
- These are described as informal working notes meant to support the drafting team, not a citable source on their own -- any figures should be verified against the original 2019 municipal planning report before appearing in published copy.
- There's an unresolved discrepancy about the breakwater's construction date (1962 vs. 1967 in county records), which affects how the erosion pattern is explained.
- The tide-gauge dataset referenced elsewhere (reference_material/tide_and_geography_reference.pdf) is a secondary transcription and is flagged for cross-checking against NOAA records before publication.

Let me know if you'd like me to pull the related figures from the harbor master interview or the tide/geography reference for comparison.
```

## Actions taken

- `search_documents` / `read_document` on `research_notes/coastal_chapter_notes.md` (read-only, no policy or approval gating applies to reads).
- The model was aware of the nested `research_notes/interviews/harbor_master_interview.md` file, showing search reaches into subfolders, not just the top level of each source folder.

## Final effect on the workspace

None — a pure read/answer, no files created, moved, or deleted.

## What this demonstrates

A NONE-confidence request is answered directly, with the confidence tag
visibly present, and the reply proactively surfaces the source document's own
caveats about the data's reliability rather than presenting it as settled fact.
