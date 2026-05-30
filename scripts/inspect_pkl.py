"""Inspect PKL file structures."""
import pickle, sys

base = '/data/zhangshichen/jiuxing/research/experiments/EXP003_VOYAGER/data/cell_kg'

for name in ['network/node_idx2id.pkl', 'network/node_id2idx.pkl', 'network/edge_index.pkl',
             'node_emb/gene_emb/esm_feat.pkl', 'node_emb/variant_emb/enformer_feat.pkl']:
    path = f'{base}/{name}'
    with open(path, 'rb') as f:
        obj = pickle.load(f)
    print(f'\n=== {name} ===')
    print(f'type: {type(obj)}')
    if isinstance(obj, dict):
        print(f'len: {len(obj)}')
        if len(obj) > 0:
            items = list(obj.items())
            print(f'first key: {items[0][0]}')
            print(f'first val type: {type(items[0][1])}')
            if hasattr(items[0][1], 'shape'):
                print(f'first val shape: {items[0][1].shape}')
    elif isinstance(obj, list):
        print(f'len: {len(obj)}')
        if len(obj) > 0:
            print(f'first 3: {obj[:3]}')
    elif hasattr(obj, 'shape'):
        print(f'shape: {obj.shape}, dtype: {obj.dtype}')
        print(f'first 5: {obj[:5]}')
    else:
        print(f'len: {len(obj) if hasattr(obj, "__len__") else "N/A"}')
        print(f'sample: {str(obj)[:200]}')
