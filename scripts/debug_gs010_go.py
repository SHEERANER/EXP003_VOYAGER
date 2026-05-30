import sqlite3
conn = sqlite3.connect('/data/zhangshichen/jiuxing/research/experiments/EXP003_VOYAGER/data/kg.db')
conn.row_factory = sqlite3.Row
c = conn.cursor()

# Check KCNH2 GO terms
c.execute("""
    SELECT n.go_id FROM gene_nodes g
    JOIN gene_go_edges e ON g.node_idx = e.gene_idx
    JOIN go_nodes n ON e.go_idx = n.node_idx
    WHERE g.gene_symbol = 'KCNH2'
    LIMIT 20
""")
print("=== KCNH2 GO terms ===")
for row in c.fetchall():
    print(f"  {row['go_id']}")

# Check if any match ion channel keywords
for kw in ['cardiac', 'potassium', 'ion channel', 'arrhythmia', 'heart', 'voltage', 'repolarization']:
    c.execute("""
        SELECT n.go_id FROM gene_nodes g
        JOIN gene_go_edges e ON g.node_idx = e.gene_idx
        JOIN go_nodes n ON e.go_idx = n.node_idx
        WHERE g.gene_symbol = 'KCNH2' AND n.go_id LIKE ?
    """, (f'%{kw}%',))
    rows = c.fetchall()
    if rows:
        print(f"  KCNH2 matches '{kw}': {[r['go_id'] for r in rows]}")

# Check disease GO index lookup
c.execute("SELECT node_idx, go_id FROM go_nodes WHERE go_id LIKE '%potassium%' OR go_id LIKE '%cardiac%' OR go_id LIKE '%ion channel%' OR go_id LIKE '%arrhythmia%' LIMIT 10")
print("\n=== Disease GO matches ===")
for row in c.fetchall():
    print(f"  {row['node_idx']}: {row['go_id']}")

# Now check if KCNH2 has any of these
c.execute("""
    SELECT n.go_id, n.node_idx FROM gene_nodes g
    JOIN gene_go_edges e ON g.node_idx = e.gene_idx
    JOIN go_nodes n ON e.go_idx = n.node_idx
    WHERE g.gene_symbol='KCNH2'
    AND n.go_id IN (SELECT go_id FROM go_nodes WHERE go_id LIKE '%potassium%' OR go_id LIKE '%cardiac%' OR go_id LIKE '%ion channel%' OR go_id LIKE '%arrhythmia%')
""")
rows = c.fetchall()
print(f"\n=== KCNH2 GO terms matching disease keywords ===")
for row in rows:
    print(f"  {row['node_idx']}: {row['go_id']}")

conn.close()
