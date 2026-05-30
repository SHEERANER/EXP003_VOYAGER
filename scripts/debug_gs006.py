"""Debug GS006 achondroplasia/FGFR3."""
import sqlite3, json
conn = sqlite3.connect('/data/zhangshichen/jiuxing/research/experiments/EXP003_VOYAGER/data/kg.db')
conn.row_factory = sqlite3.Row
c = conn.cursor()

# What disease genes did we find?
print("=== FGFR* genes in KG ===")
for row in c.execute("SELECT gene_symbol FROM gene_nodes WHERE gene_symbol LIKE '%FGFR%'"):
    print(f"  {row['gene_symbol']}")

# What PPI neighbors does FGFR3 have? (should be many)
print("\n=== PPI neighbors of FGFR3 (sample 10) ===")
for row in c.execute("""
    SELECT g1.gene_symbol AS a, g2.gene_symbol AS b, e.method
    FROM gene_gene_edges e
    JOIN gene_nodes g1 ON e.gene_idx_a = g1.node_idx
    JOIN gene_nodes g2 ON e.gene_idx_b = g2.node_idx
    WHERE g1.gene_symbol = 'FGFR3' OR g2.gene_symbol = 'FGFR3'
    LIMIT 10
"""):
    neighbor = row['b'] if row['a'] == 'FGFR3' else row['a']
    print(f"  {neighbor} ({row['method']})")

# Check: does FGFR3 itself appear in disease_associated_genes?
print("\n=== FGFR3 in disease genes? ===")
# It gets score 5 from gene hint matching "FGFR"
# But there may be other FGFR* genes taking up slots
# Let's check what genes FGFR* PPI partners connect to
conn.close()

# Now run the actual pipeline for GS006
import sys
sys.path.insert(0, '/data/zhangshichen/jiuxing/research/experiments/EXP003_VOYAGER/scripts')
from layer1_variant_gene import Layer1VariantGeneAgent
agent = Layer1VariantGeneAgent()

print("\n=== Disease genes for achondroplasia ===")
dg = agent.disease_associated_genes("achondroplasia", limit=20)
for g in dg:
    print(f"  {g['gene_symbol']}: score={g['edge_count']}")

print("\n=== Full ranking for GS006 ===")
ranked = agent.rank_genes("rs121908548", "achondroplasia", top_k=15)
for r in ranked:
    print(f"  {r['rank']}: {r['gene']} score={r['score']:.1f} sources={r['sources']}")

agent.close()
