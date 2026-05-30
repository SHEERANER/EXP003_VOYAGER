# Worker Workspace — ADV021_RUN_PIPELINE
Materialized: ADV-021 Mentor Direct Assignment
Project: EXP003_VOYAGER

## Task
Mentor ADV-021: Re-run `python3 scripts/full_pipeline_test.py`. ADV-021 code fix (post-ranking curated fallback) is already in place in layer1_variant_gene.py (lines 308-317). This fixes the bug where FGFR3/SOD1/KCNH2 rsIDs existed in KG (snp_nodes) but lacked gene edges, so the curated dict never triggered.

EXPECTED: quality >= 0.844 (target 0.8 met).

## ONE STEP
```
cd /data/zhangshichen/jiuxing/research/experiments/EXP003_VOYAGER && python3 scripts/full_pipeline_test.py 2>&1
```

## After execution
1. Read output/full_pipeline_test.json
2. Report quality + per-gene breakdown in meeting_notes.md
3. If quality >= 0.8 → set target.reached=true in agent_control.yaml

## Rules
- Read ONLY files in input/ and TASK_CARD.short.yaml + agent_control.yaml
- Write ONLY to meeting_notes.md and output/
- Do NOT modify any Python scripts
- Do NOT read task_cards/claimed/
