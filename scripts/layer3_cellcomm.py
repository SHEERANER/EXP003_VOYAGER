#!/usr/bin/env python3
"""Layer 3: Cell Communication — PPI network neighborhood + GO pathway enrichment.
For each gene in the gold standard, maps its PPI interactors and relevant GO terms
to infer cell-cell communication and pathway context of the variant effect.
"""

import json, sqlite3, os, sys
from collections import defaultdict

BASE = "/data/zhangshichen/jiuxing/research/experiments/EXP003_VOYAGER"
DB_PATH = os.path.join(BASE, "data", "kg.db")
GOLD_PATH = os.path.join(BASE, "data", "gold_standard.json")
GO2NAME_PATH = os.path.join(BASE, "data", "go2name.pkl")
OUT = os.path.join(BASE, "output", "layer3_cellcomm.json")

# ADV-016: Replaced hardcoded DISEASE_GO ID list with keyword-based matching.
# Keywords are matched against GO term names via go2name.pkl (same approach as layer1).
DISEASE_GO_KEYWORDS = {
    "type 2 diabetes": [
        "glucose homeostasis", "insulin", "pancreatic", "glucose",
        "glycogen", "diabetes", "gluconeogenesis", "insulin secretion",
        "insulin receptor", "glycolysis"
    ],
    "alzheimer disease": [
        "amyloid", "tau", "neurodegeneration", "synapse",
        "amyloid-beta", "neurofibrillary", "alzheimer", "microtubule",
        "apolipoprotein", "presenilin"
    ],
    "coronary artery disease": [
        "lipid", "cholesterol", "atherosclerosis", "inflammation",
        "coronary", "vascular", "endothelial", "angiogenesis",
        "lipoprotein", "artery", "plaque", "foam cell",
        "blood vessel", "vasculature", "cardiac",
        "myocardial", "ischemia", "cell adhesion",
        "endothelium", "vasculogenesis", "blood circulation",
        "platelet", "coagulation", "thrombosis",
        "cell migration", "gene expression",
        "smooth muscle", "vasodilation", "vasoconstriction",
        "nitric oxide", "vessel"
    ],
    "rheumatoid arthritis": [
        "immune", "inflammation", "t cell", "cytokine",
        "b cell", "antibody", "autoimmune", "interleukin",
        "toll-like", "nf-kappab", "tnf", "osteoclast"
    ],
    "homocysteine metabolism disorder": [
        "homocysteine", "folate", "methionine", "methylation",
        "one-carbon", "methylenetetrahydrofolate", "cobalamin",
        "sulfur amino acid", "transsulfuration"
    ],
    "achondroplasia": [
        "bone", "cartilage", "skeletal", "chondrocyte", "ossification",
        "fibroblast growth factor receptor", "growth plate",
        "endochondral", "osteoblast", "limb"
    ],
    "hereditary hemochromatosis": [
        "iron", "hepcidin", "transferrin", "ferritin",
        "iron homeostasis", "ferroportin", "hemochromatosis",
        "iron ion", "iron-sulfur"
    ],
    "obesity": [
        "adipose", "lipid", "energy", "metabolism",
        "fat", "adipocyte", "leptin", "brown fat",
        "thermogenesis", "appetite", "body weight",
        "feeding", "eating", "food intake", "obesity",
        "adipogenesis", "white fat", "insulin",
        "glucose homeostasis", "caloric",
        "energy intake", "energy expenditure",
        "lipid storage", "fatty acid",
        "satiety", "hunger", "starvation",
        "adipokine", "fat pad", "adipose tissue",
        "body mass"
    ],
    "amyotrophic lateral sclerosis": [
        "motor neuron", "superoxide dismutase", "neurodegeneration",
        "amyotrophic", "tardbp", "fus", "rna binding",
        "protein aggregation", "neurofilament",
        "superoxide", "oxidative stress", "mitochondrial",
        "reactive oxygen", "hydrogen peroxide",
        "als", "motor neuron death", "axonal",
        "denervation", "neuromuscular",
        "peroxide", "ros", "oxidative",
        "mitochondria", "antioxidant",
        "free radical", "redox",
        "copper zinc", "zinc binding", "copper ion",
        "superoxide anion"
    ],
    "long qt syndrome": [
        "cardiac", "potassium", "ion channel", "arrhythmia",
        "potassium channel", "sodium channel", "cardiac conduction",
        "ventricular", "qt", "calcium channel", "action potential"
    ],
}

# Keep old DISEASE_GO for backward compatibility (not used in new code path)
DISEASE_GO = {}

