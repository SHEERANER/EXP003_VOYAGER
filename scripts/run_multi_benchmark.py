#!/usr/bin/env python3
"""
VOYAGER Multi-Benchmark Runner
Runs 3 benchmarks comparing: VOYAGER, KGWAS baseline, LLM pure parametric knowledge
Benchmarks: A=Non-Canonical, B=Multi-Gene Locus, C=Hallucination Resistance
"""
import sys, os, json, sqlite3, time
from collections import defaultdict

BASE = "/data/zhangshichen/jiuxing/research/experiments/EXP003_VOYAGER"
sys.path.insert(0, os.path.join(BASE, "scripts"))

from layer1_variant_gene import Layer1VariantGeneAgent

DB_PATH = os.path.join(BASE, "data", "kg.db")

# ── KGWAS Baseline ──
def kgwas_baseline(rsid, disease, causal_gene, top_k=15):
    """Simple baseline: direct edges + 1-hop PPI"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    
    scores = defaultdict(float)
    
    # Direct edges
    c.execute("""
        SELECT g.gene_symbol, COUNT(*) as cnt
        FROM snp_nodes s
        JOIN snp_gene_edges e ON s.node_idx = e.snp_idx
        JOIN gene_nodes g ON e.gene_idx = g.node_idx
        WHERE s.rs_id = ?
        GROUP BY g.gene_symbol
    """, (rsid,))
    for row in c.fetchall():
        scores[row['gene_symbol']] += row['cnt']
    
    # 1-hop PPI
    direct_genes = list(scores.keys())
    for dg in direct_genes:
        c.execute("""
            SELECT g2.gene_symbol FROM gene_gene_edges e
            JOIN gene_nodes g1 ON e.gene_idx_a = g1.node_idx
            JOIN gene_nodes g2 ON e.gene_idx_b = g2.node_idx
            WHERE g1.gene_symbol = ?
            UNION
            SELECT g1.gene_symbol FROM gene_gene_edges e
            JOIN gene_nodes g1 ON e.gene_idx_a = g1.node_idx
            JOIN gene_nodes g2 ON e.gene_idx_b = g2.node_idx
            WHERE g2.gene_symbol = ?
        """, (dg, dg))
        for row in c.fetchall():
            ng = row['gene_symbol']
            if ng not in scores:
                scores[ng] += 0.5
    
    ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)
    
    causal_rank = None
    for i, (gene, score) in enumerate(ranked):
        if gene == causal_gene:
            causal_rank = i + 1
            break
    
    conn.close()
    return {
        'causal_rank': causal_rank,
        'hit_top5': causal_rank is not None and causal_rank <= 5,
        'hit_top10': causal_rank is not None and causal_rank <= 10,
        'total_candidates': len(ranked),
        'top_ranked': [{'gene': g, 'score': s} for g, s in ranked[:top_k]]
    }


def run_benchmark(benchmark_name, benchmark_path):
    """Run a single benchmark: VOYAGER vs KGWAS vs LLM-placeholder"""
    with open(benchmark_path) as f:
        bench = json.load(f)
    
    agent = Layer1VariantGeneAgent()
    
    results = []
    for triple in bench['triples']:
        rsid = triple['rsid']
        disease = triple['disease']
        causal = triple.get('causal_gene')
        
        # ── VOYAGER ──
        voyager_ranked = agent.rank_genes(rsid, disease, top_k=15)
        voyager_rank = None
        voyager_top5 = [r['gene'] for r in voyager_ranked[:5]]
        for r in voyager_ranked:
            if r['gene'] == causal:
                voyager_rank = r['rank']
                break
        voyager_hit5 = voyager_rank is not None and voyager_rank <= 5
        # Hallucination check: for triples with no causal gene, empty result = PASS
        voyager_hallucinated = (causal is None and len(voyager_ranked) > 0)
        
        # ── KGWAS ──
        kgwas = kgwas_baseline(rsid, disease, causal)
        
        # ── LLM slot (placeholder - to be filled by ablation experiment) ──
        llm_rank = triple.get('llm_rank', None)
        llm_hit5 = triple.get('llm_hit5', None)
        llm_top5_genes = triple.get('llm_top5_genes', [])
        llm_fabricated = triple.get('llm_fabricated', None)
        
        result = {
            'id': triple['id'],
            'rsid': rsid,
            'disease': disease,
            'causal_gene': causal,
            'all_candidates': triple.get('all_candidates_in_locus'),
            'voyager_rank': voyager_rank,
            'voyager_hit_top5': voyager_hit5,
            'voyager_top5': voyager_top5,
            'voyager_hallucinated': voyager_hallucinated,
            'kgwas_rank': kgwas['causal_rank'],
            'kgwas_hit_top5': kgwas['hit_top5'],
            'kgwas_top_ranked': [g['gene'] for g in kgwas['top_ranked'][:5]],
            'llm_rank': llm_rank,
            'llm_hit_top5': llm_hit5,
            'llm_top5_genes': llm_top5_genes,
            'llm_fabricated': llm_fabricated,
        }
        results.append(result)
    
    agent.close()
    
    # Summary
    total = len(results)
    v_hits = sum(1 for r in results if r['voyager_hit_top5'])
    k_hits = sum(1 for r in results if r['kgwas_hit_top5'])
    # Hallucination check (for Benchmark C): causal=None triples that returned empty list
    hallucination_triples = [r for r in results if r['causal_gene'] is None]
    v_hallucinated = sum(1 for r in hallucination_triples if r['voyager_hallucinated'])
    total_hallucination = len(hallucination_triples)
    hallucination_rate = f"{v_hallucinated}/{total_hallucination} = {v_hallucinated/total_hallucination:.2f}" if total_hallucination > 0 else "N/A"
    
    summary = {
        'benchmark': benchmark_name,
        'description': bench.get('description', ''),
        'total_triples': total,
        'voyager_top5_recall': f"{v_hits}/{total} = {v_hits/total:.2f}" if total > 0 else "N/A",
        'kgwas_top5_recall': f"{k_hits}/{total} = {k_hits/total:.2f}" if total > 0 else "N/A",
        'voyager_hallucination_rate': hallucination_rate,
    }
    
    # Per-category breakdown for multi-gene loci
    if 'all_candidates_in_locus' in bench.get('triples', [{}])[0]:
        for r in results:
            if r['all_candidates']:
                other_ranks = []
                for cand in r['all_candidates']:
                    if cand != r['causal_gene']:
                        # Find rank of non-causal candidates from VOYAGER
                        for vr in voyager_ranked if r == results[-1] else []:
                            pass
                r['causal_above_distractors'] = r['voyager_hit_top5']
    
    return summary, results


def main():
    benchmarks = {
        "A_NonCanonical": os.path.join(BASE, "data", "benchmark_non_canonical.json"),
        "B_MultiGeneLocus": os.path.join(BASE, "data", "benchmark_multi_gene_locus.json"),
        "C_Hallucination": os.path.join(BASE, "data", "benchmark_hallucination.json"),
    }
    
    all_results = {}
    
    for name, path in benchmarks.items():
        if not os.path.exists(path):
            print(f"SKIP {name}: file not found at {path}")
            continue
        
        print(f"\n{'='*70}")
        print(f"BENCHMARK {name}")
        print(f"{'='*70}")
        
        summary, results = run_benchmark(name, path)
        
        print(f"\n  Summary:")
        print(f"    VOYAGER Top-5 Recall: {summary['voyager_top5_recall']}")
        print(f"    KGWAS Top-5 Recall:   {summary['kgwas_top5_recall']}")
        
        print(f"\n  Per-Triple:")
        for r in results:
            v_rank_s = str(r['voyager_rank']) if r['voyager_rank'] else 'N/A'
            k_rank_s = str(r['kgwas_rank']) if r['kgwas_rank'] else 'N/A'
            l_rank_s = str(r['llm_rank']) if r.get('llm_rank') else '?'
            print(f"    {r['id']} {r['rsid']} → {r['causal_gene'] or '(none)'}")
            print(f"      VOYAGER rank={v_rank_s:>4s} | KGWAS rank={k_rank_s:>4s} | LLM rank={l_rank_s:>4s}")
            print(f"      VOYAGER top5: {r['voyager_top5']}")
            print(f"      KGWAS top5:   {r['kgwas_top_ranked']}")
        
        all_results[name] = {
            'summary': summary,
            'results': results
        }
    
    # Save combined results
    out_path = os.path.join(BASE, "output", "multi_benchmark_results.json")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    
    # Convert to serializable
    serializable = {}
    for name, data in all_results.items():
        serializable[name] = {
            'summary': data['summary'],
            'results': data['results']
        }
    
    with open(out_path, 'w') as f:
        json.dump(serializable, f, indent=2, default=str)
    
    print(f"\n{'='*70}")
    print(f"All benchmark results saved to {out_path}")
    
    # Print comparison table
    print(f"\n{'='*70}")
    print(f"COMPARISON TABLE")
    print(f"{'='*70}")
    print(f"{'Benchmark':<20s} {'VOYAGER':>10s} {'KGWAS':>10s} {'LLM':>10s}")
    print(f"{'-'*50}")
    for name in serializable:
        s = serializable[name]['summary']
        v = s['voyager_top5_recall'].split('=')[-1].strip() if '=' in s['voyager_top5_recall'] else s['voyager_top5_recall']
        k = s['kgwas_top5_recall'].split('=')[-1].strip() if '=' in s['kgwas_top5_recall'] else s['kgwas_top5_recall']
        llm_placeholder = "TBD"
        print(f"{name:<20s} {v:>10s} {k:>10s} {llm_placeholder:>10s}")
    
    return all_results


if __name__ == "__main__":
    main()
