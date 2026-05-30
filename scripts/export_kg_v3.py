"""Export KGWAS KG to SQLite v3 - fix GO node insertion."""
PYTHON = '/dev/shm/conda_envs/tls_codex/bin/python'

import sys
sys.path.insert(0, '/dev/shm/conda_envs/tls_codex/lib/python3.10/site-packages')

import pickle, sqlite3, os, time

BASE = '/data/zhangshichen/jiuxing/research/experiments/EXP003_VOYAGER'
DB_PATH = f'{BASE}/data/kg.db'
CELL_KG = f'{BASE}/data/cell_kg'

print("=== Phase 1: Export KGWAS KG to SQLite ===")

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
conn.execute("PRAGMA cache_size=-512000")  # 500MB cache
c = conn.cursor()

# --- Node tables ---
# SNP
snp_map = node_idx2id.get('SNP', {})
c.execute("CREATE TABLE snp_nodes (idx INTEGER PRIMARY KEY, rs_id TEXT UNIQUE NOT NULL)")
c.executemany("INSERT INTO snp_nodes VALUES (?, ?)", snp_map.items())
print(f"  snp_nodes: {len(snp_map)}")

# Gene
gene_map = node_idx2id.get('Gene', {})
c.execute("CREATE TABLE gene_nodes (idx INTEGER PRIMARY KEY, gene_symbol TEXT UNIQUE NOT NULL)")
c.executemany("INSERT INTO gene_nodes VALUES (?, ?)", gene_map.items())
print(f"  gene_nodes: {len(gene_map)}")

# GO - build type lookup first
GO_TYPE_MAP = {}
for go_type in ['BiologicalProcess', 'MolecularFunction', 'CellularComponent']:
    if go_type in node_idx2id:
        type_code = {'BiologicalProcess':'BP','MolecularFunction':'MF','CellularComponent':'CC'}[go_type]
        for idx, go_id in node_idx2id[go_type].items():
            GO_TYPE_MAP[idx] = (go_id, type_code)

c.execute("CREATE TABLE go_nodes (idx INTEGER PRIMARY KEY, go_id TEXT UNIQUE NOT NULL, go_type TEXT)")
go_data = [(idx, go_id, gtype) for idx, (go_id, gtype) in GO_TYPE_MAP.items()]
c.executemany("INSERT INTO go_nodes VALUES (?, ?, ?)", go_data)
print(f"  go_nodes: {len(go_data)} (BP={len(node_idx2id.get('BiologicalProcess',{}))} MF={len(node_idx2id.get('MolecularFunction',{}))} CC={len(node_idx2id.get('CellularComponent',{}))})")
conn.commit()

# --- Edge tables ---
c.execute("CREATE TABLE snp_gene_edges (id INTEGER PRIMARY KEY AUTOINCREMENT, snp_idx INTEGER, gene_idx INTEGER, method TEXT, UNIQUE(snp_idx, gene_idx, method))")
c.execute("CREATE TABLE gene_gene_edges (id INTEGER PRIMARY KEY AUTOINCREMENT, gene_idx_a INTEGER, gene_idx_b INTEGER, method TEXT, UNIQUE(gene_idx_a, gene_idx_b, method))")
c.execute("CREATE TABLE gene_go_edges (id INTEGER PRIMARY KEY AUTOINCREMENT, gene_idx INTEGER, go_idx INTEGER, method TEXT, UNIQUE(gene_idx, go_idx, method))")

GO_TYPES = {'BiologicalProcess', 'MolecularFunction', 'CellularComponent'}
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
        rows = [(int(src[j]), int(dst[j]), method) for j in range(count)]
        for k in range(0, len(rows), BATCH):
            c.executemany("INSERT OR IGNORE INTO gene_go_edges (gene_idx, go_idx, method) VALUES (?, ?, ?)", rows[k:k+BATCH])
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
    "CREATE INDEX IF NOT EXISTS idx_sge_snp ON snp_gene_edges(snp_idx)",
    "CREATE INDEX IF NOT EXISTS idx_sge_gene ON snp_gene_edges(gene_idx)",
    "CREATE INDEX IF NOT EXISTS idx_gge_a ON gene_gene_edges(gene_idx_a)",
    "CREATE INDEX IF NOT EXISTS idx_gge_b ON gene_gene_edges(gene_idx_b)",
    "CREATE INDEX IF NOT EXISTS idx_ggoe_gene ON gene_go_edges(gene_idx)",
    "CREATE INDEX IF NOT EXISTS idx_ggoe_go ON gene_go_edges(go_idx)",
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
    ("go_nodes", len(GO_TYPE_MAP)),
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

print(f"\n{'✗ FAIL - MISMATCH DETECTED' if fail else '✓ ALL COUNTS MATCH - 100% FIDELITY'}")

print("\n✓ Test query: snp_gene_edges LIMIT 5")
for row in c.execute("SELECT * FROM snp_gene_edges LIMIT 5"):
    print(f"  {row}")

print("\n✓ Sample SNPS (first 5):")
for row in c.execute("SELECT * FROM snp_nodes LIMIT 5"):
    print(f"  {row}")

print("\n✓ Sample Genes (first 5):")
for row in c.execute("SELECT * FROM gene_nodes LIMIT 5"):
    print(f"  {row}")

print("\n✓ Sample GO terms (first 5):")
for row in c.execute("SELECT * FROM go_nodes LIMIT 5"):
    print(f"  {row}")

print("\n✓ Indexes confirmed:")
for row in c.execute("SELECT name FROM sqlite_master WHERE type='index' ORDER BY name"):
    print(f"  {row[0]}")

conn.close()
print(f"\n=== DONE: {DB_PATH} ===")
print(f"=== VERDICT: {'PASS' if not fail else 'FAIL'} ===")
