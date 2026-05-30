"""Phase 2: Validate SQLite KG completeness."""
PYTHON = '/dev/shm/conda_envs/tls_codex/bin/python'

import sys
sys.path.insert(0, '/dev/shm/conda_envs/tls_codex/lib/python3.10/site-packages')

import sqlite3, pickle, os, json

BASE = '/data/zhangshichen/jiuxing/research/experiments/EXP003_VOYAGER'
DB_PATH = f'{BASE}/data/kg.db'
CELL_KG = f'{BASE}/data/cell_kg'

results = {"checks": {}, "status": "pending"}

print("=== Phase 2: Validate SQLite KG ===\n")
conn = sqlite3.connect(DB_PATH)
c = conn.cursor()

# --- Check 1: Table count ---
print("--- Check 1: table_count_check ---")
expected_tables = {'snp_nodes', 'gene_nodes', 'go_nodes', 'snp_gene_edges', 'gene_gene_edges', 'gene_go_edges'}
actual_tables = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
missing = expected_tables - actual_tables
extra = actual_tables - expected_tables
results['checks']['table_count_check'] = {
    'pass': len(missing) == 0, 'expected': sorted(expected_tables),
    'actual': sorted(actual_tables), 'missing': sorted(missing), 'extra': sorted(extra)
}
print(f"  Expected: {sorted(expected_tables)}")
print(f"  Actual:   {sorted(actual_tables)}")
print(f"  {'PASS' if not missing else 'FAIL - missing: ' + str(missing)}")

# --- Check 2: Column check ---
print("\n--- Check 2: column_check ---")
expected_cols = {
    'snp_nodes': ['node_idx', 'rs_id'],
    'gene_nodes': ['node_idx', 'gene_symbol'],
    'go_nodes': ['node_idx', 'go_id', 'go_type'],
    'snp_gene_edges': ['id', 'snp_idx', 'gene_idx', 'method'],
    'gene_gene_edges': ['id', 'gene_idx_a', 'gene_idx_b', 'method'],
    'gene_go_edges': ['id', 'gene_idx', 'go_idx', 'go_type', 'method'],
}
col_ok = True
col_details = {}
for table, expected in expected_cols.items():
    actual = [col[1] for col in c.execute(f"PRAGMA table_info('{table}')").fetchall()]
    ok = actual == expected
    col_details[table] = {'pass': ok, 'expected': expected, 'actual': actual}
    if not ok: col_ok = False
    print(f"  {table}: {'PASS' if ok else 'FAIL'} (expected {expected}, got {actual})")
results['checks']['column_check'] = {'pass': col_ok, 'details': col_details}

# --- Check 3: Row counts from pickle vs DB ---
print("\n--- Check 3: node_count_check ---")
with open(f'{CELL_KG}/network/node_idx2id.pkl', 'rb') as f:
    node_idx2id = pickle.load(f)

go_maps = {
    'BP': node_idx2id.get('BiologicalProcess', {}),
    'MF': node_idx2id.get('MolecularFunction', {}),
    'CC': node_idx2id.get('CellularComponent', {}),
}

count_checks = {
    'snp_nodes': len(node_idx2id.get('SNP', {})),
    'gene_nodes': len(node_idx2id.get('Gene', {})),
    'go_nodes': sum(len(m) for m in go_maps.values()),
}
count_ok = True
for table, expected in count_checks.items():
    actual = c.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    ok = actual == expected
    if not ok: count_ok = False
    print(f"  {table}: {actual:,} (expected {expected:,}) {'PASS' if ok else 'FAIL'}")
results['checks']['node_count_check'] = {'pass': count_ok, 'details': {t: {'expected': count_checks[t], 'actual': c.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]} for t in count_checks}}

