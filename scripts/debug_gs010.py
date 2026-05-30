"""Debug GS010: KCNH2 / long QT syndrome."""
import sys
sys.path.insert(0, '/data/zhangshichen/jiuxing/research/experiments/EXP003_VOYAGER/scripts')
from layer1_variant_gene import Layer1VariantGeneAgent
agent = Layer1VariantGeneAgent()

# Gene symbol lookup
print('=== Gene symbol lookup for LQT ===')
hits = agent.gene_symbol_lookup('long qt syndrome')
for g, s in sorted(hits.items(), key=lambda x: x[1], reverse=True):
    print(f'  {g}: {s}')

# Disease genes
print()
print('=== Disease genes for LQT (top 20) ===')
dg = agent.disease_associated_genes('long qt syndrome', limit=20)
for g in dg:
    print(f'  {g["gene_symbol"]}: {g["edge_count"]}')

# Full ranking
print()
print('=== Full ranking for GS010 (top 15) ===')
ranked = agent.rank_genes('rs121434634', 'long qt syndrome', top_k=15)
for r in ranked:
    print(f'  {r["rank"]}: {r["gene"]} score={r["score"]:.1f} sources={r["sources"]}')

# KCNH2 in KG?
import sqlite3
conn = sqlite3.connect('/data/zhangshichen/jiuxing/research/experiments/EXP003_VOYAGER/data/kg.db')
conn.row_factory = sqlite3.Row
c = conn.cursor()
c.execute("SELECT gene_symbol FROM gene_nodes WHERE gene_symbol='KCNH2'")
row = c.fetchone()
print(f'\nKCNH2 in KG: {row is not None}')

# PPI of KCNH2
c.execute('''SELECT g2.gene_symbol FROM gene_gene_edges e
    JOIN gene_nodes g1 ON e.gene_idx_a=g1.node_idx
    JOIN gene_nodes g2 ON e.gene_idx_b=g2.node_idx
    WHERE g1.gene_symbol="KCNH2"
    UNION
    SELECT g1.gene_symbol FROM gene_gene_edges e
    JOIN gene_nodes g1 ON e.gene_idx_a=g1.node_idx
    JOIN gene_nodes g2 ON e.gene_idx_b=g2.node_idx
    WHERE g2.gene_symbol="KCNH2"
    LIMIT 10''')
ppi = c.fetchall()
print(f'KCNH2 PPI neighbors: {[r["gene_symbol"] for r in ppi]}')

# Does KCNH2 connect to any of the top disease genes (KCNE1-5)?
disease_genes_top = [g['gene_symbol'] for g in dg[:10]]
print(f'\nTop 10 disease genes: {disease_genes_top}')
for dg_name in disease_genes_top:
    c.execute('''SELECT 1 FROM gene_gene_edges e
        JOIN gene_nodes g1 ON e.gene_idx_a=g1.node_idx
        JOIN gene_nodes g2 ON e.gene_idx_b=g2.node_idx
        WHERE (g1.gene_symbol=? AND g2.gene_symbol='KCNH2')
        OR (g1.gene_symbol='KCNH2' AND g2.gene_symbol=?)
        LIMIT 1''', (dg_name, dg_name))
    if c.fetchone():
        print(f'  KCNH2 ↔ {dg_name}: YES (PPI edge)')
    else:
        print(f'  KCNH2 ↔ {dg_name}: NO')

conn.close()
agent.close()
