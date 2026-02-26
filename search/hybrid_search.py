from elasticsearch import Elasticsearch
from sentence_transformers import SentenceTransformer
from config import ES_URL, INDEX_NAME
import re
import numpy as np
from typing import List, Dict, Any

es = Elasticsearch(ES_URL)
model = SentenceTransformer("all-MiniLM-L6-v2")

# -----------------------------
# Auto-Discovered Metadata (populated at runtime)
# -----------------------------
_discovered_domains = None
_discovered_law_names = None

def get_index_metadata():
    """Auto-discover domains and law names from indexed documents."""
    global _discovered_domains, _discovered_law_names
    
    if _discovered_domains is not None:
        return _discovered_domains, _discovered_law_names
    
    try:
        # Get unique domains
        domain_agg = es.search(
            index=INDEX_NAME,
            size=0,
            aggs={
                "domains": {
                    "terms": {
                        "field": "domain",
                        "size": 100
                    }
                }
            }
        )
        _discovered_domains = [
            b["key"] for b in domain_agg["aggregations"]["domains"]["buckets"]
        ]
        
        # Get unique law names
        law_agg = es.search(
            index=INDEX_NAME,
            size=0,
            aggs={
                "laws": {
                    "terms": {
                        "field": "law_name",
                        "size": 100
                    }
                }
            }
        )
        _discovered_law_names = [
            b["key"] for b in law_agg["aggregations"]["laws"]["buckets"]
        ]
        
    except Exception as e:
        print(f"⚠️ Could not discover metadata: {e}")
        _discovered_domains = []
        _discovered_law_names = []
    
    return _discovered_domains, _discovered_law_names

# -----------------------------
# Smart Query Expansion (No Manual Ontologies)
# -----------------------------
def extract_citations_from_query(query: str) -> List[str]:
    """Extract potential legal citations from query."""
    citations = []
    
    # Section patterns: "Section 307", "Sec. 420", "S. 302"
    section_patterns = [
        r'(?:section|sec\.?|s\.?)\s*(\d+[A-Za-z]*)',
        r'(\d{2,3})\s*(?:of\s*)?(?:ipc|bns|crpc|bnss)',
        r'(?:ipc|bns|crpc|bnss)\s*(\d{2,3})',
    ]
    
    for pattern in section_patterns:
        matches = re.findall(pattern, query, re.IGNORECASE)
        citations.extend(matches)
    
    return list(set(citations))

def detect_domain_keywords(query: str, domains: List[str]) -> List[str]:
    """Detect which domains the query likely relates to."""
    query_lower = query.lower()
    matched_domains = []
    
    # Common keyword to domain mappings (auto-generated patterns)
    domain_keywords = {
        "workplace": ["labor", "employment", "industrial", "posh"],
        "criminal": ["murder", "theft", "assault", "bail", "arrest", "police", "fir"],
        "civil": ["contract", "property", "tort", "damages"],
        "family": ["marriage", "divorce", "maintenance", "custody", "adoption"],
        "constitutional": ["fundamental rights", "article", "constitution", "writ"],
        "corporate": ["company", "director", "shareholder", "sebi", "mca"],
    }
    
    for domain in domains:
        # Check if domain name appears in query
        if domain.lower().replace("_", " ") in query_lower:
            matched_domains.append(domain)
            continue
        
        # Check keyword mappings
        for keyword, related_domains in domain_keywords.items():
            if keyword in query_lower and domain.lower() in related_domains:
                matched_domains.append(domain)
                break
    
    return list(set(matched_domains))

def expand_query(query: str) -> tuple:
    """Expand query using auto-discovered metadata."""
    domains, law_names = get_index_metadata()
    
    # Extract citations
    citations = extract_citations_from_query(query)
    
    # Detect relevant domains
    matched_domains = detect_domain_keywords(query, domains)
    
    # Build expanded query
    expanded = query
    
    # Add citation context
    for citation in citations:
        expanded += f" section {citation}"
    
    # Add domain context
    for domain in matched_domains:
        expanded += f" {domain.replace('_', ' ')}"
    
    return expanded, citations, matched_domains

