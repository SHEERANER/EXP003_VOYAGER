import sqlite3
conn = sqlite3.connect('/data/zhangshichen/jiuxing/research/experiments/EXP003_VOYAGER/data/kg.db')
tables = conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
print('Tables:', tables)
for t in tables:
    c = conn.execute(f'SELECT COUNT(*) FROM [{t[0]}]').fetchone()
    print(f'  {t[0]}: {c[0]} rows')
    cols = conn.execute(f'PRAGMA table_info([{t[0]}])').fetchall()
    print(f'    cols: {[(c[1],c[2]) for c in cols]}')
conn.close()
