#!/usr/bin/env python3
"""ADV-015 diagnosis: validate GO fix and pipeline state"""
import os, json, pickle, sys
os.chdir('/data/zhangshichen/jiuxing/research/experiments/EXP003_VOYAGER')

# 1. Check go2name.pkl
print("=== 1. go2name.pkl ===")
pkl_path = 'data/go2name.pkl'
if os.path.exists(pkl_path):
    with open(pkl_path, 'rb') as f:
        g2n = pickle.load(f)
    print(f"  Entries: {len(g2n)}")
    # Show sample
    samples = list(g2n.items())[:5]
    for gid, gname in samples:
        print(f"    {gid}: {gname}")
else:
    print("  NOT FOUND")

# 2. Check output timestamps
print("\n=== 2. Output timestamps ===")
for fname in ['full_pipeline_test.json', 'layer1_benchmark.json', 'layer3_cellcomm.json', 'layer2_celltype.json']:
    fpath = f'output/{fname}'
    if os.path.exists(fpath):
        mtime = os.path.getmtime(fpath)
        with open(fpath) as f:
            data = json.load(f)
        ts = data.get('timestamp', 'N/A')
        print(f"  {fname}: file_mtime={mtime}, json_ts={ts}")
    else:
        print(f"  {fname}: NOT FOUND")

# 3. Check layer3 cell comm details
print("\n=== 3. Layer3 LR pairs ===")
with open('output/layer3_cellcomm.json') as f:
    l3 = json.load(f)
# find lr pair counts
for item in l3 if isinstance(l3, list) else [l3]:
    if isinstance(item, dict):
        for gene_key in item:
            v = item[gene_key]
            if isinstance(v, dict) and 'lr_pairs' in v:
                n_lr = len(v['lr_pairs']) if v['lr_pairs'] else 0
                print(f"  {gene_key}: {n_lr} LR pairs")
                break  # just check one entry structure
        break

# Full triple details  
if 'results' in l3:
    for r in l3['results']:
        gene = r.get('gene', r.get('gene_symbol', 'unknown'))
        lrp = len(r.get('lr_pairs', []) or [])
        print(f"  {gene}: {lrp} LR pairs")
elif isinstance(l3, list):
    for r in l3[:3]:
        print(f"  item: {json.dumps(r, default=str)[:200]}")
else:
    # Try to find lr_pairs in structure
    print(f"  Top-level keys: {list(l3.keys())}")
    for k, v in l3.items():
        if isinstance(v, dict) and 'lr_pairs' in v:
            print(f"  {k}: {len(v['lr_pairs'])} LR pairs")

# 4. Check layer2 CDKN2B-AS1
print("\n=== 4. CDKN2B-AS1 in layer2 ===")
with open('output/layer2_celltype.json') as f:
    l2 = json.load(f)
found = False
for item in (l2 if isinstance(l2, list) else [l2]):
    if isinstance(item, dict):
        for k, v in item.items():
            if isinstance(v, dict) and v.get('gene') == 'CDKN2B-AS1':
                print(f"  Found: {json.dumps({k: {kk: vv for kk, vv in v.items() if kk != 'expression'}}, default=str)[:300]}")
                found = True
        # check if its a list of results
        if 'results' in item:
            for r in item['results']:
                if r.get('gene') == 'CDKN2B-AS1':
                    print(f"  Found in results: {json.dumps({kk: vv for kk, vv in r.items() if kk != 'expression'}, default=str)[:300]}")
                    found = True
if not found:
    print("  CDKN2B-AS1 NOT FOUND in layer2")
    # show first few entries
    print(f"  Sample entries:")
    if isinstance(l2, list):
        for item in l2[:2]:
            print(f"    {json.dumps(item, default=str)[:200]}")
    elif isinstance(l2, dict):
        for k in list(l2.keys())[:5]:
            print(f"    {k}: {str(l2[k])[:200]}")

print("\n=== DONE ===")
