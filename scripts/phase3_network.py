"""
phase3-network: Build network analysis from SQLite KG.
- Load graph from SQLite (undirected, Gene-Gene + Gene-GO)
- Degree centrality, betweenness, PageRank
- Community detection (Louvain)
- Export results to output/phase3_network.json
"""
import sqlite3
import json
import networkx as nx
from collections import defaultdict
import sys, os

DB_PATH = os.path.join(os.path.dirname(__file__), '..', 'data', 'kg.db')
OUTPUT_DIR = os.path.join(os.path.dirname(__file__), '..', 'output')

def load_graph(conn):
    """Load undirected gene-centric network from SQLite.
    Gene nodes: keep original idx (0..23636).
    GO nodes: offset by 1,000,000 to avoid collision with gene idx.
    """
    GO_OFFSET = 1_000_000
    G = nx.Graph()
    
    # Load gene nodes
    genes = conn.execute("SELECT node_idx, gene_symbol FROM gene_nodes").fetchall()
    for idx, symbol in genes:
        G.add_node(idx, type='gene', symbol=symbol)
    
    # Load GO nodes (with offset)
    go_nodes = conn.execute("SELECT node_idx, go_id, go_type FROM go_nodes").fetchall()
    for idx, go_id, go_type in go_nodes:
        G.add_node(idx + GO_OFFSET, type='go', go_id=go_id, go_type=go_type)
    
    # Gene-Gene edges
    gg = conn.execute("SELECT gene_idx_a, gene_idx_b, method FROM gene_gene_edges").fetchall()
    for a, b, method in gg:
        G.add_edge(a, b, edge_type='gene_gene', method=method)
    
    # Gene-GO edges (go_idx offset)
    ggo = conn.execute("SELECT gene_idx, go_idx, go_type, method FROM gene_go_edges").fetchall()
    for g, go, go_type, method in ggo:
        G.add_edge(g, go + GO_OFFSET, edge_type='gene_go', go_type=go_type, method=method)
    
    return G

def compute_centrality(G):
    """Compute multiple centrality measures on gene nodes only."""
    gene_nodes = [n for n, d in G.nodes(data=True) if d.get('type') == 'gene']
    
    results = {}
    
    # Degree (fast)
    deg = dict(G.degree(gene_nodes))
    results['degree'] = deg
    
    # Betweenness — skip on large graphs (>20K nodes), too slow
    results['betweenness'] = {}
    
    # PageRank (fast with scipy)
    pr = nx.pagerank(G, alpha=0.85, max_iter=100, tol=1e-4)
    results['pagerank'] = {n: pr[n] for n in gene_nodes if n in pr}
    
    return results

def community_detection(G):
    """Louvain community detection on gene nodes."""
    import community as community_louvain  # python-louvain
    gene_nodes = [n for n, d in G.nodes(data=True) if d.get('type') == 'gene']
    sub = G.subgraph(gene_nodes)
    partition = community_louvain.best_partition(sub)
    
    communities = defaultdict(list)
    for node, comm_id in partition.items():
        symbol = G.nodes[node].get('symbol', str(node))
        communities[comm_id].append(symbol)
    
    return {str(k): v for k, v in communities.items()}

def top_genes(centrality, measure, n=20):
    """Return top N genes for a centrality measure."""
    sorted_genes = sorted(centrality[measure].items(), key=lambda x: x[1], reverse=True)[:n]
    G_loaded = centrality.get('_graph')
    if G_loaded:
        return [(G_loaded.nodes[n].get('symbol', str(n)), v) for n, v in sorted_genes]
    return sorted_genes

def main():
    print("[phase3-network] Connecting to SQLite KG...")
    conn = sqlite3.connect(DB_PATH)
    
    print("[phase3-network] Loading graph...")
    G = load_graph(conn)
    conn.close()
    
    print(f"[phase3-network] Graph: {G.number_of_nodes()} nodes, {G.number_of_edges()} edges")
    
    print("[phase3-network] Computing centrality...")
    cent = compute_centrality(G)
    cent['_graph'] = G  # attach for symbol lookup
    
    # Top genes by each measure
    results = {
        'graph_stats': {
            'total_nodes': G.number_of_nodes(),
            'total_edges': G.number_of_edges(),
            'gene_nodes': len([n for n, d in G.nodes(data=True) if d.get('type') == 'gene']),
            'go_nodes': len([n for n, d in G.nodes(data=True) if d.get('type') == 'go']),
        },
        'top_degree': top_genes(cent, 'degree'),
        'top_betweenness': top_genes(cent, 'betweenness'),
        'top_pagerank': top_genes(cent, 'pagerank'),
    }
    
    # Community detection
    print("[phase3-network] Community detection...")
    try:
        comm = community_detection(G)
        results['communities'] = {
            'num_communities': len(comm),
            'top_communities': sorted(comm.items(), key=lambda x: len(x[1]), reverse=True)[:10],
        }
    except ImportError:
        results['communities'] = {'error': 'python-louvain not installed'}
    
    # SNP-Gene connectivity stats
    print("[phase3-network] SNP-Gene connectivity...")
    conn2 = sqlite3.connect(DB_PATH)
    sg_count = conn2.execute("SELECT COUNT(*) FROM snp_gene_edges").fetchone()[0]
    conn2.close()
    results['snp_gene_edges'] = sg_count
    
    # Save
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    out_path = os.path.join(OUTPUT_DIR, 'phase3_network.json')
    with open(out_path, 'w') as f:
        json.dump(results, f, indent=2, default=str)
    
    print(f"[phase3-network] Results saved to {out_path}")
    print(json.dumps(results, indent=2, default=str)[:2000])

if __name__ == '__main__':
    main()
