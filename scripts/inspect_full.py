"""Inspect PKL files with full numpy/torch/pandas available."""
import pickle, sys

PYTHON = '/dev/shm/conda_envs/tls_codex/bin/python'
base = '/data/zhangshichen/jiuxing/research/experiments/EXP003_VOYAGER/data/cell_kg'

for name, label in [
    ('network/node_idx2id.pkl', 'node_idx2id'),
    ('network/node_id2idx.pkl', 'node_id2idx'),
    ('network/edge_index.pkl', 'edge_index'),
]:
    path = f'{base}/{name}'
    with open(path, 'rb') as f:
        obj = pickle.load(f)
    print(f'\n=== {label} ===')
    print(f'type: {type(obj)}')
    if isinstance(obj, list):
        print(f'len: {len(obj)}')
        if len(obj) > 0:
            print(f'first 5: {obj[:5]}')
            # Check for patterns: rs IDs, ENSG, GO terms
            snp_count = sum(1 for x in obj if isinstance(x, str) and x.startswith('rs'))
            ensg_count = sum(1 for x in obj if isinstance(x, str) and x.startswith('ENSG'))
            go_count = sum(1 for x in obj if isinstance(x, str) and x.startswith('GO:'))
            other_count = len(obj) - snp_count - ensg_count - go_count
            print(f'  snp (rs*): {snp_count}, gene (ENSG*): {ensg_count}, GO: {go_count}, other: {other_count}')
            # print last 5
            print(f'last 5: {obj[-5:]}')
    elif isinstance(obj, dict):
        print(f'len: {len(obj)}')
        items = list(obj.items())[:3]
        print(f'first 3 items: {items}')
    elif hasattr(obj, 'shape'):
        print(f'shape: {obj.shape}, dtype: {obj.dtype}')
        print(f'first 5 edges (col 0 -> col 1):')
        for i in range(min(5, obj.shape[1])):
            print(f'  {obj[0,i].item()} -> {obj[1,i].item()}')
        print(f'total edges: {obj.shape[1]}')
        print(f'max idx: {obj.max().item()}')
    elif hasattr(obj, '__len__'):
        print(f'len: {len(obj)}, first: {str(obj)[:200]}')
    else:
        print(f'str: {str(obj)[:300]}')
