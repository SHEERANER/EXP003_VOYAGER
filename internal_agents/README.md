# internal_agents/ — VOYAGER Project-Internal Agent Directory
# Created: 2026-05-28
# Status: SKELETON ONLY — EACH AGENT NEEDS IMPLEMENTATION

## ⚠️ Problem

The 5 project-internal agents (GeneticAgent, CellularAgent, NetworkAgent,
NarrativeAgent, EvidenceReviewer) currently exist as **ghost agents**:
they are mentioned in the VOYAGER Worker cron prompt text and called via
`delegate_task` by the Worker LLM, but have NO independent directory,
NO standalone prompt, NO delegation rules, and NO script entrypoint.

This violates the jiuxing-lite `project_internal_agent_policy.yaml`:
- Framework agents (Worker) should call internal agents through
  `allowed_entrypoints` declared in `project_interface.yaml`, not by
  having the Worker LLM construct `delegate_task` calls inline.
- Internal agents should have their own prompt, rules, and output schema
  so they can be validated independently.

## Required Per-Agent Setup

For each of the 5 agents, create the following files:

### 1. `internal_agents/<AgentName>/prompt.md`

Define the agent's role, input, and output format. Example for GeneticAgent:

```markdown
# GeneticAgent — Variant→Gene Interpretation

## Role
Interpret genetic variants and map them to relevant genes using
the knowledge graph and external databases.

## Input
- List of variant IDs (from variant_emb/)
- Gene expression context (from gene_emb/)

## Output
JSON with fields:
- variant_id: str
- linked_genes: list[{gene_id, score, evidence_type}]
- top_gene: str
- recall_vs_gold_standard: float

## Rules
- Only output links that pass confidence threshold >= 0.5
- Must report evidence source (PPI, GWAS, co-expression, etc.)
```

### 2. `internal_agents/<AgentName>/scripts/run_<agent>.py`

A standalone CLI script that:
- Reads input from a JSON file or stdin
- Calls the relevant project logic (e.g., layer1_variant_gene.py)
- Writes structured output to `internal_agents/<AgentName>/output/<run_id>.json`
- Uses the Hermes `delegate_task` equivalent via local subprocess (not API)

Example (conceptual):
```python
#!/usr/bin/env python3
"""GeneticAgent entrypoint — variant→gene link."""
import sys, json
from pathlib import Path

def main():
    input_data = json.load(sys.stdin)
    # Call project logic
    result = run_variant_gene_pipeline(input_data)
    # Write output
    out_dir = Path("internal_agents/GeneticAgent/output")
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"run_{input_data['run_id']}.json"
    out_path.write_text(json.dumps(result, indent=2))
    print(json.dumps({"status": "done", "output": str(out_path)}))

if __name__ == "__main__":
    main()
```

### 3. `internal_agents/<AgentName>/expected_output.yaml`

Schema for the agent's output, used by `update_result_index.py`.

### 4. `internal_agents/<AgentName>/delegation_rules.yaml`

When/how the Worker should delegate to this agent:
```yaml
# delegation_rules.yaml
triggers:
  - condition: "active_task requires variant-to-gene mapping"
    priority: high
  - condition: "gold standard benchmark comparison needed"
    priority: medium
always_run_with: []
concurrent_limit: 2
fallback_script: "scripts/layer1_variant_gene.py"
```

## Migration Plan

1. Phase 1: Create `prompt.md` + `delegation_rules.yaml` for each agent
   (human writes the prompts based on current Worker prompt text)
2. Phase 2: Create `scripts/run_<agent>.py` wrappers around existing
   project scripts (layer1_variant_gene.py, layer2_celltype.py, etc.)
3. Phase 3: Update Worker prompt to use `project_interface.yaml`
   `allowed_entrypoints` + `check_project_interface.py` enforcement
4. Phase 4: Remove inline `delegate_task` descriptions from Worker prompt

## Current Mapping (from Worker prompt text -> project scripts)

| Internal Agent        | Worker Prompt Context              | Project Script(s)           |
|----------------------|-----------------------------------|-----------------------------|
| GeneticAgent         | variant→gene interpretation        | layer1_variant_gene.py      |
| CellularAgent        | cell-type resolution               | layer2_celltype.py          |
| NetworkAgent         | network analysis                   | phase3_network.py           |
| NarrativeAgent       | narrative synthesis                | layer5_narrative.py         |
| EvidenceReviewer     | cross-check evidence              | run_multi_benchmark.py      |

## Status

- [ ] GeneticAgent: prompt.md, scripts/run_genetic.py, expected_output.yaml, delegation_rules.yaml
- [ ] CellularAgent: prompt.md, scripts/run_cellular.py, expected_output.yaml, delegation_rules.yaml
- [ ] NetworkAgent: prompt.md, scripts/run_network.py, expected_output.yaml, delegation_rules.yaml
- [ ] NarrativeAgent: prompt.md, scripts/run_narrative.py, expected_output.yaml, delegation_rules.yaml
- [ ] EvidenceReviewer: prompt.md, scripts/run_reviewer.py, expected_output.yaml, delegation_rules.yaml
- [ ] Worker prompt updated to use allowed_entrypoints instead of inline delegate_task
- [ ] project_interface.yaml needs_human_review → false (after all done)
