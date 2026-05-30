"""Check if mendelian causal genes have any PPI connections we can reach."""
import sqlite3
conn = sqlite3.connect('/data/zhangshichen/jiuxing/research/experiments/EXP003_VOYAGER/data/kg.db')
c = conn.cursor()

causal_genes = ['FGFR3', 'SOD1', 'KCNH2']
for cg in causal_genes:
    # Check if gene is in KG
    g = c.execute("SELECT node_idx FROM gene_nodes WHERE gene_symbol = ?", (cg,)).fetchone()
    if not g:
        print(f"{cg}: NOT in gene_nodes")
        continue
    idx = g[0]
    
    # Count PPI partners
    cnt = c.execute("""
        SELECT COUNT(*) FROM gene_gene_edges 
        WHERE gene_idx_a = ? OR gene_idx_b = ?
    """, (idx, idx)).fetchone()[0]
    
    # Sample PPI partners
    partners = c.execute("""
        SELECT g1.gene_symbol, g2.gene_symbol, e.method 
        FROM gene_gene_edges e
        JOIN gene_nodes g1 ON e.gene_idx_a = g1.node_idx
        JOIN gene_nodes g2 ON e.gene_idx_b = g2.node_idx
        WHERE e.gene_idx_a = ? OR e.gene_idx_b = ?
        LIMIT 5
    """, (idx, idx)).fetchall()
    
    print(f"{cg} (node_idx={idx}): {cnt} PPI partners, e.g. {[(a if a!=cg else b, method) for a,b,method in partners]}")

conn.close()