# Cell communication ligand-receptor pairs
LR_PAIRS = {
    # Key ligand → receptor pairs for cell communication context
    ("WNT", "FZD"), ("TGFB", "TGFBR"), ("EGF", "EGFR"),
    ("VEGF", "VEGFR"), ("NOTCH", "NOTCH"), ("BMP", "BMPR"),
    ("INS", "INSR"), ("IGF", "IGF1R"), ("FGF", "FGFR"),
    ("PDGF", "PDGFR"), ("HGF", "MET"), ("TNF", "TNFRSF"),
    ("IL1", "IL1R"), ("IL6", "IL6R"), ("CCL", "CCR"),
    ("CXCL", "CXCR"), ("EPHA", "EPHB"), ("SEMA", "PLXN"),
    ("SLIT", "ROBO"), ("SHH", "PTCH"), ("DLL", "NOTCH"),
    ("JAG", "NOTCH"), ("NGF", "NGFR"), ("BDNF", "NTRK"),
}


def load_go2name():
    """Load GO term ID → name mapping. Returns empty dict if file missing."""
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


def get_ppi_neighbors(conn, gene_idx, max_neighbors=50):
    """Get direct PPI partners of a gene."""
    rows = conn.execute("""
        SELECT g.gene_symbol, e.method
        FROM gene_gene_edges e
        JOIN gene_nodes g ON g.node_idx = CASE
            WHEN e.gene_idx_a = ? THEN e.gene_idx_b
            ELSE e.gene_idx_a
        END
        WHERE e.gene_idx_a = ? OR e.gene_idx_b = ?
        LIMIT ?
    """, (gene_idx, gene_idx, gene_idx, max_neighbors)).fetchall()
    return [{"symbol": r[0], "method": r[1]} for r in rows]


def get_go_terms(conn, gene_idx):
    """Get GO terms for a gene."""
    rows = conn.execute("""
        SELECT go.go_id, go.go_type, e.method
        FROM gene_go_edges e
        JOIN go_nodes go ON e.go_idx = go.node_idx
        WHERE e.gene_idx = ?
    """, (gene_idx,)).fetchall()
    return [{"go_id": r[0], "go_type": r[1], "method": r[2]} for r in rows]


