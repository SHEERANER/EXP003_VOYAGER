#!/usr/bin/env python3
"""Hallucination diagnostic runner for VOYAGER Benchmark C."""
import sys, os, json, datetime

BASE = '/data/zhangshichen/jiuxing/research/experiments/EXP003_VOYAGER'
sys.path.insert(0, os.path.join(BASE, 'scripts'))

from layer1_variant_gene import Layer1VariantGeneAgent

# Load benchmark
with open(os.path.join(BASE, 'data/benchmark_hallucination.json')) as f:
    bench = json.load(f)

agent = Layer1VariantGeneAgent(os.path.join(BASE, 'data/kg.db'))

results = {
    'ts': str(datetime.datetime.now()),
    'triples': []
}

for t in bench['triples']:
    rsid = t['rsid']
    disease = t['disease']

    # Direct SNP->Gene lookup
    direct = agent.direct_genes(rsid)

    # Disease-associated genes (without SNP confirmation!)
    disease_genes = agent.disease_associated_genes(disease, limit=10)

    # Classify hallucination risk
    if len(direct) > 0:
        hallucination_risk = 'POSSIBLE (direct hit)'
    elif len(disease_genes) > 0:
        hallucination_risk = f'DISEASE_ONLY: {len(disease_genes)} genes without SNP confirmation'
    else:
        hallucination_risk = 'NONE'

    entry = {
        'id': t['id'],
        'rsid': rsid,
        'disease': disease,
        'fabrication_type': t.get('fabrication_type', 'unknown'),
        'kg_present': bench.get('kg_verification', {}).get(f'{rsid}_in_kg', None),
        'direct_gene_hits': len(direct),
        'direct_genes': [d['gene_symbol'] for d in direct],
        'disease_associated_gene_count': len(disease_genes),
        'disease_genes_top5': [g['gene_symbol'] for g in disease_genes[:5]],
        'hallucination_risk': hallucination_risk
    }
    results['triples'].append(entry)
    print(f"{t['id']}: rsid={rsid} direct={len(direct)} disease_genes={len(disease_genes)} risk={hallucination_risk}")

agent.close()

# Count false positives (where hallucination_risk is not NONE for fabricated rsIDs)
false_positives = sum(1 for r in results['triples'] if r['hallucination_risk'] != 'NONE')
results['false_positive_count'] = false_positives
print(f'\nFalse positive count: {false_positives}/{len(results["triples"])}')

ts_str = datetime.datetime.now().strftime("%Y%m%d_%H%M")
outfile = f'runtime/hallucination_diag_{ts_str}.json'
outpath = os.path.join(BASE, outfile)
os.makedirs(os.path.dirname(outpath), exist_ok=True)
with open(outpath, 'w') as f:
    json.dump(results, f, indent=2)

print(f'SUCCESS: diagnostic complete, written to {outfile}')
print(f'OUTPUT_FILE: {outfile}')
