import sqlite3
conn = sqlite3.connect('/data/zhangshichen/jiuxing/research/experiments/EXP003_VOYAGER/data/kg.db')
conn.row_factory = sqlite3.Row
c = conn.cursor()

c.execute("PRAGMA table_info(go_nodes)")
print("=== go_nodes schema ===")
for row in c.fetchall():
    print(f"  {row['name']} ({row['type']})")

c.execute("SELECT * FROM go_nodes LIMIT 5")
print("\n=== go_nodes sample ===")
cols = [d[1] for d in c.description]
print(f"  Columns: {cols}")
for row in c.fetchall():
    print(f"  {dict(row)}")

# Check if go_id contains names or just numeric IDs
c.execute("SELECT go_id FROM go_nodes WHERE go_id LIKE '%voltage%' OR go_id LIKE '%potassium%' LIMIT 5")
print("\n=== go_id with 'voltage' or 'potassium' ===")
for row in c.fetchall():
    print(f"  {row['go_id']}")

# Maybe there's a go_name column?
c.execute("SELECT * FROM go_nodes WHERE node_idx IN (SELECT go_idx FROM gene_go_edges WHERE gene_idx=(SELECT node_idx FROM gene_nodes WHERE gene_symbol='KCNH2') LIMIT 5)")
print("\n=== KCNH2 go_nodes full rows (sample 5) ===")
for row in c.fetchall():
    print(f"  {dict(row)}")

conn.close()
