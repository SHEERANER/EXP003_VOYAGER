"""Export KGWAS KG to SQLite v2 - correct node type keys."""
PYTHON = '/dev/shm/conda_envs/tls_codex/bin/python'

import sys
sys.path.insert(0, '/dev/shm/conda_envs/tls_codex/lib/python3.10/site-packages')

import pickle, sqlite3, os, time

BASE = '/data/zhangshichen/jiuxing/research/experiments/EXP003_VOYAGER'
DB_PATH = f'{BASE}/data/kg.db'
CELL_KG = f'{BASE}/data/cell_kg'

print("=== Phase 1: Export KGWAS KG to SQLite ===")
print(f"DB target: {DB_PATH}")

if os.path.exists(DB_PATH):
    os.remove(DB_PATH)

# Load
t0 = time.time()
with open(f'{CELL_KG}/network/node_idx2id.pkl', 'rb') as f:
    node_idx2id = pickle.load(f)
with open(f'{CELL_KG}/network/edge_index.pkl', 'rb') as f:
    edge_index = pickle.load(f)
print(f"Loaded in {time.time()-t0:.1f}s")

# Node counts
print("\n--- Node Type Counts ---")
for ntype, idx_map in node_idx2id.items():
    print(f"  {ntype}: {len(idx_map)}")

conn = sqlite3.connect(DB_PATH)
conn.execute("PRAGMA journal_mode=WAL")
conn.execute("PRAGMA synchronous=OFF")
c = conn.cursor()

# Drop all
for t in ['snp_gene_edges','gene_gene_edges','gene_go_edges','snp_nodes','gene_nodes','go_nodes','disease_nodes']:
    c.execute(f"DROP TABLE IF EXISTS {t}")

# --- Node tables ---
# SNP nodes
snp_map = node_idx2id.get('SNP', {})
c.execute("CREATE TABLE snp_nodes (idx INTEGER PRIMARY KEY, rs_id TEXT UNIQUE NOT NULL)")
c.executemany("INSERT OR IGNORE INTO snp_nodes (idx, rs_id) VALUES (?, ?)", snp_map.items())
print(f"  snp_nodes: {len(snp_map)}")

# Gene nodes
gene_map = node_idx2id.get('Gene', {})
c.execute("CREATE TABLE gene_nodes (idx INTEGER PRIMARY KEY, gene_symbol TEXT UNIQUE NOT NULL)")
c.executemany("INSERT OR IGNORE INTO gene_nodes (idx, gene_symbol) VALUES (?, ?)", gene_map.items())
print(f"  gene_nodes: {len(gene_map)}")

# GO nodes = BiologicalProcess + MolecularFunction + CellularComponent
go_map = {}
for go_type in ['BiologicalProcess', 'MolecularFunction', 'CellularComponent']:
    if go_type in node_idx2id:
        go_map.update(node_idx2id[go_type])
c.execute("CREATE TABLE go_nodes (idx INTEGER PRIMARY KEY, go_id TEXT UNIQUE NOT NULL, go_type TEXT)")
go_data = [(idx, go_id, 'BP' if go_id.startswith('GO:') and any(k for k in node_idx2id.get('BiologicalProcess',{}) if node_idx2id['BiologicalProcess'].get(k)==go_id) else
                   'MF' if any(k for k in node_idx2id.get('MolecularFunction',{}) if node_idx2id['MolecularFunction'].get(k)==go_id) else
                   'CC') for idx, go_id in go_map.items()]
c.executemany("INSERT OR IGNORE INTO go_nodes (idx, go_id, go_type) VALUES (?, ?, ?)", go_data)
print(f"  go_nodes: {len(go_map)}")

conn.commit()

# --- Edge tables ---
c.execute("CREATE TABLE snp_gene_edges (id INTEGER PRIMARY KEY AUTOINCREMENT, snp_idx INTEGER NOT NULL, gene_idx INTEGER NOT NULL, method TEXT NOT NULL)")
c.execute("CREATE TABLE gene_gene_edges (id INTEGER PRIMARY KEY AUTOINCREMENT, gene_idx_a INTEGER NOT NULL, gene_idx_b INTEGER NOT NULL, method TEXT NOT NULL)")
c.execute("CREATE TABLE gene_go_edges (id INTEGER PRIMARY KEY AUTOINCREMENT, gene_idx INTEGER NOT NULL, go_idx INTEGER NOT NULL, method TEXT NOT NULL)")

