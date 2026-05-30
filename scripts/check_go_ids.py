import sqlite3
conn = sqlite3.connect('/data/zhangshichen/jiuxing/research/experiments/EXP003_VOYAGER/data/kg.db')
c = conn.cursor()
c.execute("SELECT COUNT(*) FROM go_nodes WHERE go_id LIKE '%bone%'")
print('bone hits:', c.fetchone()[0])
c.execute("SELECT COUNT(*) FROM go_nodes WHERE go_id LIKE '%potassium%'")
print('potassium hits:', c.fetchone()[0])
c.execute("SELECT go_id FROM go_nodes LIMIT 3")
print('first 3:', c.fetchall())
# Are there human-readable names anywhere?
c.execute("SELECT go_id FROM go_nodes WHERE go_id LIKE '%_%' AND go_id NOT LIKE 'GO:%' LIMIT 5")
print('underscore IDs:', c.fetchall())
# Check if go2name.pkl is used
c.execute("SELECT go_id FROM go_nodes WHERE node_idx = 1390")
print('node_idx=1390 go_id:', c.fetchone())
c.execute("SELECT go_id FROM go_nodes ORDER BY node_idx DESC LIMIT 5")
print('last 5 go_ids:', c.fetchall())
conn.close()