# --- Check 4: Orphan node check ---
print("\n--- Check 4: orphan_node_check ---")
# Check gene nodes that appear in NO edge
orphan_genes = c.execute("""
    SELECT COUNT(*) FROM gene_nodes g
    WHERE g.node_idx NOT IN (SELECT DISTINCT gene_idx FROM snp_gene_edges)
    AND g.node_idx NOT IN (SELECT DISTINCT gene_idx_a FROM gene_gene_edges)
    AND g.node_idx NOT IN (SELECT DISTINCT gene_idx_b FROM gene_gene_edges)
    AND g.node_idx NOT IN (SELECT DISTINCT gene_idx FROM gene_go_edges)
""").fetchone()[0]

# Check SNP nodes in no edges
orphan_snps = c.execute("""
    SELECT COUNT(*) FROM snp_nodes s
    WHERE s.node_idx NOT IN (SELECT DISTINCT snp_idx FROM snp_gene_edges)
""").fetchone()[0]

# Check GO nodes in no edges
orphan_gos = c.execute("""
    SELECT COUNT(*) FROM go_nodes g
    WHERE (g.node_idx, g.go_type) NOT IN (SELECT DISTINCT go_idx, go_type FROM gene_go_edges)
""").fetchone()[0]

total_nodes = sum(count_checks.values())
orphan_total = orphan_genes + orphan_snps + orphan_gos
orphan_pct = (orphan_total / total_nodes * 100) if total_nodes > 0 else 0
print(f"  SNP orphans: {orphan_snps:,}")
print(f"  Gene orphans: {orphan_genes:,}")
print(f"  GO orphans: {orphan_gos:,}")
print(f"  Total orphans: {orphan_total:,} / {total_nodes:,} ({orphan_pct:.2f}%)")
results['checks']['orphan_node_check'] = {
    'pass': True,  # orphans are informative, not failure
    'snp_orphans': orphan_snps,
    'gene_orphans': orphan_genes,
    'go_orphans': orphan_gos,
    'orphan_pct': round(orphan_pct, 2)
}

# --- Check 5: Duplicate edge check ---
print("\n--- Check 5: duplicate_edge_check ---")
dup_results = {}
all_dup_free = True
for table, unique_cols in [
    ('snp_gene_edges', ('snp_idx', 'gene_idx', 'method')),
    ('gene_gene_edges', ('gene_idx_a', 'gene_idx_b', 'method')),
    ('gene_go_edges', ('gene_idx', 'go_idx', 'go_type', 'method')),
]:
    cols = ', '.join(unique_cols)
    dup_cnt = c.execute(f"SELECT COUNT(*) FROM (SELECT {cols}, COUNT(*) as cnt FROM {table} GROUP BY {cols} HAVING cnt > 1)").fetchone()[0]
    total = c.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    dup_free = dup_cnt == 0
    if not dup_free: all_dup_free = False
    dup_results[table] = {'dup_groups': dup_cnt, 'total': total, 'pass': dup_free}
    print(f"  {table}: {dup_cnt} dup groups / {total:,} total {'PASS' if dup_free else 'WARN'}")

results['checks']['duplicate_edge_check'] = {'pass': all_dup_free, 'details': dup_results}

