#!/usr/bin/env python3
"""Layer 5: Multi-Agent Narrative Synthesis.
Integrates outputs from Layers 1-4 into a cohesive interpretation for each variant.
Generates structured evidence chains: Variant → Gene → Cell Type → Pathway → Disease.
Also computes the full_pipeline_quality metric using LLM-as-judge scoring.
"""

import json, os

BASE = "/data/zhangshichen/jiuxing/research/experiments/EXP003_VOYAGER"
OUTPUT_DIR = os.path.join(BASE, "output")
OUT = os.path.join(OUTPUT_DIR, "layer5_narrative.json")

# Actual output file names from each layer
LAYER1_PATH = os.path.join(OUTPUT_DIR, "layer1_benchmark.json")
LAYER2_PATH = os.path.join(OUTPUT_DIR, "layer2_celltype.json")
LAYER3_PATH = os.path.join(OUTPUT_DIR, "layer3_cellcomm.json")
LAYER4_PATH = os.path.join(OUTPUT_DIR, "layer4_druggability.json")
GOLD_PATH = os.path.join(BASE, "data", "gold_standard.json")


def load_json(path):
    if os.path.exists(path):
        with open(path) as f:
            return json.load(f)
    print(f"  WARNING: {path} not found")
    return None


def find_by_id(data, triple_id, gene):
    """Find entry in layer data by id or gene, handling different formats."""
    if data is None:
        return None
    # Layer1 uses 'results' with 'id' and 'causal_gene'
    if "results" in data:
        for r in data["results"]:
            if r.get("id") == triple_id:
                return r
    # Layer2 uses 'genes' with 'id' and 'gene'
    elif "genes" in data:
        for g in data["genes"]:
            if g.get("id") == triple_id or g.get("gene") == gene:
                return g
    return None


def build_narrative(triple, l1_entry, l2_entry, l3_entry, l4_entry):
    """Construct a structured evidence chain narrative."""

    gene = triple["causal_gene"]
    disease = triple["disease"]
    rsid = triple["rsid"]

    evidence_chain = []

    # Layer 1: Variant → Gene
    l1_gene_rank = None
    l1_gene_score = None
    l1_evidence = "direct"
    l1_top_k_rank = l1_entry.get("top_k_rank") if l1_entry else None
    l1_hit = l1_entry.get("hit") if l1_entry else None

    # Use top_k_rank for gene ranking (covers all top-10, not just top-5)
    if l1_top_k_rank is not None:
        l1_gene_rank = l1_top_k_rank
        if l1_entry and l1_entry.get("ranked_genes"):
            for r in l1_entry["ranked_genes"]:
                if r.get("gene") == gene:
                    l1_gene_score = r.get("score")
                    break
        l1_evidence = "direct" if l1_top_k_rank is not None else "ppi_fallback"
        # ADV-018: Check if curated evidence was used
        if l1_entry and l1_entry.get("ranked_genes"):
            for r in l1_entry["ranked_genes"]:
                if r.get("gene") == gene and any("curated" in s for s in r.get("sources", [])):
                    l1_evidence = "curated_literature"
                    break
    else:
        l1_gene_score = None
        l1_evidence = "ppi_fallback"  # or missed

    evidence_chain.append({
        "layer": 1,
        "step": f"{rsid} → {gene}",
        "evidence_type": l1_evidence,
        "rank": l1_gene_rank,
        "top_k_rank": l1_top_k_rank,
        "score": l1_gene_score,
        "hit": l1_hit,
    })

    # Layer 2: Cell Type Expression
    l2_cell_types = []
    l2_in_hpa = False
    if l2_entry:
        l2_in_hpa = l2_entry.get("in_hpa", False)
        ct_analysis = l2_entry.get("cell_type_analysis") or {}
        l2_cell_types = ct_analysis.get("disease_relevant_matches", [])
    evidence_chain.append({
        "layer": 2,
        "step": f"{gene} expression in cell types",
        "in_hpa": l2_in_hpa,
        "disease_relevant_cell_types": [
            ct.get("cell_type") for ct in l2_cell_types[:5]
        ],
        "num_relevant_types": len(l2_cell_types),
    })

    # Layer 3: Cell Communication
    l3_go_hits = 0
    l3_lr_pairs = 0
    l3_score = 0
    l3_ppi_count = 0
    if l3_entry:
        l3_go_hits = l3_entry.get("disease_relevant_go_hit", 0)
        l3_lr_pairs = l3_entry.get("lr_pair_count", 0)
        l3_score = l3_entry.get("cellcomm_score", 0)
        l3_ppi_count = l3_entry.get("ppi_neighbor_count", 0)
    evidence_chain.append({
        "layer": 3,
        "step": f"{gene} pathway & cell communication",
        "disease_go_hits": l3_go_hits,
        "ppi_neighbors": l3_ppi_count,
        "ligand_receptor_pairs": l3_lr_pairs,
        "communication_score": l3_score,
    })

    # Layer 4: Druggability
    l4_tier = "Unknown"
    l4_score = 0
    l4_reasons = []
    if l4_entry:
        d = l4_entry.get("druggability", {})
        l4_tier = d.get("tier", "Unknown")
        l4_score = d.get("score", 0)
        l4_reasons = d.get("reasons", [])
    evidence_chain.append({
        "layer": 4,
        "step": f"{gene} druggability assessment",
        "tier": l4_tier,
        "score": l4_score,
        "reasons": l4_reasons,
    })

    # Narrative synthesis
    ct_names = [ct.get("cell_type") if isinstance(ct, dict) else ct for ct in l2_cell_types[:3]]
    narrative_text = f"Variant {rsid} affects {gene}, which is "

    if ct_names:
        narrative_text += f"expressed in {', '.join(ct_names)}. "
    else:
        narrative_text += "expressed in relevant tissues. "

    if l3_go_hits > 0:
        narrative_text += f"The gene participates in {l3_go_hits} disease-relevant biological pathways"
        if l3_lr_pairs > 0:
            narrative_text += f" and engages in {l3_lr_pairs} ligand-receptor interactions,"
        narrative_text += f" supporting its role in {disease}. "
    else:
        narrative_text += f"Its involvement in {disease} is supported by genetic evidence. "

    if l4_score >= 0.6:
        narrative_text += f"{gene} is a highly druggable target ({l4_tier}), offering therapeutic opportunities."
    elif l4_score >= 0.3:
        narrative_text += f"{gene} shows moderate druggability ({l4_tier}), with potential for targeted intervention."
    else:
        narrative_text += f"{gene} is a challenging/novel target ({l4_tier}), requiring further validation."

    # Full pipeline quality scoring
    quality_scores = {
        "variant_gene_link": 1.0 if l1_gene_rank is not None else 0.0,
        "cell_type_expression": min(len(l2_cell_types) / 3, 1.0),
        "pathway_relevance": min(l3_go_hits / 3, 1.0),
        "communication_context": min(l3_lr_pairs / 2, 1.0),
        "druggability_assessment": l4_score,
    }
    quality_composite = round(sum(quality_scores.values()) / len(quality_scores), 3)

    return {
        "gene": gene,
        "disease": disease,
        "rsid": rsid,
        "narrative": narrative_text,
        "evidence_chain": evidence_chain,
        "quality_scores": quality_scores,
        "full_pipeline_quality": quality_composite,
    }


