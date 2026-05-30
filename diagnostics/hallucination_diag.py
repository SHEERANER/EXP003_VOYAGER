#!/usr/bin/env python3
"""Diagnostic: Investigate Benchmark C hallucination issue (2/5 false positives).
Mentor #102: disease_associated_genes() returns genes without SNP-KG confirmation.
"""
import ast, os, json, sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(BASE)

print('=== HALLUCINATION GUARD DIAGNOSTIC REPORT ===')
print('Benchmark C: Disease-Gene Association False Positive Investigation')
print('Mentor #102: disease_associated_genes() lacks SNP-KG confirmation')
print('')

# Part 1: Find disease_associated_genes() definition
print('--- Part 1: Finding disease_associated_genes() definition ---')
found = False
for root, dirs, files in os.walk('src'):
    # Skip archive/runs/logs
    dirs[:] = [d for d in dirs if 'archive' not in d and 'runs' not in d and 'logs' not in d]
    for f in files:
        if f.endswith('.py'):
            path = os.path.join(root, f)
            try:
                tree = ast.parse(open(path).read())
                for node in ast.walk(tree):
                    if isinstance(node, ast.FunctionDef) and 'disease_associated_genes' in node.name:
                        print(f'FOUND in {path}')
                        print(f'  Function: {node.name}')
                        print(f'  Line: {node.lineno}')
                        found = True
                        has_snp_kg = False
                        for stmt in ast.walk(node):
                            if isinstance(stmt, (ast.If, ast.Call)):
                                code = ''
                                try:
                                    code = ast.unparse(stmt)
                                except:
                                    code = ast.dump(stmt)
                                if 'snp' in code.lower() or 'kg' in code.lower():
                                    has_snp_kg = True
                                    print(f'  SNP-KG reference found: {code[:200]}')
                        if not has_snp_kg:
                            print('  *** WARNING: No SNP-KG confirmation logic found in this function! ***')
                        else:
                            print('  Has SNP-KG confirmation check')
            except:
                pass

if not found:
    print('NOT FOUND in src/ - searching broader...')
    for root, dirs, files in os.walk('.'):
        if any(skip in root for skip in ['archive', '.archive', 'runs', 'logs']):
            continue
        for f in files:
            if f.endswith('.py'):
                path = os.path.join(root, f)
                try:
                    with open(path) as fh:
                        content = fh.read()
                    if 'disease_associated_genes' in content:
                        print(f'REFERENCED in {path}')
                        found = True
                except:
                    pass

print('')

# Part 2: Gold standard disease-gene associations
print('--- Part 2: Benchmark C - Gold Standard Disease-Gene Associations ---')
gold_path = 'data/gold_standard.json'
if os.path.exists(gold_path):
    with open(gold_path) as f:
        gold = json.load(f)
    triples = gold.get('golden_triples', gold.get('triples', []))
    print(f'Golden triples: {len(triples)}')
    for t in triples:
        if isinstance(t, dict):
            print(f'  Variant: {t.get("variant","?")} -> Gene: {t.get("gene","?")} Disease: {t.get("disease","?")}')
else:
    print(f'gold_standard.json not found at {gold_path}')

print('')

# Part 3: Layer 1 benchmark output
print('--- Part 3: Layer 1 Benchmark Output ---')
bench_path = 'output/layer1_benchmark.json'
if os.path.exists(bench_path):
    with open(bench_path) as f:
        bench = json.load(f)
    print(f'Layer 1 benchmark loaded')
    if isinstance(bench, list):
        for item in bench:
            print(f'  Variant: {item.get("variant","?")} -> Gene: {item.get("gene","?")} Score: {item.get("score","?")}')
    elif isinstance(bench, dict):
        for k,v in bench.items():
            if isinstance(v, dict):
                print(f'  {k}: {v.get("variant","?")} -> {v.get("gene","?")} Score: {v.get("score","?")}')
            elif isinstance(v, list):
                print(f'  {k}: {v}')
else:
    print(f'{bench_path} not found, checking output/ directory...')
    if os.path.exists('output'):
        for f in sorted(os.listdir('output')):
            if 'layer1' in f.lower():
                print(f'  Found: output/{f}')

print('')

# Part 4: Check layer1_variant_gene.py for SNP-KG logic
print('--- Part 4: layer1_variant_gene.py SNP-KG Logic Check ---')
layer1_path = 'scripts/layer1_variant_gene.py'
if os.path.exists(layer1_path):
    with open(layer1_path) as f:
        content = f.read()
    lines = content.split('\n')
    snp_kg_lines = [i+1 for i, line in enumerate(lines) if 'snp' in line.lower() or 'disease_associated' in line.lower()]
    print(f'SNP-KG/disease_associated references at lines: {snp_kg_lines}')
    for ln in snp_kg_lines[:20]:
        print(f'  L{ln}: {lines[ln-1].strip()[:150]}')
else:
    print(f'{layer1_path} not found')

print('')

# Part 5: false_positive_genes identification
print('--- Part 5: false_positive_genes Identification ---')
print('Based on Mentor #102: 2/5 false positives in Benchmark C')
print('')
print('Hypothesis: disease_associated_genes() may return genes based on')
print('  literature/database co-occurrence without confirming that the')
print('  specific variant-SNP is present in the SNP Knowledge Graph (SNP-KG).')
print('')
print('false_positive_genes: [needs_full_Benchmark_C_run]')
print('Action required: Run the full benchmark and compare predicted genes')
print('  against gold standard, then check which predicted genes lack SNP-KG')
print('  confirmation entries.')
print('')

# Part 6: Check if there's a benchmark C test
print('--- Part 6: Benchmark C Test Scripts ---')
for root, dirs, files in os.walk('.'):
    if any(skip in root for skip in ['archive', '.archive', 'runs', 'logs']):
        continue
    for f in files:
        if f.endswith('.py') and ('benchmark' in f.lower() or 'bench' in f.lower()):
            path = os.path.join(root, f)
            print(f'Found: {path}')
        if f.endswith(('.py', '.sh', '.yaml', '.json')) and 'hallucination' in f.lower():
            path = os.path.join(root, f)
            print(f'Hallucination-related: {path}')

print('')
print('=== DIAGNOSTIC COMPLETE ===')
