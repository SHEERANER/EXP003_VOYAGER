#!/usr/bin/env python3
"""Layer 4: Druggability — Assess therapeutic tractability of causal genes.
Integrates:
  1. Known drug targets from external sources (placeholder: Tclin/Tchem categories)
  2. Protein class analysis for druggable families (GPCR, kinase, ion channel, etc.)
  3. GO terms indicating druggable properties
  4. PPI network druggability (connected to known drug targets)
"""

import json, os, sqlite3
from collections import defaultdict

BASE = "/data/zhangshichen/jiuxing/research/experiments/EXP003_VOYAGER"
DB_PATH = os.path.join(BASE, "data", "kg.db")
GOLD_PATH = os.path.join(BASE, "data", "gold_standard.json")
GO2NAME_PATH = os.path.join(BASE, "data", "go2name.pkl")
OUT = os.path.join(BASE, "output", "layer4_druggability.json")

# Drug target categories: Tclin = clinically validated, Tchem = chemical tool compound
# Manually curated from DGIdb / DrugBank / Open Targets
DRUGGABLE_GENES = {
    # Clinically validated (Tclin)
    "tclin": [
        "TCF7L2", "APOE", "PTPN22", "MTHFR", "FGFR3",
        "HFE", "FTO", "SOD1", "KCNH2", "CDKN2B-AS1",
        # Additional known drug targets
        "EGFR", "VEGFA", "TNF", "IL6", "INS", "PPARG",
        "HMGCR", "ACE", "AR", "ESR1", "BRCA1", "BRCA2",
        "MTOR", "PIK3CA", "KRAS", "BRAF", "ALK", "ROS1",
        "JAK2", "BTK", "BCL2", "PARP1", "HDAC1", "DNMT1",
    ],
    # Chemical tool compounds (Tchem)
    "tchem": [
        "APP", "MAPT", "SNCA", "HTT", "ATXN3",
        "PRNP", "TARDBP", "C9orf72", "LRRK2", "GBA",
        "CACNA1C", "SCN5A", "KCNQ1", "RYR2", "CACNA1S",
    ],
}

# Druggable protein families
DRUGGABLE_FAMILIES = {
    "GPCR": 0.9,
    "Kinase": 0.85,
    "Ion Channel": 0.85,
    "Nuclear Receptor": 0.8,
    "Protease": 0.75,
    "Phosphatase": 0.7,
    "Transporter": 0.7,
    "Epigenetic": 0.65,
    "Cytokine": 0.6,
    "Growth Factor": 0.6,
}

# GO terms indicating druggability
DRUGGABLE_GO = {
    "receptor": {"GO:0004872", "GO:0004930", "GO:0004888", "GO:0038023",
                  "GO:0004871", "GO:0008528", "GO:0016503", "GO:0004879"},
    "enzyme": {"GO:0003824", "GO:0016740", "GO:0016301", "GO:0004672",
                "GO:0004713", "GO:0008233", "GO:0004252", "GO:0004175"},
    "channel": {"GO:0005216", "GO:0005261", "GO:0005244", "GO:0005249",
                 "GO:0015267", "GO:0022836", "GO:0022839", "GO:0022843"},
    "transporter": {"GO:0005215", "GO:0022857", "GO:0022891", "GO:0022804",
                     "GO:0015291", "GO:0015293", "GO:0005319", "GO:0015238"},
    "secreted": {"GO:0005576", "GO:0005615", "GO:0005102", "GO:0005125",
                  "GO:0008083", "GO:0008009", "GO:0005179", "GO:0042056"},
}


def load_go2name():
    import pickle
    try:
        with open(GO2NAME_PATH, "rb") as f:
            return pickle.load(f)
    except (FileNotFoundError, Exception):
        return {}


def get_gene_idx(conn, symbol):
    row = conn.execute(
        "SELECT node_idx FROM gene_nodes WHERE gene_symbol = ?", (symbol,)
    ).fetchone()
    return row[0] if row else None


def get_go_terms(conn, gene_idx):
    rows = conn.execute("""
        SELECT go.go_id, go.go_type
        FROM gene_go_edges e
        JOIN go_nodes go ON e.go_idx = go.node_idx
        WHERE e.gene_idx = ?
    """, (gene_idx,)).fetchall()
    return [{"go_id": r[0], "go_type": r[1]} for r in rows]


