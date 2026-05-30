"""Export KGWAS KG to SQLite v4 - fix overlapping node idx ranges."""
PYTHON = '/dev/shm/conda_envs/tls_codex/bin/python'

import sys
sys.path.insert(0, '/dev/shm/conda_envs/tls_codex/lib/python3.10/site-packages')

import pickle, sqlite3, os, time

BASE = '/data/zhangshichen/jiuxing/research/experiments/EXP003_VOYAGER'
DB_PATH = f'{BASE}/data/kg.db'
CELL_KG = f'{BASE}/data/cell_kg'

print("=== Phase 1: Export KGWAS KG to SQLite v4 ===")

if os.path.exists(DB_PATH):
    os.remove(DB_PATH)

# Load
t0 = time.time()
with open(f'{CELL_KG}/network/node_idx2id.pkl', 'rb') as f:
    node_idx2id = pickle.load(f)
with open(f'{CELL_KG}/network/edge_index.pkl', 'rb') as f:
    edge_index = pickle.load(f)
print(f"Loaded in {time.time()-t0:.1f}s")

conn = sqlite3.connect(DB_PATH)
conn.execute("PRAGMA journal_mode=WAL")
conn.execute("PRAGMA synchronous=OFF")
conn.execute("PRAGMA cache_size=-512000")
c = conn.cursor()

# --- Node tables with composite PK (node_type, node_idx) ---
# SNP nodes
snp_map = node_idx2id['SNP']
c.execute("CREATE TABLE snp_nodes (node_idx INTEGER, rs_id TEXT NOT NULL, PRIMARY KEY(node_idx))")
c.executemany("INSERT INTO snp_nodes VALUES (?, ?)", snp_map.items())
print(f"  snp_nodes: {len(snp_map)}")

# Gene nodes
gene_map = node_idx2id['Gene']
c.execute("CREATE TABLE gene_nodes (node_idx INTEGER, gene_symbol TEXT NOT NULL, PRIMARY KEY(node_idx))")
c.executemany("INSERT INTO gene_nodes VALUES (?, ?)", gene_map.items())
print(f"  gene_nodes: {len(gene_map)}")

# GO nodes - all types combined
go_maps = {
    'BP': node_idx2id.get('BiologicalProcess', {}),
    'MF': node_idx2id.get('MolecularFunction', {}),
    'CC': node_idx2id.get('CellularComponent', {}),
}
c.execute("CREATE TABLE go_nodes (node_idx INTEGER, go_id TEXT NOT NULL, go_type TEXT NOT NULL, PRIMARY KEY(node_idx, go_type))")
go_data = []
for go_type, gmap in go_maps.items():
    for idx, go_id in gmap.items():
        go_data.append((idx, go_id, go_type))
c.executemany("INSERT INTO go_nodes VALUES (?, ?, ?)", go_data)
print(f"  go_nodes: {len(go_data)} (BP={len(go_maps['BP'])} MF={len(go_maps['MF'])} CC={len(go_maps['CC'])})")
conn.commit()

# --- Edge tables ---
c.execute("""
    CREATE TABLE snp_gene_edges (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        snp_idx INTEGER NOT NULL,
        gene_idx INTEGER NOT NULL,
        method TEXT NOT NULL,
        UNIQUE(snp_idx, gene_idx, method))
""")
c.execute("""
    CREATE TABLE gene_gene_edges (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        gene_idx_a INTEGER NOT NULL,
        gene_idx_b INTEGER NOT NULL,
        method TEXT NOT NULL,
        UNIQUE(gene_idx_a, gene_idx_b, method))
""")
c.execute("""
    CREATE TABLE gene_go_edges (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        gene_idx INTEGER NOT NULL,
        go_idx INTEGER NOT NULL,
        go_type TEXT NOT NULL,
        method TEXT NOT NULL,
        UNIQUE(gene_idx, go_idx, go_type, method))
""")

GO_TYPES = {'BiologicalProcess': 'BP', 'MolecularFunction': 'MF', 'CellularComponent': 'CC'}
snp_gene_count = 0
gene_gene_count = 0
gene_go_count = 0
BATCH = 50000