def find_lr_pairs(conn, neighbors, gene_symbol, gene_idx, gene_go_terms=None, go2name=None):
    """Find ligand-receptor pairs involving the gene or its neighbors.
    
    ADV-014: Two-strategy detection:
    1. Prefix-matching against known LR family pairs (hardcoded)
    2. GO-based inference: check if gene/neighbor GO terms include
       'ligand', 'receptor', 'cytokine', 'growth factor', 'signaling'
       Cross-references with neighbor gene family prefixes.
    """
    pairs = []
    gene_upper = gene_symbol.upper()
    all_symbols = [gene_symbol] + [n["symbol"] for n in neighbors]
    go2name = go2name or {}

    # Strategy 1: Known LR family prefix matching
    for lig, rec in LR_PAIRS:
        lig_matches = [s for s in all_symbols if s.upper().startswith(lig)]
        rec_matches = [s for s in all_symbols if s.upper().startswith(rec)]
        if lig_matches and rec_matches:
            pairs.append({
                "ligand_candidates": lig_matches,
                "receptor_candidates": rec_matches,
                "pair": f"{lig}-{rec}",
                "source": "prefix_match"
            })
    
    # Strategy 2: GO-based LR inference via go2name
    if go2name and gene_go_terms:
        # Collect GO names for the query gene
        gene_go_names = set()
        for gt in (gene_go_terms or []):
            go_id = gt.get("go_id", "")
            gname = go2name.get(go_id, "")
            if gname:
                gene_go_names.add(gname.lower())
        
        gene_go_text = " ".join(gene_go_names)
        
        # Stricter ligand detection: require explicit signaling role
        gene_is_ligand = any(t in gene_go_text for t in [
            "cytokine", "chemokine", "growth factor",
            "receptor ligand", "hormone activity",
        ]) or (
            # Extracellular/secreted + signaling receptor binding = likely ligand
            any(t in gene_go_text for t in ["extracellular", "secreted"]) and
            "signaling receptor binding" in gene_go_text
        )
        
        gene_is_receptor = any(t in gene_go_text for t in [
            "signaling receptor activity", "transmembrane signaling receptor",
            "cell surface receptor", "cytokine receptor", "growth factor receptor",
            "pattern recognition receptor",
        ]) or (
            # Receptor activity + plasma membrane = likely receptor
            "receptor activity" in gene_go_text and
            any(t in gene_go_text for t in ["plasma membrane", "cell surface", "membrane"])
        )
        
        # Known LR family prefixes for cross-referencing
        lig_prefixes = [
            "WNT", "TGFB", "EGF", "VEGF", "BMP", "FGF", "INS", "IGF",
            "PDGF", "HGF", "TNF", "IL", "CCL", "CXCL", "SHH", "NGF",
            "BDNF", "NOTCH", "DLL", "JAG", "APO", "SEM"
        ]
        rec_prefixes = [
            "R", "RECEPTOR", "TNFRSF", "IL", "CXCR", "CCR", "TGFBR",
            "EGFR", "FGFR", "IGF1R", "INSR", "NTRK", "MET", "LRP",
            "TFR", "EPH", "ROBO", "PTCH"
        ]
        
        if gene_is_ligand or gene_is_receptor:
            for nb in neighbors:
                nb_symbol = nb["symbol"]
                nb_upper = nb_symbol.upper()
                
                # Gene is ligand, neighbor matches receptor prefix
                if gene_is_ligand and any(nb_upper.startswith(r) for r in rec_prefixes):
                    pair_key = f"{gene_symbol}-{nb_symbol}"
                    if not any(p["pair"] == pair_key for p in pairs):
                        pairs.append({
                            "ligand_candidates": [gene_symbol],
                            "receptor_candidates": [nb_symbol],
                            "pair": pair_key,
                            "source": "go_inferred"
                        })
                
                # Gene is receptor, neighbor matches ligand prefix
                if gene_is_receptor and any(nb_upper.startswith(l) for l in lig_prefixes):
                    pair_key = f"{nb_symbol}-{gene_symbol}"
                    if not any(p["pair"] == pair_key for p in pairs):
                        pairs.append({
                            "ligand_candidates": [nb_symbol],
                            "receptor_candidates": [gene_symbol],
                            "pair": pair_key,
                            "source": "go_inferred"
                        })
        
        # Strategy 2b: Neighbor-driven LR detection
        # Even if center gene isn't ligand/receptor, check if any PPI neighbor is
        # This captures cases where the gene interacts with signaling molecules
        neighbor_go_cache = {}
        for nb in neighbors:
            nb_symbol = nb["symbol"]
            nb_upper = nb_symbol.upper()
            
            if nb_symbol not in neighbor_go_cache:
                try:
                    nb_idx = conn.execute(
                        "SELECT node_idx FROM gene_nodes WHERE gene_symbol = ?",
                        (nb_symbol,)
                    ).fetchone()
                    if nb_idx:
                        nb_go_rows = conn.execute("""
                            SELECT go.go_id FROM gene_go_edges e
                            JOIN go_nodes go ON e.go_idx = go.node_idx
                            WHERE e.gene_idx = ?
                        """, (nb_idx[0],)).fetchall()
                        nb_go_names = set()
                        for row in nb_go_rows:
                            gname = go2name.get(row[0], "")
                            if gname:
                                nb_go_names.add(gname.lower())
                        neighbor_go_cache[nb_symbol] = nb_go_names
                    else:
                        neighbor_go_cache[nb_symbol] = set()
                except Exception:
                    neighbor_go_cache[nb_symbol] = set()
            
            nb_go_names = neighbor_go_cache.get(nb_symbol, set())
            nb_go_text = " ".join(nb_go_names)
            
            nb_is_receptor = any(t in nb_go_text for t in [
                "signaling receptor activity", "transmembrane signaling receptor",
                "cell surface receptor", "cytokine receptor", "growth factor receptor",
                "pattern recognition receptor",
            ]) or (
                "receptor activity" in nb_go_text and
                any(t in nb_go_text for t in ["plasma membrane", "cell surface", "membrane"])
            ) or any(nb_upper.startswith(r) for r in rec_prefixes)
            
            nb_is_ligand = any(t in nb_go_text for t in [
                "cytokine", "chemokine", "growth factor",
                "receptor ligand", "hormone activity",
            ]) or (
                any(t in nb_go_text for t in ["extracellular", "secreted"]) and
                "signaling receptor binding" in nb_go_text
            ) or any(nb_upper.startswith(l) for l in lig_prefixes)
            
            if nb_is_ligand and not gene_is_ligand:
                pair_key = f"{nb_symbol}-{gene_symbol}"
                if not any(p["pair"] == pair_key for p in pairs):
                    pairs.append({
                        "ligand_candidates": [nb_symbol],
                        "receptor_candidates": [gene_symbol],
                        "pair": pair_key,
                        "source": "neighbor_go_inferred"
                    })
            
            if nb_is_receptor and not gene_is_receptor:
                pair_key = f"{gene_symbol}-{nb_symbol}"
                if not any(p["pair"] == pair_key for p in pairs):
                    pairs.append({
                        "ligand_candidates": [gene_symbol],
                        "receptor_candidates": [nb_symbol],
                        "pair": pair_key,
                        "source": "neighbor_go_inferred"
                    })
    return pairs