# -----------------------------
# MMR (Maximum Marginal Relevance) Reranking
# -----------------------------
def mmr_rerank(
    results: List[Dict],
    query_vector: List[float],
    lambda_param: float = 0.5,
    top_k: int = 10
) -> List[Dict]:
    """
    Maximum Marginal Relevance reranking.
    Balances relevance to query with diversity among selected documents.
    
    lambda_param: 0 = max diversity, 1 = max relevance
    """
    if not results:
        return []
    
    selected = []
    remaining = list(range(len(results)))
    
    # Pre-compute embeddings
    embeddings = []
    for r in results:
        emb = r["_source"].get("embedding", [])
        if emb:
            embeddings.append(np.array(emb))
        else:
            embeddings.append(np.zeros(384))
    
    query_vec = np.array(query_vector)
    
    # Similarity function
    def cosine_sim(a, b):
        norm_a = np.linalg.norm(a)
        norm_b = np.linalg.norm(b)
        if norm_a == 0 or norm_b == 0:
            return 0
        return np.dot(a, b) / (norm_a * norm_b)
    
    # First pick: highest relevance to query
    best_idx = max(remaining, key=lambda i: cosine_sim(embeddings[i], query_vec))
    selected.append(best_idx)
    remaining.remove(best_idx)
    
    # Iteratively pick MMR scores
    while remaining and len(selected) < top_k:
        mmr_scores = {}
        
        for idx in remaining:
            # Relevance to query
            rel = cosine_sim(embeddings[idx], query_vec)
            
            # Max similarity to already selected
            max_sim_selected = max(
                cosine_sim(embeddings[idx], embeddings[s]) 
                for s in selected
            )
            
            # MMR score
            mmr_scores[idx] = lambda_param * rel - (1 - lambda_param) * max_sim_selected
        
        # Pick highest MMR score
        best_idx = max(mmr_scores, key=mmr_scores.get)
        selected.append(best_idx)
        remaining.remove(best_idx)
    
    return [results[i] for i in selected]

# -----------------------------
# Domain-Aware Deduplication
# -----------------------------
def diverse_deduplicate(
    results: List[Dict], 
    max_per_domain: int = 3,
    total_max: int = 10
) -> List[Dict]:
    """Ensure diversity across domains while deduplicating."""
    seen = set()
    domain_counts = {}
    unique = []
    
    for h in results:
        src = h["_source"]
        key = (src.get("law_name", ""), src.get("page", 0))
        domain = src.get("domain", "unknown")
        
        if key in seen:
            continue
        
        # Check domain limit
        if domain_counts.get(domain, 0) >= max_per_domain:
            continue
        
        seen.add(key)
        domain_counts[domain] = domain_counts.get(domain, 0) + 1
        unique.append(h)
        
        if len(unique) >= total_max:
            break
    
    return unique