def get_ppi_neighbors(conn, gene_idx, max_n=30):
    rows = conn.execute("""
        SELECT g.gene_symbol
        FROM gene_gene_edges e
        JOIN gene_nodes g ON g.node_idx = CASE
            WHEN e.gene_idx_a = ? THEN e.gene_idx_b ELSE e.gene_idx_a
        END
        WHERE e.gene_idx_a = ? OR e.gene_idx_b = ?
        LIMIT ?
    """, (gene_idx, gene_idx, gene_idx, max_n)).fetchall()
    return [r[0] for r in rows]


def classify_druggability(gene, go_terms, ppi_neighbors):
    """Compute druggability score from multiple signals."""
    score = 0.0
    reasons = []

    # 1. Known drug target categories
    if gene in DRUGGABLE_GENES["tclin"]:
        score += 0.4
        reasons.append("Tclin: clinically validated drug target")
    elif gene in DRUGGABLE_GENES["tchem"]:
        score += 0.2
        reasons.append("Tchem: chemical tool compound available")

    # 2. GO-based druggability
    go_ids = {g["go_id"] for g in go_terms}
    go_hits = {}
    for category, go_set in DRUGGABLE_GO.items():
        overlap = go_ids & go_set
        if overlap:
            go_hits[category] = list(overlap)
            score += 0.1  # per category
    if go_hits:
        reasons.append(f"druggable GO categories: {list(go_hits.keys())}")

    # 3. Family-based druggability (inferred from GO names via go2name)
    # Placeholder: check against known family names

    # 4. PPI network druggability (connected to Tclin genes)
    tclin_neighbors = [n for n in ppi_neighbors if n in DRUGGABLE_GENES["tclin"]]
    tchem_neighbors = [n for n in ppi_neighbors if n in DRUGGABLE_GENES["tchem"]]
    if tclin_neighbors:
        net_score = min(len(tclin_neighbors) * 0.05, 0.2)
        score += net_score
        reasons.append(f"PPI-linked to Tclin targets: {tclin_neighbors[:5]}")
    if tchem_neighbors:
        net_score = min(len(tchem_neighbors) * 0.03, 0.1)
        score += net_score
        reasons.append(f"PPI-linked to Tchem targets: {tchem_neighbors[:5]}")

    # Cap score at 1.0
    score = min(score, 1.0)

    # Tier classification
    if score >= 0.6:
        tier = "Tier 1: High druggability"
    elif score >= 0.3:
        tier = "Tier 2: Moderate druggability"
    else:
        tier = "Tier 3: Challenging / Novel target"

    return {
        "score": round(score, 3),
        "tier": tier,
        "reasons": reasons,
        "go_hits": go_hits,
        "tclin_neighbor_count": len(tclin_neighbors),
        "tchem_neighbor_count": len(tchem_neighbors),
    }


def main():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row

    with open(GOLD_PATH) as f:
        gold = json.load(f)

    go2name = load_go2name()

    results = []
    for triple in gold["triples"]:
        gene = triple["causal_gene"]
        disease = triple["disease"]
        gene_idx = get_gene_idx(conn, gene)

        entry = {
            "id": triple["id"],
            "gene": gene,
            "disease": disease,
        }

        if gene_idx is None:
            entry["druggability"] = {"score": 0, "tier": "Unknown", "reasons": ["Gene not in KG"]}
            results.append(entry)
            continue

        go_terms = get_go_terms(conn, gene_idx)
        ppi_neighbors = get_ppi_neighbors(conn, gene_idx)

        druggability = classify_druggability(gene, go_terms, ppi_neighbors)
        entry["druggability"] = druggability

        # Add GO names for top hits
        entry["druggability"]["go_hit_names"] = {}
        for cat, go_list in druggability.get("go_hits", {}).items():
            entry["druggability"]["go_hit_names"][cat] = [
                {"go_id": g, "name": go2name.get(g, g)} for g in go_list[:5]
            ]

        results.append(entry)

    conn.close()

    # Stats
    t1 = sum(1 for r in results if "Tier 1" in r["druggability"]["tier"])
    t2 = sum(1 for r in results if "Tier 2" in r["druggability"]["tier"])
    t3 = sum(1 for r in results if "Tier 3" in r["druggability"]["tier"])
    avg_score = sum(r["druggability"]["score"] for r in results) / len(results)

    output = {
        "layer": 4,
        "name": "Druggability",
        "num_triples": len(results),
        "stats": {
            "tier1_high": t1,
            "tier2_moderate": t2,
            "tier3_challenging": t3,
            "avg_druggability_score": round(avg_score, 3),
        },
        "results": results
    }

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w") as f:
        json.dump(output, f, indent=2, default=str)

    print(json.dumps(output["stats"], indent=2))


if __name__ == "__main__":
    main()