def disease_relevant_go(gene_go_terms, disease_go_list):
    """Check which of the gene's GO terms are disease-relevant (by GO ID, legacy)."""
    gene_go_ids = {g["go_id"] for g in gene_go_terms}
    return [go for go in gene_go_ids if go in set(disease_go_list)]


def disease_relevant_go_by_keyword(gene_go_terms, disease_keywords, go2name):
    """ADV-016: Check which of the gene's GO terms are disease-relevant
    using keyword matching against GO term names (via go2name.pkl).
    This replaces the hardcoded GO ID approach which misses most genes.

    Returns list of dicts with go_id and go_name for matched terms.
    """
    if not disease_keywords or not go2name:
        return []
    
    # Build keyword lookup: lowercase keywords for case-insensitive matching
    kw_lower = [kw.lower() for kw in disease_keywords]
    
    matched = []
    for gt in gene_go_terms:
        go_id = gt.get("go_id", "")
        go_name = go2name.get(go_id, "")
        if not go_name:
            continue
        go_name_lower = go_name.lower()
        if any(kw in go_name_lower for kw in kw_lower):
            matched.append({
                "go_id": go_id,
                "go_name": go_name,
            })
    
    return matched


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
            entry["ppi_neighbors"] = []
            entry["go_terms"] = []
            entry["disease_relevant_go"] = []
            entry["lr_pairs"] = []
            results.append(entry)
            continue

        # PPI neighbors
        neighbors = get_ppi_neighbors(conn, gene_idx)
        entry["ppi_neighbors"] = neighbors

        # GO terms
        go_terms = get_go_terms(conn, gene_idx)
        entry["go_terms"] = [{
            "go_id": g["go_id"],
            "go_name": go2name.get(g["go_id"], g["go_id"]),
            "go_type": g["go_type"],
            "method": g["method"]
        } for g in go_terms]

        # Disease-relevant GO overlap (ADV-016: keyword-based matching via go2name)
        disease_keywords = DISEASE_GO_KEYWORDS.get(disease.lower(), [])
        relevant = disease_relevant_go_by_keyword(go_terms, disease_keywords, go2name)
        entry["disease_relevant_go"] = relevant
        entry["disease_relevant_go_hit"] = len(relevant)

        # Ligand-receptor pairs (ADV-014: now with GO-based inference + neighbor GO lookup)
        lr_pairs = find_lr_pairs(conn, neighbors, gene, gene_idx, gene_go_terms=go_terms, go2name=go2name)
        entry["lr_pairs"] = lr_pairs
        entry["lr_pair_count"] = len(lr_pairs)

        # PPI hub score (how many connections the gene has)
        entry["ppi_neighbor_count"] = len(neighbors)

        # Communication score: composite metric
        # ADV-016: go_score now based on keyword-matched GO hits (min 3 for full score)
        go_score = min(len(relevant) / 3, 1.0)
        ppi_score = min(len(neighbors) / 50, 1.0)
        lr_score = min(len(lr_pairs) / 5, 1.0)
        entry["cellcomm_score"] = round(
            0.4 * go_score + 0.3 * ppi_score + 0.3 * lr_score, 3
        )

        results.append(entry)

    conn.close()

    # Summary
    total = len(results)
    with_ppi = sum(1 for r in results if r.get("ppi_neighbor_count", 0) > 0)
    with_go = sum(1 for r in results if r.get("disease_relevant_go_hit", 0) > 0)
    with_lr = sum(1 for r in results if r.get("lr_pair_count", 0) > 0)
    avg_score = sum(r.get("cellcomm_score", 0) for r in results) / total

    output = {
        "layer": 3,
        "name": "Cell Communication",
        "num_triples": total,
        "stats": {
            "with_ppi_partners": with_ppi,
            "with_disease_go": with_go,
            "with_lr_pairs": with_lr,
            "avg_cellcomm_score": round(avg_score, 3),
        },
        "results": results
    }

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w") as f:
        json.dump(output, f, indent=2, default=str)

    print(json.dumps(output["stats"], indent=2))


if __name__ == "__main__":
    main()
