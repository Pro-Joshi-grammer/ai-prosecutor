from search.hybrid_search import hybrid_search, analyze_retrieval
from services.llm import ask_llm_json
import json

def generate_respondent_arguments(case_facts: str, petitioner_args: dict = None) -> dict:
    """
    Generate strongest legal arguments AGAINST the petitioner.
    Finds weaknesses, technicalities, and opposing precedents.
    """
    
    # Retrieve relevant legal context (broader search for defense)
    # Search for exceptions, defenses, and opposing provisions
    defense_query = f"{case_facts} defense exception limitation not applicable"
    results = hybrid_search(defense_query, use_mmr=True, mmr_lambda=0.6)
    
    if not results:
        results = hybrid_search(case_facts, use_mmr=True, mmr_lambda=0.6)
    
    if not results:
        return {
            "error": "No relevant legal context found",
            "counter_arguments": [],
            "citations": [],
            "strength_score": 0
        }
    
    # Build enriched context
    context_parts = []
    for r in results[:6]:
        src = r["_source"]
        header = f"[Law: {src.get('law_name', 'Unknown')} | Domain: {src.get('domain', 'Unknown')} | Citations: {', '.join(src.get('citations', ['None']))}]"
        context_parts.append(f"{header}\n{src.get('text', '')}")
    
    context = "\n\n---\n\n".join(context_parts)
    
    # Include petitioner's arguments if available for targeted rebuttal
    petitioner_context = ""
    if petitioner_args:
        petitioner_context = f"""
PETITIONER'S CLAIMS TO REBUT:
{json.dumps(petitioner_args, indent=2)}

Identify specific weaknesses in each argument above.
"""
    
    prompt = f"""
You are a senior advocate representing the RESPONDENT/DEFENDANT in an Indian court.
Your goal is to defeat the petitioner's case by finding:
- Legal technicalities
- Factual inconsistencies
- Exceptions and limitations to cited laws
- Opposing precedents
- Procedural defects

CASE FACTS:
{case_facts}

{petitioner_context}

RELEVANT LEGAL PROVISIONS (including defenses and exceptions):
{context}

INSTRUCTIONS:
Generate counter-arguments following this structure:

1. IDENTIFY WEAKNESSES in petitioner's case
2. For each counter-argument:
   - Challenge: What aspect of petitioner's case is weak?
   - Defense: Which law/exception/procedural rule protects respondent?
   - Rebuttal: How do facts actually favor respondent?
   - Precedent: Cases where similar claims were rejected

3. Find:
   - Statutory exceptions (e.g., "except where...", "unless...")
   - Procedural defects (limitation, jurisdiction, locus standi)
   - Factual disputes (alternative interpretation of events)
   - Mitigating circumstances

4. Provide STRENGTH SCORE (0-100) for defense

Respond in this exact JSON format:
{{
    "defense_strategy": "Overall approach to defeat the case",
    "procedural_objections": [
        {{
            "objection": "Technical defect",
            "basis": "Legal provision",
            "impact": "Case dismissal/acquittal possible?"
        }}
    ],
    "counter_arguments": [
        {{
            "counter_number": 1,
            "target": "Which petitioner claim this rebuts",
            "challenge": "Why petitioner's argument fails",
            "defense_rule": "Protective law/exception with CITATIONS",
            "factual_rebuttal": "Alternative facts interpretation",
            "key_citations": ["Section X exception", "Article Y limitation"],
            "opposing_precedents": ["Cases respondent can rely on"]
        }}
    ],
    "factual_disputes": ["Alternative version of events"],
    "mitigating_factors": ["Why penalty should be minimal"],
    "evidence_to_produce": ["Documents/witnesses for defense"],
    "strength_score": 75,
    "winning_narrative": "One-paragraph story why respondent wins"
}}
"""
    
    try:
        response = ask_llm_json(prompt)
        
        # Handle string response (shouldn't happen with new ask_llm_json, but just in case)
        if isinstance(response, str):
            response = json.loads(response)
        
        # If we got a fallback/partial parse from LLM, merge with defaults
        if response.get('_fallback') or response.get('error'):
            print(f"⚠️ Respondent agent using fallback merge. Error: {response.get('error', 'Unknown')}")
            partial = response.get('partial_parse', {})
            
            # Build complete response with partial data merged into defaults
            return {
                "defense_strategy": partial.get('defense_strategy', "Challenge legal basis and factual accuracy"),
                "procedural_objections": [],
                "counter_arguments": [{
                    "counter_number": 1,
                    "target": "Primary claim",
                    "challenge": "Insufficient evidence or legal basis",
                    "defense_rule": "Burden of proof on petitioner",
                    "factual_rebuttal": "Alternative interpretation",
                    "key_citations": partial.get('key_citations', ["See legal context"]),
                    "opposing_precedents": []
                }],
                "factual_disputes": ["Disputed version of events"],
                "mitigating_factors": ["Good faith, lack of intent"],
                "evidence_to_produce": ["Defense evidence"],
                "strength_score": int(partial.get('strength_score', 60)) if partial.get('strength_score') else 60,
                "winning_narrative": partial.get('winning_narrative', "Respondent acted lawfully and in good faith"),
                "_warning": "Partial response due to LLM parsing issues"
            }
        
        # Validate required fields
        if not response.get('strength_score'):
            response['strength_score'] = 60
        if not response.get('defense_strategy'):
            response['defense_strategy'] = "Challenge legal basis and factual accuracy"
        if not response.get('winning_narrative'):
            response['winning_narrative'] = "Respondent acted lawfully and in good faith"
            
        return response
        
    except Exception as e:
        print(f"⚠️ Respondent agent exception: {str(e)}")
        return {
            "defense_strategy": "Challenge legal basis and factual accuracy",
            "procedural_objections": [],
            "counter_arguments": [{
                "counter_number": 1,
                "target": "Primary claim",
                "challenge": "Insufficient evidence or legal basis",
                "defense_rule": "Burden of proof on petitioner",
                "factual_rebuttal": "Alternative interpretation",
                "key_citations": ["See retrieved context"],
                "opposing_precedents": []
            }],
            "factual_disputes": ["Disputed version of events"],
            "mitigating_factors": ["Good faith, lack of intent"],
            "evidence_to_produce": ["Defense evidence"],
            "strength_score": 60,
            "winning_narrative": "Respondent acted lawfully and in good faith",
            "_error": str(e)
        }
