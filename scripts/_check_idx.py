import sqlite3
conn = sqlite3.connect('/data/zhangshichen/jiuxing/research/experiments/EXP003_VOYAGER/data/kg.db')
g = conn.execute('SELECT node_idx, gene_symbol FROM gene_nodes LIMIT 3').fetchall()
print('gene sample:', g)
go = conn.execute('SELECT node_idx, go_id, go_type FROM go_nodes LIMIT 3').fetchall()
print('go sample:', go)
# Check if there's overlap in indices
g_min = conn.execute('SELECT MIN(node_idx), MAX(node_idx) FROM gene_nodes').fetchone()
go_min = conn.execute('SELECT MIN(node_idx), MAX(node_idx) FROM go_nodes').fetchone()
snp_min = conn.execute('SELECT MIN(node_idx), MAX(node_idx) FROM snp_nodes').fetchone()
print(f'gene idx range: {g_min}')
print(f'go idx range: {go_min}')
print(f'snp idx range: {snp_min}')
conn.close()
