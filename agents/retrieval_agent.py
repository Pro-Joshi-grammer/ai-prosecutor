from search.hybrid_search import hybrid_search, analyze_retrieval
from services.llm import ask_llm

def retrieve_law(query, min_context_quality: float = 0.3):
    """
    Retrieve legal context with quality filtering and smart context building.
    
    Args:
        query: User's legal question
        min_context_quality: Minimum quality threshold (0-1)
    
    Returns:
        LLM response or quality warning
    """
    
    # Get search results with MMR reranking
    results = hybrid_search(query, use_mmr=True, mmr_lambda=0.6)
    
    if not results:
        return "⚠️ No results found in legal database."
    
    # Analyze retrieval quality
    quality_report = analyze_retrieval(query, results)
    print(f"\n📊 Retrieval Quality: {quality_report}")
    
    # Check if we have diverse, high-quality results
    if quality_report.get('diversity_score', 0) < min_context_quality:
        print(f"⚠️ Warning: Low diversity in results ({quality_report['diversity_score']:.2f})")
    
    # Smart context building with relevance filtering
    context_parts = []
    total_tokens = 0
    max_tokens = 3000  # Approximate token limit for context
    
    for i, r in enumerate(results[:6]):  # Increased from 5 to 6
        src = r["_source"]
        text = src.get("text", "").strip()
        
        # Skip low-quality chunks
        if len(text) < 100:  # Too short, likely incomplete
            continue
        
        # Skip repetitive content (simple check)
        is_duplicate = any(
            _is_similar(text, existing) 
            for existing in context_parts
        )
        if is_duplicate:
            continue
        
        # Add metadata header for each chunk
        header = f"[Source: {src.get('law_name', 'Unknown')} | Page: {src.get('page', 'N/A')} | Domain: {src.get('domain', 'Unknown')}]"
        chunk_with_header = f"{header}\n{text}"
        
        # Check token budget
        chunk_tokens = len(chunk_with_header.split())  # Rough estimate
        if total_tokens + chunk_tokens > max_tokens:
            break
        
        context_parts.append(chunk_with_header)
        total_tokens += chunk_tokens
    
    if not context_parts:
        return "⚠️ No relevant legal context found after filtering."
    
    # Build final context
    context = "\n\n---\n\n".join(context_parts)
    
    print(f"\n🔎 CONTEXT SENT TO LLM ({len(context_parts)} chunks, ~{total_tokens} tokens):\n")
    preview = context[:1500] + "..." if len(context) > 1500 else context
    print(preview)
    
    # TRUE RAG response with quality context
    answer = ask_llm(context, query)
    
    return answer

def _is_similar(text1: str, text2: str, threshold: float = 0.7) -> bool:
    """
    Simple similarity check to avoid duplicate content in context.
    Uses Jaccard similarity on word sets.
    """
    words1 = set(text1.lower().split())
    words2 = set(text2.lower().split())
    
    if not words1 or not words2:
        return False
    
    intersection = words1 & words2
    union = words1 | words2
    
    similarity = len(intersection) / len(union)
    return similarity > threshold