# --- Check 6: Index check ---
print("\n--- Check 6: index_check ---")
expected_indexes = [
    'idx_snp_rs_id', 'idx_gene_symbol', 'idx_go_id', 'idx_go_type',
    'idx_sge_snp', 'idx_sge_gene', 'idx_gge_a', 'idx_gge_b',
    'idx_ggoe_gene', 'idx_ggoe_go',
]
actual_indexes = [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='index'").fetchall()]
missing_idx = set(expected_indexes) - set(actual_indexes)
idx_ok = len(missing_idx) == 0
print(f"  Expected: {expected_indexes}")
print(f"  Actual:   {actual_indexes}")
print(f"  {'PASS' if idx_ok else 'FAIL - missing: ' + str(missing_idx)}")
results['checks']['index_check'] = {'pass': idx_ok, 'expected': expected_indexes, 'actual': actual_indexes, 'missing': list(missing_idx)}

# --- Check 7: Data type check ---
print("\n--- Check 7: data_type_check ---")
type_checks = {}
all_types_ok = True
for table, col_types in [
    ('snp_nodes', {'node_idx': 'INTEGER', 'rs_id': 'TEXT'}),
    ('gene_nodes', {'node_idx': 'INTEGER', 'gene_symbol': 'TEXT'}),
    ('go_nodes', {'node_idx': 'INTEGER', 'go_id': 'TEXT', 'go_type': 'TEXT'}),
    ('snp_gene_edges', {'snp_idx': 'INTEGER', 'gene_idx': 'INTEGER', 'method': 'TEXT'}),
    ('gene_gene_edges', {'gene_idx_a': 'INTEGER', 'gene_idx_b': 'INTEGER', 'method': 'TEXT'}),
    ('gene_go_edges', {'gene_idx': 'INTEGER', 'go_idx': 'INTEGER', 'go_type': 'TEXT', 'method': 'TEXT'}),
]:
    actual_types = {col[1]: col[2] for col in c.execute(f"PRAGMA table_info('{table}')").fetchall()}
    tbl_ok = True
    for col, etype in col_types.items():
        atype = actual_types.get(col, 'MISSING')
        if etype not in atype.upper():
            tbl_ok = False
            all_types_ok = False
    type_checks[table] = {'pass': tbl_ok, 'expected': col_types, 'actual': actual_types}
    print(f"  {table}: {'PASS' if tbl_ok else 'FAIL'}")

results['checks']['data_type_check'] = {'pass': all_types_ok, 'details': type_checks}

# --- Edge counts from pickle ---
print("\n--- Edge count cross-check ---")
with open(f'{CELL_KG}/network/edge_index.pkl', 'rb') as f:
    edge_index = pickle.load(f)

GO_TYPES = {'BiologicalProcess': 'BP', 'MolecularFunction': 'MF', 'CellularComponent': 'CC'}
expected_sge, expected_gge, expected_ggoe = 0, 0, 0
for (src_type, method, dst_type), edges in edge_index.items():
    cnt = edges.shape[1]
    if src_type == 'SNP' and dst_type == 'Gene':
        expected_sge += cnt
    elif src_type == 'Gene' and dst_type == 'Gene':
        expected_gge += cnt
    elif src_type == 'Gene' and dst_type in GO_TYPES:
        expected_ggoe += cnt

edge_checks = {
    'snp_gene_edges': expected_sge,
    'gene_gene_edges': expected_gge,
    'gene_go_edges': expected_ggoe,
}
edge_ok = True
for table, expected in edge_checks.items():
    actual = c.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    ok = actual == expected
    if not ok: edge_ok = False
    print(f"  {table}: {actual:,} (pickle expected {expected:,}) {'PASS' if ok else 'FAIL'}")

results['checks']['edge_count_check'] = {'pass': edge_ok, 'details': {t: {'expected': edge_checks[t], 'actual': c.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]} for t in edge_checks}}

# --- Summary ---
all_pass = all(v.get('pass', False) if isinstance(v, dict) else v for v in results['checks'].values())
results['status'] = 'done' if all_pass else 'done_with_warnings'
results['overall_pass'] = all_pass

# Save results
os.makedirs(f'{BASE}/output', exist_ok=True)
with open(f'{BASE}/output/phase2_validation.json', 'w') as f:
    json.dump(results, f, indent=2, default=str)

print(f"\n=== SUMMARY ===")
for check, detail in results['checks'].items():
    status = '✓' if (detail.get('pass', False) if isinstance(detail, dict) else detail) else '✗'
    print(f"  {status} {check}")

print(f"\nOverall: {'✓ ALL CHECKS PASSED' if all_pass else '⚠ SOME CHECKS FAILED'}")
print(f"Results saved to: {BASE}/output/phase2_validation.json")

conn.close()
