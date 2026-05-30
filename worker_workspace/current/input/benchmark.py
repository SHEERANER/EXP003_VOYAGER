"""
benchmark.py — VOYAGER vs KGWAS comparative benchmark on gold standard triples.

Runs Layer 1 Variant→Gene Agent (without hardcoded hints) and compares against
KGWAS disease critical network baseline using top-K gene recall metrics.
"""
import sys, os, json, sqlite3

BASE = '/data/zhangshichen/jiuxing/research/experiments/EXP003_VOYAGER'
sys.path.insert(0, f'{BASE}/scripts')
from layer1_variant_gene import Layer1VariantGeneAgent

DB_PATH = f'{BASE}/data/kg.db'
GOLD_PATH = f'{BASE}/data/gold_standard.json'


def kgwas_baseline(rsid: str, disease: str, causal_gene: str)-> dict:
    """
    KGWAS baseline: query snp_gene_edges only + PPI 1-hop.
    Simple baseline: rank by edge count from snp_gene_edges + gene_gene_edges.
    """
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()

    import collections
    scores = collections.defaultdict(float)

    # Direct SNP->Gene edges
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

    # 1-hop PPI from direct genes
    direct_genes = list(scores.keys())
    for dg in direct_genes:
        c.execute("""
            SELECT g2.gene_symbol
            FROM gene_gene_edges e
            JOIN gene_nodes g1 ON e.gene_idx_a = g1.node_idx
            JOIN gene_nodes g2 ON e.gene_idx_b = g2.node_idx
            WHERE g1.gene_symbol = ?
            UNION
            SELECT g1.gene_symbol
            FROM gene_gene_edges e
            JOIN gene_nodes g1 ON e.gene_idx_a = g1.node_idx
            JOIN gene_nodes g2 ON e.gene_idx_b = g2.node_idx
            WHERE g2.gene_symbol = ?
        """, (dg, dg))
        for row in c.fetchall():
            ng = row['gene_symbol']
            if ng not in scores:
                scores[ng] += 0.5  # PPI weight

    ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)
    causal_rank = None
    for i, (gene, score) in enumerate(ranked):
        if gene == causal_gene:
            causal_rank = i + 1
            break

    conn.close()
    return {
        'causal_rank': causal_rank,
        'total_candidates': len(ranked),
        'hit_top10': causal_rank is not None and causal_rank <= 10,
    }


def run_benchmark():
    agent = Layer1VariantGeneAgent()
    with open(GOLD_PATH) as f:
        gold = json.load(f)

    print("=" * 70)
    print("VOYAGER vs KGWAS — Layer 1 Variant→Gene Comparative Benchmark")
    print("=" * 70)

    results = []
    for triple in gold['triples']:
        rsid = triple['rsid']
        disease = triple['disease']
        causal = triple['causal_gene']

        # VOYAGER
        ranked = agent.rank_genes(rsid, disease, top_k=15)
        voyager_rank = None
        for r in ranked:
            if r['gene'] == causal:
                voyager_rank = r['rank']
                break

        # KGWAS
        kgwas = kgwas_baseline(rsid, disease, causal)

        result = {
            'id': triple['id'],
            'rsid': rsid,
            'disease': disease,
            'causal_gene': causal,
            'voyager_rank': voyager_rank,
            'voyager_hit_top10': voyager_rank is not None and voyager_rank <= 10,
            'kgwas_rank': kgwas['causal_rank'],
            'kgwas_hit_top10': kgwas['hit_top10'],
            'voyager_delta': (kgwas['causal_rank'] or 999) - (voyager_rank or 999),
        }
        results.append(result)

        v_rank_str = str(voyager_rank) if voyager_rank else 'N/A'
        k_rank_str = str(kgwas['causal_rank']) if kgwas['causal_rank'] else 'N/A'
        print(f"  {triple['id']} {rsid} → {causal}")
        print(f"    VOYAGER rank={v_rank_str:>4s} │ KGWAS rank={k_rank_str:>4s}")

    # Summary metrics
    v_hits = sum(1 for r in results if r['voyager_hit_top10'])
    k_hits = sum(1 for r in results if r['kgwas_hit_top10'])
    total = len(results)

    print(f"\n{'=' * 70}")
    print(f"SUMMARY (Top-10 Recall)")
    print(f"  VOYAGER: {v_hits}/{total} = {v_hits/total:.2f}")
    print(f"  KGWAS:   {k_hits}/{total} = {k_hits/total:.2f}")
    print(f"  Target:  0.70")
    print(f"  VOYAGER: {'✓ PASS' if v_hits/total >= 0.7 else '✗ BELOW TARGET'}")

    # Per-category breakdown
    direct_triples = [r for r in results if r['kgwas_rank'] is not None]
    ppi_only_triples = [r for r in results if r['kgwas_rank'] is None]

    print(f"\nCategory Breakdown:")
    print(f"  Direct-edge triples (n={len(direct_triples)}):")
    if direct_triples:
        v_direct = sum(1 for r in direct_triples if r['voyager_hit_top10'])
        print(f"    VOYAGER recall: {v_direct}/{len(direct_triples)} = {v_direct/max(len(direct_triples),1):.2f}")
    print(f"  PPI-only triples (n={len(ppi_only_triples)}):")
    if ppi_only_triples:
        v_ppi = sum(1 for r in ppi_only_triples if r['voyager_hit_top10'])
        print(f"    VOYAGER recall: {v_ppi}/{len(ppi_only_triples)} = {v_ppi/max(len(ppi_only_triples),1):.2f}")

    # MRR
    v_mrr = sum(1.0 / min(r['voyager_rank'] or 999, 1000) for r in results if r['voyager_rank']) / total
    k_mrr = sum(1.0 / min(r['kgwas_rank'] or 999, 1000) for r in results if r['kgwas_rank']) / total
    print(f"\n  MRR: VOYAGER={v_mrr:.3f} │ KGWAS={k_mrr:.3f}")

    # Save
    out_path = f'{BASE}/output/benchmark_comparison.json'
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, 'w') as f:
        json.dump({
            'benchmark': 'voyager_vs_kgwas_layer1',
            'top_k': 10,
            'total_triples': total,
            'voyager': {'recall': v_hits/total, 'hits': v_hits, 'mrr': round(v_mrr, 4)},
            'kgwas': {'recall': k_hits/total, 'hits': k_hits, 'mrr': round(k_mrr, 4)},
            'results': results,
        }, f, indent=2)
    print(f"\nResults saved to {out_path}")

    agent.close()
    return v_hits / total


if __name__ == '__main__':
    run_benchmark()
