from search.hybrid_search import hybrid_search
from services.llm import ask_llm_json
import json
import re

def verify_citations(citations: list, context: str) -> dict:
    """
    Verify if cited laws actually exist in the retrieved context.
    Basic fact-checking for citations.
    """
    verification_results = {}
    
    for citation in citations:
        # Clean citation for search
        clean_citation = re.sub(r'[^\w\s]', '', citation).lower()
        
        # Check if citation appears in context
        if clean_citation in context.lower():
            verification_results[citation] = {
                "status": "verified",
                "confidence": "high",
                "note": "Found in legal database"
            }
        else:
            # Try broader search
            search_results = hybrid_search(citation, use_mmr=False)
            if search_results:
                verification_results[citation] = {
                    "status": "verified",
                    "confidence": "medium", 
                    "note": "Found in separate search"
                }
            else:
                verification_results[citation] = {
                    "status": "unverified",
                    "confidence": "low",
                    "note": "Citation not found in database - may be incorrect or fictional"
                }
    
    return verification_results

def judge_case(case_facts: str, petitioner_args: dict, respondent_args: dict) -> dict:
    """
    Evaluate both sides' arguments like a judge.
    Identify loop holes, verify citations, predict outcome.
    """
    
    # Combine all citations for verification
    all_citations = []
    for arg in petitioner_args.get("main_arguments", []):
        all_citations.extend(arg.get("key_citations", []))
    for arg in respondent_args.get("counter_arguments", []):
        all_citations.extend(arg.get("key_citations", []))
    
    # Retrieve comprehensive legal context for verification
    verification_context = ""
    if all_citations:
        citation_query = " ".join(all_citations[:5])  # Top 5 citations
        results = hybrid_search(citation_query, use_mmr=True, mmr_lambda=0.5)
        
        context_parts = []
        for r in results[:4]:
            src = r["_source"]
            context_parts.append(f"[{src.get('law_name')}] {src.get('text', '')[:500]}")
        verification_context = "\n".join(context_parts)
    
    # Verify citations
    citation_verification = verify_citations(list(set(all_citations)), verification_context)
    
    prompt = f"""
You are a DISTRICT JUDGE in an Indian court evaluating arguments from both sides.
Your duty is to impartially assess the legal merits and predict the likely outcome.

CASE FACTS:
{case_facts}

PETITIONER'S ARGUMENTS:
{json.dumps(petitioner_args, indent=2)}

RESPONDENT'S ARGUMENTS:
{json.dumps(respondent_args, indent=2)}

CITATION VERIFICATION DATA:
{json.dumps(citation_verification, indent=2)}

INSTRUCTIONS:
Act as a judge and provide:

1. CITATION VERIFICATION:
   - Which citations are correct vs incorrect
   - Flag any fabricated or misrepresented laws

2. LOOP HOLES ANALYSIS:
   - In petitioner's arguments: What did they miss? What's weak?
   - In respondent's arguments: Where is the defense vulnerable?

3. LEGAL STANDARDS APPLICATION:
   - Balance of probabilities (civil) / beyond reasonable doubt (criminal)
   - Burden of proof analysis
   - Admissibility of evidence

4. COMPARATIVE STRENGTH:
   - Which side has stronger legal basis?
   - Which arguments would survive appeal?

5. PREDICTED OUTCOME:
   - Most likely judgment
   - Relief/penalty quantum estimate
   - Timeline for resolution

6. WINNING STRATEGY:
   - For the WEAKER side: How can they improve their case?
   - Additional evidence needed
   - Better legal arguments to make

Respond in this exact JSON format:
{{
    "case_summary": "Brief neutral summary",
    "citation_audit": {{
        "verified_citations": ["Correct citations"],
        "questionable_citations": ["Potentially wrong citations"],
        "fabrication_risk": "low/medium/high"
    }},
    "loop_holes": {{
        "petitioner_weaknesses": ["What's missing in their case"],
        "respondent_weaknesses": ["Where defense is shaky"],
        "missed_opportunities": ["Arguments neither side made"]
    }},
    "legal_analysis": {{
        "burden_of_proof": "Who must prove what",
        "key_legal_questions": ["Questions court must decide"],
        "applicable_standards": "Preponderance/beyond doubt/etc"
    }},
    "comparative_assessment": {{
        "stronger_side": "petitioner/respondent",
        "petitioner_strength": 75,
        "respondent_strength": 60,
        "decisive_factors": ["Why one side wins"]
    }},
    "predicted_outcome": {{
        "verdict": "Allow/Dismiss/Acquit/Convict/Partial",
        "relief_or_penalty": "What the winner gets",
        "confidence": "high/medium/low",
        "timeline": "Expected resolution time"
    }},
    "improvement_strategy": {{
        "for_petitioner": ["How to strengthen case"],
        "for_respondent": ["How to improve defense"],
        "critical_evidence": ["Documents that would change outcome"]
    }},
    "judicial_notes": "Additional observations from bench"
}}
"""
    
    try:
        response = ask_llm_json(prompt)
        
        # Handle string response (shouldn't happen with new ask_llm_json, but just in case)
        if isinstance(response, str):
            response = json.loads(response)
        
        # If we got a fallback/partial parse from LLM, merge with defaults
        if response.get('_fallback') or response.get('error'):
            print(f"⚠️ Judge agent using fallback merge. Error: {response.get('error', 'Unknown')}")
            partial = response.get('partial_parse', {})
            
            # Build complete response with partial data merged into defaults
            verdict = {
                "case_summary": case_facts[:100] + "...",
                "citation_audit": {
                    "verified_citations": [],
                    "questionable_citations": list(set(all_citations)),
                    "fabrication_risk": "unknown"
                },
                "loop_holes": {
                    "petitioner_weaknesses": ["Unable to analyze"],
                    "respondent_weaknesses": ["Unable to analyze"],
                    "missed_opportunities": []
                },
                "legal_analysis": {
                    "burden_of_proof": "Standard applicable",
                    "key_legal_questions": [],
                    "applicable_standards": "Standard"
                },
                "comparative_assessment": {
                    "stronger_side": partial.get('stronger_side', "undetermined"),
                    "petitioner_strength": int(partial.get('strength_score', petitioner_args.get("strength_score", 50))) if partial.get('strength_score') else petitioner_args.get("strength_score", 50),
                    "respondent_strength": respondent_args.get("strength_score", 50),
                    "decisive_factors": []
                },
                "predicted_outcome": {
                    "verdict": partial.get('verdict', "Requires detailed hearing"),
                    "relief_or_penalty": "To be determined",
                    "confidence": "low",
                    "timeline": "6-12 months typical"
                },
                "improvement_strategy": {
                    "for_petitioner": ["Strengthen evidence"],
                    "for_respondent": ["Find precedents"],
                    "critical_evidence": ["Key documents"]
                },
                "judicial_notes": f"Partial analysis due to LLM parsing issues",
                "citation_verification": citation_verification,
                "_warning": "Partial response due to LLM parsing issues"
            }
        else:
            verdict = response
        
        # Ensure citation_verification is always present
        if "citation_verification" not in verdict:
            verdict["citation_verification"] = citation_verification
        
        # Validate required fields
        if not verdict.get('comparative_assessment', {}).get('stronger_side'):
            verdict.setdefault('comparative_assessment', {})['stronger_side'] = "undetermined"
        if not verdict.get('predicted_outcome', {}).get('verdict'):
            verdict.setdefault('predicted_outcome', {})['verdict'] = "Requires detailed hearing"
            
        return verdict
        
    except Exception as e:
        print(f"⚠️ Judge agent exception: {str(e)}")
        return {
            "case_summary": case_facts[:100] + "...",
            "citation_audit": {
                "verified_citations": [],
                "questionable_citations": list(set(all_citations)),
                "fabrication_risk": "unknown"
            },
            "loop_holes": {
                "petitioner_weaknesses": ["Unable to analyze"],
                "respondent_weaknesses": ["Unable to analyze"],
                "missed_opportunities": []
            },
            "legal_analysis": {
                "burden_of_proof": "Standard applicable",
                "key_legal_questions": [],
                "applicable_standards": "Standard"
            },
            "comparative_assessment": {
                "stronger_side": "undetermined",
                "petitioner_strength": petitioner_args.get("strength_score", 50),
                "respondent_strength": respondent_args.get("strength_score", 50),
                "decisive_factors": []
            },
            "predicted_outcome": {
                "verdict": "Requires detailed hearing",
                "relief_or_penalty": "To be determined",
                "confidence": "low",
                "timeline": "6-12 months typical"
            },
            "improvement_strategy": {
                "for_petitioner": ["Strengthen evidence"],
                "for_respondent": ["Find precedents"],
                "critical_evidence": ["Key documents"]
            },
            "judicial_notes": f"Analysis error: {str(e)}",
            "citation_verification": citation_verification,
            "_error": str(e)
        }