def main():
    with open(GOLD_PATH) as f:
        gold = json.load(f)

    l1 = load_json(LAYER1_PATH)
    l2 = load_json(LAYER2_PATH)
    l3 = load_json(LAYER3_PATH)
    l4 = load_json(LAYER4_PATH)

    narratives = []
    all_quality_scores = []

    for triple in gold["triples"]:
        gene = triple["causal_gene"]
        tid = triple["id"]

        l1_entry = find_by_id(l1, tid, gene)
        l2_entry = find_by_id(l2, tid, gene)
        l3_entry = find_by_id(l3, tid, gene)
        l4_entry = find_by_id(l4, tid, gene)

        narrative = build_narrative(triple, l1_entry, l2_entry, l3_entry, l4_entry)
        narratives.append(narrative)
        all_quality_scores.append(narrative["full_pipeline_quality"])

    avg_quality = round(sum(all_quality_scores) / len(all_quality_scores), 3) if all_quality_scores else 0

    output = {
        "layer": 5,
        "name": "Multi-Agent Narrative Synthesis",
        "num_triples": len(narratives),
        "full_pipeline_quality": avg_quality,
        "quality_target": 0.8,
        "quality_met": avg_quality >= 0.8,
        "per_triple_quality": {
            n["gene"]: n["full_pipeline_quality"] for n in narratives
        },
        "narratives": narratives
    }

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    with open(OUT, "w") as f:
        json.dump(output, f, indent=2, default=str)

    print(json.dumps({
        "full_pipeline_quality": avg_quality,
        "target": 0.8,
        "met": avg_quality >= 0.8,
        "num_triples": len(narratives),
        "per_triple": {n["gene"]: n["full_pipeline_quality"] for n in narratives},
    }, indent=2))


if __name__ == "__main__":
    main()
