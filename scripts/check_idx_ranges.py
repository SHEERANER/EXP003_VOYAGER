import sys
sys.path.insert(0, '/dev/shm/conda_envs/tls_codex/lib/python3.10/site-packages')
import pickle

with open('/data/zhangshichen/jiuxing/research/experiments/EXP003_VOYAGER/data/cell_kg/network/node_idx2id.pkl', 'rb') as f:
    node_idx2id = pickle.load(f)

print("idx ranges:")
for ntype in ['Gene','SNP','BiologicalProcess','MolecularFunction','CellularComponent']:
    m = node_idx2id.get(ntype, {})
    if m:
        keys = list(m.keys())
        print(f"  {ntype}: min={min(keys)}, max={max(keys)}, count={len(m)}")
