import sqlite3
conn = sqlite3.connect('/data/zhangshichen/jiuxing/research/experiments/EXP003_VOYAGER/data/kg.db')
c = conn.cursor()
rows = c.execute('SELECT go_id, go_type FROM go_nodes LIMIT 10').fetchall()
for r in rows:
    print(r)
# also check if go2name.pkl exists
conn.close()
