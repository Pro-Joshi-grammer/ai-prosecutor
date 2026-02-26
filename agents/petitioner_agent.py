from search.hybrid_search import hybrid_search, analyze_retrieval
from services.llm import ask_llm_json
import json

def generate_petitioner_arguments(case_facts: str) -> dict:
    """
    Generate strongest legal arguments IN FAVOR of the petitioner/plaintiff.
    Structures arguments as: Issue → Law → Application → Conclusion
    """
    
    # Retrieve relevant legal context
    results = hybrid_search(case_facts, use_mmr=True, mmr_lambda=0.7)
    
    if not results:
        return {
            "error": "No relevant legal context found",
            "arguments": [],
            "citations": [],
            "strength_score": 0
        }
    
    # Build enriched context with metadata
    context_parts = []
    for r in results[:6]:
        src = r["_source"]
        header = f"[Law: {src.get('law_name', 'Unknown')} | Domain: {src.get('domain', 'Unknown')} | Citations: {', '.join(src.get('citations', ['None']))}]"
        context_parts.append(f"{header}\n{src.get('text', '')}")
    
    context = "\n\n---\n\n".join(context_parts)
    
    # Prompt for structured legal arguments
    prompt = f"""
You are a senior advocate representing the PETITIONER/PLAINTIFF in an Indian court.
Your goal is to build the STRONGEST possible legal case IN FAVOR of your client.

CASE FACTS:
{case_facts}

RELEVANT LEGAL PROVISIONS:
{context}

INSTRUCTIONS:
Generate a structured legal argument with the following format:

1. IDENTIFY THE CORE LEGAL ISSUE(S)
2. For each argument, follow IRAC structure:
   - Issue: What legal question needs resolution?
   - Rule: Which law/section/precedent applies? (CITE EXACT SECTIONS)
   - Application: How does the law apply to these facts?
   - Conclusion: Why should the court rule in your favor?

3. Cite specific:
   - Constitutional provisions (Articles)
   - Statutory sections (IPC, CrPC, Evidence Act, etc.)
   - Landmark judgments (with case names if known)
   - Legal precedents

4. Address potential weaknesses proactively

5. Provide a STRENGTH SCORE (0-100) for the overall case

Respond in this exact JSON format:
{{
    "core_issues": ["issue 1", "issue 2"],
    "main_arguments": [
        {{
            "argument_number": 1,
            "title": "Brief title",
            "issue": "Legal issue",
            "rule": "Applicable law with EXACT citations",
            "application": "How law applies to facts",
            "conclusion": "Why petitioner wins on this point",
            "key_citations": ["Section X", "Article Y", "Case Name"],
            "precedents": ["Relevant case law"]
        }}
    ],
    "supporting_documents": ["What evidence to produce"],
    "relief_sought": ["Specific prayers to court"],
    "strength_score": 85,
    "overall_strategy": "Summary of winning approach"
}}
"""
    
    try:
        response = ask_llm_json(prompt)
        
        # Handle string response (shouldn't happen with new ask_llm_json, but just in case)
        if isinstance(response, str):
            response = json.loads(response)
        
        # If we got a fallback/partial parse from LLM, merge with defaults
        if response.get('_fallback') or response.get('error'):
            print(f"⚠️ Petitioner agent using fallback merge. Error: {response.get('error', 'Unknown')}")
            partial = response.get('partial_parse', {})
            
            # Build complete response with partial data merged into defaults
            return {
                "core_issues": partial.get('core_issues', ["Legal rights violation identified"]),
                "main_arguments": [{
                    "argument_number": 1,
                    "title": "Primary Legal Claim",
                    "issue": "Whether the facts constitute a legal violation",
                    "rule": "Relevant legal provisions apply",
                    "application": f"Applying law to: {case_facts[:100]}...",
                    "conclusion": "Petitioner entitled to relief",
                    "key_citations": partial.get('key_citations', ["See legal context"]),
                    "precedents": []
                }],
                "supporting_documents": ["Evidence to be submitted"],
                "relief_sought": ["Appropriate legal remedy"],
                "strength_score": int(partial.get('strength_score', 70)) if partial.get('strength_score') else 70,
                "overall_strategy": partial.get('overall_strategy', "Build case on statutory violations"),
                "_warning": "Partial response due to LLM parsing issues"
            }
        
        # Validate required fields
        if not response.get('strength_score'):
            response['strength_score'] = 70
        if not response.get('core_issues'):
            response['core_issues'] = ["Legal rights violation identified"]
        if not response.get('overall_strategy'):
            response['overall_strategy'] = "Build case on statutory violations"
            
        return response
        
    except Exception as e:
        print(f"⚠️ Petitioner agent exception: {str(e)}")
        # Fallback structured response
        return {
            "core_issues": ["Legal rights violation identified in case"],
            "main_arguments": [{
                "argument_number": 1,
                "title": "Primary Legal Claim",
                "issue": "Whether the facts constitute a legal violation",
                "rule": "Relevant legal provisions from retrieved context",
                "application": f"Applying law to: {case_facts[:100]}...",
                "conclusion": "Petitioner entitled to relief",
                "key_citations": ["See retrieved legal context"],
                "precedents": []
            }],
            "supporting_documents": ["Evidence to be submitted"],
            "relief_sought": ["Appropriate legal remedy"],
            "strength_score": 70,
            "overall_strategy": "Build case on statutory violations",
            "_error": str(e)
        }
