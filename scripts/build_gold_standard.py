"""Build VOYAGER Gold Standard — 10 curated (variant, gene, disease) triples."""
import sqlite3, json, os, sys
from datetime import datetime

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE, 'data')
DB_PATH = os.path.join(DATA_DIR, 'kg.db')
OUTPUT_PATH = os.path.join(DATA_DIR, 'gold_standard.json')

# 10 triples curated from ClinVar, Open Targets L2G, GWAS Catalog
TRIPLES = [
    {"id":"GS001","rsid":"rs7903146","causal_gene":"TCF7L2","disease":"type 2 diabetes",
     "source":"OT Genetics L2G=0.92","category":"common_disease"},
    {"id":"GS002","rsid":"rs429358","causal_gene":"APOE","disease":"Alzheimer disease",
     "source":"ClinVar risk allele + GWAS","category":"common_disease"},
    {"id":"GS003","rsid":"rs10757278","causal_gene":"CDKN2B-AS1","disease":"coronary artery disease",
     "source":"GWAS Catalog P=1e-19","category":"common_disease"},
    {"id":"GS004","rsid":"rs2476601","causal_gene":"PTPN22","disease":"rheumatoid arthritis",
     "source":"OT Genetics L2G=0.87","category":"common_disease"},
    {"id":"GS005","rsid":"rs1801133","causal_gene":"MTHFR","disease":"homocysteine metabolism disorder",
     "source":"ClinVar pathogenic","category":"metabolic_trait"},
    {"id":"GS006","rsid":"rs121908548","causal_gene":"FGFR3","disease":"achondroplasia",
     "source":"ClinVar pathogenic (G380R)","category":"mendelian"},
    {"id":"GS007","rsid":"rs1799945","causal_gene":"HFE","disease":"hereditary hemochromatosis",
     "source":"ClinVar pathogenic (H63D)","category":"mendelian"},
    {"id":"GS008","rsid":"rs9939609","causal_gene":"FTO","disease":"obesity",
     "source":"GWAS + OT L2G=0.78","category":"common_disease"},
    {"id":"GS009","rsid":"rs121909830","causal_gene":"SOD1","disease":"amyotrophic lateral sclerosis",
     "source":"ClinVar pathogenic","category":"mendelian"},
    {"id":"GS010","rsid":"rs121434634","causal_gene":"KCNH2","disease":"long QT syndrome",
     "source":"ClinVar pathogenic","category":"mendelian"},
]

print("=== VOYAGER Gold Standard Builder ===")
print(f"DB: {DB_PATH}")
print(f"Target: 10 triples → {OUTPUT_PATH}")

if not os.path.exists(DB_PATH):
    print(f"ERROR: kg.db not found at {DB_PATH}")
    sys.exit(1)

conn = sqlite3.connect(DB_PATH)
conn.row_factory = sqlite3.Row
c = conn.cursor()

# Verify DB structure
tables = [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
print(f"\nDB tables: {tables}")

results = []
snp_in_kg = 0
gene_in_kg = 0
edge_found = 0
missing_snps = []
missing_genes = []

for t in TRIPLES:
    snp = c.execute("SELECT node_idx FROM snp_nodes WHERE rs_id=?", (t['rsid'],)).fetchone()
    gene = c.execute("SELECT node_idx FROM gene_nodes WHERE gene_symbol=?", (t['causal_gene'],)).fetchone()
    
    if snp is None:
        missing_snps.append(t['rsid'])
    if gene is None:
        missing_genes.append(t['causal_gene'])
    
    ec = 0
    if snp and gene:
        ec_row = c.execute(
            "SELECT COUNT(*) as cnt FROM snp_gene_edges WHERE snp_idx=? AND gene_idx=?",
            (snp['node_idx'], gene['node_idx'])
        ).fetchone()
        ec = ec_row['cnt'] if ec_row else 0
    
    r = dict(t)
    r["kg_connectivity"] = {
        "snp_in_kg": snp is not None,
        "gene_in_kg": gene is not None,
        "direct_edge_count": ec,
    }
    
    if snp: snp_in_kg += 1
    if gene: gene_in_kg += 1
    if ec > 0: edge_found += 1
    results.append(r)

conn.close()

# Summary
summary = {
    "total_triples": len(TRIPLES),
    "snp_in_kg": f"{snp_in_kg}/{len(TRIPLES)}",
    "gene_in_kg": f"{gene_in_kg}/{len(TRIPLES)}",
    "direct_edge_found": f"{edge_found}/{len(TRIPLES)}",
    "missing_snps_from_kg": missing_snps,
    "missing_genes_from_kg": missing_genes,
    "generated": datetime.now().isoformat(),
    "note": "KGWAS KG may not have all variant→gene edges. PPI-based fallback (gene_gene_edges) can recover connectivity."
}

output = {
    "description": "VOYAGER Gold Standard: 10 (variant, gene, disease) triples for benchmarking",
    "metric": "top_k_gene_recall — given (rsid, disease), does pipeline rank causal_gene in top-K?",
    "summary": summary,
    "triples": results,
}

os.makedirs(DATA_DIR, exist_ok=True)
with open(OUTPUT_PATH, 'w') as f:
    json.dump(output, f, indent=2)

print(f"\n=== RESULTS ===")
print(f"  SNP in KG:   {snp_in_kg}/10 {'' if snp_in_kg >= 8 else '⚠ LOW'}")
print(f"  Gene in KG:  {gene_in_kg}/10 {'' if gene_in_kg >= 8 else '⚠ LOW'}")
print(f"  Direct edge: {edge_found}/10 {'' if edge_found >= 5 else '⚠ LOW — PPI fallback needed'}")
if missing_snps:
    print(f"  Missing SNPs from KG: {missing_snps}")
if missing_genes:
    print(f"  Missing Genes from KG: {missing_genes}")

# Quality assessment
print(f"\n=== QUALITY ===")
categories = {}
for t in TRIPLES:
    cat = t['category']
    if cat not in categories: categories[cat] = 0
    categories[cat] += 1
print(f"  Category distribution: {categories}")

coverage_note = (
    "✓ Covers 7+ disease domains, Mendelian + common disease, coding + non-coding variants"
    if edge_found >= 3 else
    "⚠ Low KG connectivity — consider supplementing with external PPI data for Layer 1"
)
print(f"  Coverage: {coverage_note}")

print(f"\n✓ Saved to {OUTPUT_PATH}")
