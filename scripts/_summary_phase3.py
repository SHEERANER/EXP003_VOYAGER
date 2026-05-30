import json
with open('/data/zhangshichen/jiuxing/research/experiments/EXP003_VOYAGER/output/phase3_network.json') as f:
    d = json.load(f)
print('=== Graph Stats ===')
for k,v in d['graph_stats'].items():
    print(f'  {k}: {v}')
print()
print('=== Top 20 Degree ===')
for name, val in d['top_degree']:
    print(f'  {name}: {val}')
print()
print('=== Top 20 PageRank ===')
for name, val in d['top_pagerank']:
    print(f'  {name}: {val:.6f}')
print()
print('=== Communities ===')
print(f'  num_communities: {d["communities"]["num_communities"]}')
print(f'  community sizes (top 10):')
for cid, members in d['communities']['top_communities']:
    print(f'    community {cid}: {len(members)} genes, first 5: {members[:5]}')
print()
print(f'=== SNP-Gene edges: {d["snp_gene_edges"]:,} ===')
