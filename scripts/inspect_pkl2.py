"""Inspect PKL without numpy - try raw pickle parsing."""
import pickle, sys, io, struct

base = '/data/zhangshichen/jiuxing/research/experiments/EXP003_VOYAGER/data/cell_kg'

# First, check if files are even loadable without numpy by inspecting raw pickle opcodes
def inspect_raw_pkl(path, label):
    print(f'\n=== {label} ===')
    with open(path, 'rb') as f:
        data = f.read()
    print(f'file size: {len(data)} bytes')
    
    # Try to parse with a restricted unpickler that replaces numpy with dummy
    pk = pickle._Unpickler(io.BytesIO(data))
    # Try to load as normal pickle, skipping numpy
    try:
        import builtins
        safe_globals = {'__builtins__': builtins}
        obj = pickle.loads(data)
        print(f'type: {type(obj)}')
        if isinstance(obj, dict):
            print(f'len: {len(obj)}')
            for k in list(obj.keys())[:3]:
                v = obj[k]
                print(f'  key: {k!r}, value type: {type(v)}')
                if hasattr(v, 'shape'):
                    print(f'    shape: {v.shape}')
        elif isinstance(obj, list):
            print(f'len: {len(obj)}, first: {obj[:3]}')
        elif hasattr(obj, 'shape'):
            print(f'shape: {obj.shape}, dtype: {obj.dtype}')
        else:
            print(f'repr: {str(obj)[:300]}')
    except Exception as e:
        print(f'normal load failed: {e}')

for fname, label in [
    ('network/node_idx2id.pkl', 'node_idx2id'),
    ('network/edge_index.pkl', 'edge_index'),
    ('network/node_id2idx.pkl', 'node_id2idx')
]:
    inspect_raw_pkl(f'{base}/{fname}', label)