GO_TYPES = {'BiologicalProcess', 'MolecularFunction', 'CellularComponent'}
snp_gene_count = 0
gene_gene_count = 0
gene_go_count = 0
BATCH = 50000

for (src_type, method, dst_type), edges in edge_index.items():
    count = edges.shape[1]
    src = edges[0].tolist()
    dst = edges[1].tolist()

    if src_type == 'SNP' and dst_type == 'Gene':
        rows = [(int(src[i]), int(dst[i]), method) for i in range(count)]
        for i in range(0, len(rows), BATCH):
            c.executemany("INSERT OR IGNORE INTO snp_gene_edges (snp_idx, gene_idx, method) VALUES (?, ?, ?)", rows[i:i+BATCH])
        snp_gene_count += count
    elif src_type == 'Gene' and dst_type == 'Gene':
        rows = [(int(src[i]), int(dst[i]), method) for i in range(count)]
        for i in range(0, len(rows), BATCH):
            c.executemany("INSERT OR IGNORE INTO gene_gene_edges (gene_idx_a, gene_idx_b, method) VALUES (?, ?, ?)", rows[i:i+BATCH])
        gene_gene_count += count
    elif src_type == 'Gene' and dst_type in GO_TYPES:
        rows = [(int(src[i]), int(dst[i]), method) for i in range(count)]
        for i in range(0, len(rows), BATCH):
            c.executemany("INSERT OR IGNORE INTO gene_go_edges (gene_idx, go_idx, method) VALUES (?, ?, ?)", rows[i:i+BATCH])
        gene_go_count += count

conn.commit()
print(f"\n  snp_gene_edges: {snp_gene_count}")
print(f"  gene_gene_edges: {gene_gene_count}")
print(f"  gene_go_edges: {gene_go_count}")

# Indexes
print("\nCreating indexes...")
for idx_sql in [
    "CREATE INDEX IF NOT EXISTS idx_snp_rs_id ON snp_nodes(rs_id)",
    "CREATE INDEX IF NOT EXISTS idx_gene_symbol ON gene_nodes(gene_symbol)",
    "CREATE INDEX IF NOT EXISTS idx_go_id ON go_nodes(go_id)",
    "CREATE INDEX IF NOT EXISTS idx_snp_gene_snp ON snp_gene_edges(snp_idx)",
    "CREATE INDEX IF NOT EXISTS idx_snp_gene_gene ON snp_gene_edges(gene_idx)",
    "CREATE INDEX IF NOT EXISTS idx_gene_gene_a ON gene_gene_edges(gene_idx_a)",
    "CREATE INDEX IF NOT EXISTS idx_gene_gene_b ON gene_gene_edges(gene_idx_b)",
    "CREATE INDEX IF NOT EXISTS idx_gene_go_gene ON gene_go_edges(gene_idx)",
    "CREATE INDEX IF NOT EXISTS idx_gene_go_go ON gene_go_edges(go_idx)",
]:
    c.execute(idx_sql)
conn.commit()

# === VERIFICATION ===
print("\n=== VERIFICATION ===")
assert os.path.exists(DB_PATH), "DB file not found!"
print(f"✓ DB exists ({os.path.getsize(DB_PATH)/1024/1024:.1f} MB)")

for table, expected in [
    ("snp_nodes", len(snp_map)),
    ("gene_nodes", len(gene_map)),
    ("go_nodes", len(go_map)),
]:
    actual = c.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    ok = "✓" if actual == expected else "✗"
    print(f"  {ok} {table}: {actual} (expected {expected})")

for table, expected in [
    ("snp_gene_edges", snp_gene_count),
    ("gene_gene_edges", gene_gene_count),
    ("gene_go_edges", gene_go_count),
]:
    actual = c.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    ok = "✓" if actual == expected else "✗"
    print(f"  {ok} {table}: {actual} (expected {expected})")

print("\n✓ Test query: snp_gene_edges LIMIT 5")
for row in c.execute("SELECT * FROM snp_gene_edges LIMIT 5"):
    print(f"  {row}")

print("\n✓ Indexes:")
for row in c.execute("SELECT name FROM sqlite_master WHERE type='index' ORDER BY name"):
    print(f"  {row[0]}")

# Verify SNP node IDs are rs IDs
print("\n✓ Sample SNPS:")
for row in c.execute("SELECT * FROM snp_nodes LIMIT 5"):
    print(f"  idx={row[0]}, rs_id={row[1]}")

conn.close()
print(f"\n=== DONE: {DB_PATH} ===")
