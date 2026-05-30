"""Quick GO term check for mendelian diseases."""
import sqlite3
conn = sqlite3.connect('/data/zhangshichen/jiuxing/research/experiments/EXP003_VOYAGER/data/kg.db')
c = conn.cursor()

checks = {
    "achondroplasia": ["bone", "cartilage", "skeletal", "chondrocyte", "fgfr", "fgf"],
    "ALS": ["motor neuron", "superoxide", "sod", "als"],
    "long QT": ["cardiac", "potassium", "ion channel", "arrhythmia", "kcnh", "herg", "ventricular"],
}
for disease, keywords in checks.items():
    print(f"\n=== {disease} ===")
    for kw in keywords:
        count = c.execute('SELECT COUNT(*) FROM go_nodes WHERE go_id LIKE ?', (f'%{kw}%',)).fetchone()[0]
        if count > 0:
            rows = c.execute('SELECT go_id, go_type FROM go_nodes WHERE go_id LIKE ? LIMIT 5', (f'%{kw}%',)).fetchall()
            print(f"  {kw}: {count} e.g. {rows[:3]}")
        else:
            print(f"  {kw}: 0")

conn.close()
