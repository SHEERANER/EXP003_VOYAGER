# Worker Workspace — UNKNOWN
Materialized: 2026-05-29T05:01:07.222242+00:00
Project: EXP003_VOYAGER

## Task
No description

## Rules
- Read ONLY files in input/ and TASK_CARD.short.yaml
- Write ONLY to output/
- Do NOT read any file outside this workspace
- Do NOT read archive/, logs/, runs/, checkpoints/
- Do NOT launch training (training_allowed=False)
- Do NOT modify any code outside output/

## Input Files
  - STATUS.yaml
  - runtime/takeover_trigger.yaml
  - summaries/mentor_advice.current.yaml

## Output
- Write results to output/
- Update meeting_notes.md if project-level status changes
