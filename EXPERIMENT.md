# VOYAGER Experiment Plan

## Goal
Build an LLM-driven agent that interprets human genomic variants as complete causal narratives (DNA→gene→cell type→cell communication→druggability→disease), benchmarking against KGWAS disease critical network on gene prioritization.

## Phase 1: Foundation (Day 1-2)
### 1.1 KGWAS KG → SQLite Export
- Read node_idx2id.pkl, edge_index.pkl, embedding pkl files
- Create indexed SQLite DB (kg.db) with snp_nodes, gene_nodes, go_nodes, and edge tables
- Verify: 100% fidelity — all nodes and edges exported

### 1.2 Gold Standard Construction
- 10 high-confidence (variant, gene, disease) triples from GWAS Catalog + ClinVar + Open Targets
- Must have: rsID, causal gene (L2G score > 0.5 or literature-curated), disease name
- Used as benchmark for gene prioritization accuracy

### 1.3 Layer 1 Agent: Variant→Gene
- Input: rsID or gene name
- Query KGWAS SQLite for variant→gene edges + PPI neighbors
- Query AlphaGenome API for expression effect predictions (fallback if API unavailable)
- LLM ranks candidate genes with confidence scores

### 1.4 Benchmark: VOYAGER vs KGWAS
- Metric: Top-K gene recall on gold standard 10 triples
- KGWAS baseline: attention-weight-based neighbor walk (variant→top-K genes)
- VOYAGER: LLM-ranked gene list after integrating KG + external DBs

## Phase 2: Full Pipeline (Day 3-4)
### 2.1 Layer 2: Cell Type Resolution
- HPA rna_single_cell_type.tsv → local query
- Match target genes to disease-relevant cell types
### 2.2 Layer 3: Cell-Cell Communication
- STRING API: PPI + ligand-receptor interactions
- LLM reasoning on perturbation cascades
### 2.3 Layer 4: Druggability
- Open Targets GraphQL + ClinVar SQLite
- DrugBank compound-target lookup
### 2.4 Layer 5: Narrative Synthesis
- Multi-agent peer-review: Genetic/Cellular/Network/Narrative/Evidence Reviewer
- Each agent interprets from their domain, then cross-validates
- Final output: structured report with evidence chain + confidence scores

## Key Decisions
- No GPU, no model training — pure agent + DB queries
- KGWAS KG is static snapshot, no maintenance
- AlphaGenome API is optional enhancement (KG query is primary path)
- Benchmark is gene-level (KGWAS is SNP-level, so we build our own)
- 5 specialized peer-review agents, 1 Worker (PhD student) supervising