# -----------------------------
# 🔍 Improved Hybrid Search (No Painless Script)
# -----------------------------
def hybrid_search(query: str, use_mmr: bool = True, mmr_lambda: float = 0.6):
    """
    Hybrid search with auto-expansion, MMR reranking, and domain awareness.
    Avoids Painless scripting to prevent runtime errors.
    """
    
    # Expand query using auto-discovered metadata
    expanded_query, citations, matched_domains = expand_query(query)
    
    # Encode for vector search
    vector = model.encode(expanded_query).tolist()
    
    # Build should clauses for domain matching
    should_clauses = [
        {"match": {"text": {"query": expanded_query, "boost": 2.0}}},
        {"match": {"law_name": {"query": expanded_query, "boost": 1.5}}},
        {"match_phrase": {"text": {"query": expanded_query, "boost": 3.0}}}
    ]
    
    # Add citation matching if citations found
    if citations:
        should_clauses.append(
            {"match": {"citations": {"query": " ".join([f"Section {c}" for c in citations]), "boost": 3.0}}}
        )
    
    # Add domain matching if domains detected
    for domain in matched_domains:
        should_clauses.append(
            {"match": {"domain": {"query": domain, "boost": 1.5}}}
        )
    
    # First stage: Get candidate results using kNN vector search + keyword boost
    # Use a simpler approach: kNN search for semantic similarity
    try:
        # Try kNN search first (requires Elasticsearch 8.x with dense_vector index)
        response = es.search(
            index=INDEX_NAME,
            size=50,
            query={
                "bool": {
                    "should": should_clauses,
                    "filter": [
                        {"exists": {"field": "embedding"}}
                    ]
                }
            },
            knn={
                "field": "embedding",
                "query_vector": vector,
                "k": 50,
                "num_candidates": 100
            }
        )
    except Exception as e:
        # Fallback to standard bool query without kNN
        print(f"⚠️ kNN search failed ({e}), using standard search...")
        response = es.search(
            index=INDEX_NAME,
            size=50,
            query={
                "bool": {
                    "should": should_clauses,
                    "filter": [
                        {"exists": {"field": "embedding"}}
                    ]
                }
            }
        )
    
    hits = response["hits"]["hits"]
    
    if not hits:
        # Fallback: Try broader keyword search
        return fallback_keyword_search(query)
    
    # Re-score in Python: Combine ES score with semantic similarity
    query_vec = np.array(vector)
    rescored_hits = []
    
    for hit in hits:
        src = hit["_source"]
        es_score = hit["_score"]
        
        # Get embedding and compute cosine similarity
        emb = src.get("embedding", [])
        if emb:
            emb_vec = np.array(emb)
            norm_query = np.linalg.norm(query_vec)
            norm_emb = np.linalg.norm(emb_vec)
            if norm_query > 0 and norm_emb > 0:
                semantic_sim = np.dot(query_vec, emb_vec) / (norm_query * norm_emb)
            else:
                semantic_sim = 0
        else:
            semantic_sim = 0
        
        # Combine scores: 60% semantic, 40% keyword
        combined_score = (semantic_sim * 0.6) + (min(es_score / 100, 1.0) * 0.4)
        
        # Boost for citations
        if src.get("citations") and len(src["citations"]) > 0:
            combined_score += 0.1
        
        # Boost for newer laws
        law_name = src.get("law_name", "")
        if "2023" in law_name:
            combined_score += 0.05
        
        # Penalize short chunks
        text = src.get("text", "")
        if len(text) < 150:
            combined_score *= 0.5
        
        hit["_score"] = combined_score
        rescored_hits.append(hit)
    
    # Sort by combined score
    rescored_hits.sort(key=lambda x: x["_score"], reverse=True)
    
    # Second stage: MMR reranking for diversity
    if use_mmr and len(rescored_hits) > 5:
        rescored_hits = mmr_rerank(rescored_hits, vector, lambda_param=mmr_lambda, top_k=25)
    
    # Third stage: Domain-aware deduplication
    final_results = diverse_deduplicate(rescored_hits, max_per_domain=3, total_max=10)
    
    # Log retrieval info for debugging
    print(f"\n🔍 Search Info:")
    print(f"   Original query: {query}")
    print(f"   Expanded query: {expanded_query}")
    print(f"   Citations found: {citations}")
    print(f"   Domains matched: {matched_domains}")
    print(f"   Candidates: {len(hits)}")
    print(f"   Final results: {len(final_results)}")
    
    return final_results

def fallback_keyword_search(query: str) -> List[Dict]:
    """Fallback to pure keyword search when semantic search fails."""
    print("⚠️ Semantic search failed, trying keyword fallback...")
    
    response = es.search(
        index=INDEX_NAME,
        size=10,
        query={
            "multi_match": {
                "query": query,
                "fields": ["text^2", "law_name^1.5", "citations^2"],
                "type": "best_fields"
            }
        }
    )
    
    return response["hits"]["hits"]

# -----------------------------
# Utility: Check retrieval quality
# -----------------------------
def analyze_retrieval(query: str, results: List[Dict]) -> Dict:
    """Analyze retrieval quality for debugging."""
    if not results:
        return {"status": "no_results", "recommendation": "Try fallback search"}
    
    domains = {}
    citations_found = set()
    avg_score = 0
    
    for r in results:
        src = r["_source"]
        domain = src.get("domain", "unknown")
        domains[domain] = domains.get(domain, 0) + 1
        
        citations = src.get("citations", [])
        citations_found.update(citations)
        
        avg_score += r["_score"]
    
    avg_score /= len(results)
    
    return {
        "status": "ok",
        "num_results": len(results),
        "domain_distribution": domains,
        "citations_found": list(citations_found),
        "avg_score": avg_score,
        "diversity_score": len(domains) / len(results) if results else 0
    }