edge_list = list(edge_index.items())
for i, ((src_type, method, dst_type), edges) in enumerate(edge_list):
    count = edges.shape[1]
    src = edges[0].tolist()
    dst = edges[1].tolist()

    if src_type == 'SNP' and dst_type == 'Gene':
        rows = [(int(src[j]), int(dst[j]), method) for j in range(count)]
        for k in range(0, len(rows), BATCH):
            c.executemany("INSERT OR IGNORE INTO snp_gene_edges (snp_idx, gene_idx, method) VALUES (?, ?, ?)", rows[k:k+BATCH])
        snp_gene_count += count
    elif src_type == 'Gene' and dst_type == 'Gene':
        rows = [(int(src[j]), int(dst[j]), method) for j in range(count)]
        for k in range(0, len(rows), BATCH):
            c.executemany("INSERT OR IGNORE INTO gene_gene_edges (gene_idx_a, gene_idx_b, method) VALUES (?, ?, ?)", rows[k:k+BATCH])
        gene_gene_count += count
    elif src_type == 'Gene' and dst_type in GO_TYPES:
        go_type_code = GO_TYPES[dst_type]
        rows = [(int(src[j]), int(dst[j]), go_type_code, method) for j in range(count)]
        for k in range(0, len(rows), BATCH):
            c.executemany("INSERT OR IGNORE INTO gene_go_edges (gene_idx, go_idx, go_type, method) VALUES (?, ?, ?, ?)", rows[k:k+BATCH])
        gene_go_count += count
    if (i+1) % 20 == 0:
        print(f"  processed {i+1}/{len(edge_list)} edge types...")
        conn.commit()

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
    "CREATE INDEX IF NOT EXISTS idx_go_type ON go_nodes(go_type)",
    "CREATE INDEX IF NOT EXISTS idx_sge_snp ON snp_gene_edges(snp_idx)",
    "CREATE INDEX IF NOT EXISTS idx_sge_gene ON snp_gene_edges(gene_idx)",
    "CREATE INDEX IF NOT EXISTS idx_gge_a ON gene_gene_edges(gene_idx_a)",
    "CREATE INDEX IF NOT EXISTS idx_gge_b ON gene_gene_edges(gene_idx_b)",
    "CREATE INDEX IF NOT EXISTS idx_ggoe_gene ON gene_go_edges(gene_idx)",
    "CREATE INDEX IF NOT EXISTS idx_ggoe_go ON gene_go_edges(go_idx, go_type)",
]:
    c.execute(idx_sql)
conn.commit()

# === VERIFICATION ===
print("\n=== VERIFICATION ===")
size_mb = os.path.getsize(DB_PATH)/1024/1024
print(f"✓ DB exists ({size_mb:.1f} MB)")

fail = False
for table, expected in [
    ("snp_nodes", len(snp_map)),
    ("gene_nodes", len(gene_map)),
    ("go_nodes", len(go_data)),
]:
    actual = c.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    ok = "✓" if actual == expected else "✗ FAIL"
    if actual != expected: fail = True
    print(f"  {ok} {table}: {actual} (expected {expected})")

for table, expected in [
    ("snp_gene_edges", snp_gene_count),
    ("gene_gene_edges", gene_gene_count),
    ("gene_go_edges", gene_go_count),
]:
    actual = c.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    ok = "✓" if actual == expected else "✗ FAIL"
    if actual != expected: fail = True
    print(f"  {ok} {table}: {actual} (expected {expected})")

print(f"\n{'✗ FAIL' if fail else '✓ ALL COUNTS MATCH - 100% FIDELITY'}")

print("\n✓ Sample queries:")
print("  snp_gene_edges LIMIT 3:")
for row in c.execute("SELECT * FROM snp_gene_edges LIMIT 3"):
    print(f"    {row}")
print("  snp_nodes LIMIT 3:")
for row in c.execute("SELECT * FROM snp_nodes LIMIT 3"):
    print(f"    {row}")
print("  gene_nodes LIMIT 3:")
for row in c.execute("SELECT * FROM gene_nodes LIMIT 3"):
    print(f"    {row}")
print("  go_nodes LIMIT 5:")
for row in c.execute("SELECT * FROM go_nodes LIMIT 5"):
    print(f"    {row}")
print("  go_nodes by type:")
for row in c.execute("SELECT go_type, COUNT(*) FROM go_nodes GROUP BY go_type"):
    print(f"    {row[0]}: {row[1]}")
print("  gene_go_edges LIMIT 3:")
for row in c.execute("SELECT * FROM gene_go_edges LIMIT 3"):
    print(f"    {row}")

conn.close()
print(f"\n=== DONE ===")
print(f"=== VERDICT: {'PASS' if not fail else 'FAIL'} ===")
