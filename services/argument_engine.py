"""
Legal Case Argument Engine
Orchestrates multi-agent debate: Petitioner → Respondent → Judge
"""

from agents.petitioner_agent import generate_petitioner_arguments
from agents.respondent_agent import generate_respondent_arguments
from agents.judge_agent import judge_case
import json

def generate_case_arguments(case_facts: str, verbose: bool = False) -> dict:
    """
    Generate complete legal case analysis with both sides and judicial evaluation.
    
    Args:
        case_facts: Description of the legal case/scenario
        verbose: Whether to include debug information
    
    Returns:
        Structured case analysis with petitioner, respondent, and judge outputs
    """
    
    print("\n" + "="*60)
    print("⚖️  LEGAL CASE ARGUMENT GENERATOR")
    print("="*60)
    
    # Step 1: Petitioner Arguments (Pro)
    print("\n📝 STEP 1: Generating Petitioner Arguments...")
    petitioner_args = generate_petitioner_arguments(case_facts)
    
    if verbose:
        print(f"   Core Issues: {petitioner_args.get('core_issues', [])}")
        print(f"   Strength Score: {petitioner_args.get('strength_score', 0)}/100")
    
    # Step 2: Respondent Arguments (Con) - with knowledge of petitioner's case
    print("\n📝 STEP 2: Generating Respondent Counter-Arguments...")
    respondent_args = generate_respondent_arguments(case_facts, petitioner_args)
    
    if verbose:
        print(f"   Defense Strategy: {respondent_args.get('defense_strategy', 'N/A')[:50]}...")
        print(f"   Strength Score: {respondent_args.get('strength_score', 0)}/100")
    
    # Step 3: Judicial Evaluation
    print("\n⚖️  STEP 3: Judicial Evaluation...")
    judge_verdict = judge_case(case_facts, petitioner_args, respondent_args)
    
    if verbose:
        print(f"   Predicted Outcome: {judge_verdict.get('predicted_outcome', {}).get('verdict', 'N/A')}")
        print(f"   Stronger Side: {judge_verdict.get('comparative_assessment', {}).get('stronger_side', 'N/A')}")
    
    # Compile final output
    result = {
        "case_facts": case_facts,
        "analysis_metadata": {
            "system": "Multi-Agent Legal Argument Generator",
            "version": "1.0",
            "agents_used": ["petitioner", "respondent", "judge"]
        },
        "petitioner": {
            "role": "Arguments FOR the case",
            "core_issues": petitioner_args.get("core_issues", []),
            "main_arguments": petitioner_args.get("main_arguments", []),
            "supporting_documents": petitioner_args.get("supporting_documents", []),
            "relief_sought": petitioner_args.get("relief_sought", []),
            "strength_score": petitioner_args.get("strength_score", 0),
            "overall_strategy": petitioner_args.get("overall_strategy", "")
        },
        "respondent": {
            "role": "Arguments AGAINST the case",
            "defense_strategy": respondent_args.get("defense_strategy", ""),
            "procedural_objections": respondent_args.get("procedural_objections", []),
            "counter_arguments": respondent_args.get("counter_arguments", []),
            "factual_disputes": respondent_args.get("factual_disputes", []),
            "mitigating_factors": respondent_args.get("mitigating_factors", []),
            "evidence_to_produce": respondent_args.get("evidence_to_produce", []),
            "strength_score": respondent_args.get("strength_score", 0),
            "winning_narrative": respondent_args.get("winning_narrative", "")
        },
        "judicial_evaluation": {
            "role": "Impartial Judicial Assessment",
            "case_summary": judge_verdict.get("case_summary", ""),
            "citation_audit": judge_verdict.get("citation_audit", {}),
            "loop_holes": judge_verdict.get("loop_holes", {}),
            "legal_analysis": judge_verdict.get("legal_analysis", {}),
            "comparative_assessment": judge_verdict.get("comparative_assessment", {}),
            "predicted_outcome": judge_verdict.get("predicted_outcome", {}),
            "improvement_strategy": judge_verdict.get("improvement_strategy", {}),
            "citation_verification": judge_verdict.get("citation_verification", {}),
            "judicial_notes": judge_verdict.get("judicial_notes", "")
        },
        "summary": {
            "total_arguments_petitioner": len(petitioner_args.get("main_arguments", [])),
            "total_counter_arguments_respondent": len(respondent_args.get("counter_arguments", [])),
            "petitioner_strength": petitioner_args.get("strength_score", 0),
            "respondent_strength": respondent_args.get("strength_score", 0),
            "predicted_winner": judge_verdict.get("comparative_assessment", {}).get("stronger_side", "undetermined"),
            "likely_outcome": judge_verdict.get("predicted_outcome", {}).get("verdict", "undetermined"),
            "key_citations_verified": sum(
                1 for v in judge_verdict.get("citation_verification", {}).values() 
                if v.get("status") == "verified"
            ),
            "key_citations_questionable": sum(
                1 for v in judge_verdict.get("citation_verification", {}).values() 
                if v.get("status") == "unverified"
            )
        }
    }
    
    print("\n" + "="*60)
    print("✅ CASE ANALYSIS COMPLETE")
    print("="*60)
    
    return result

def format_case_output(result: dict, format_type: str = "text") -> str:
    """
    Format the case analysis for different output types.
    
    Args:
        result: The case analysis result dictionary
        format_type: "text", "json", "markdown", "html"
    
    Returns:
        Formatted string output
    """
    
    if format_type == "json":
        return json.dumps(result, indent=2, ensure_ascii=False)
    
    elif format_type == "markdown":
        return _format_markdown(result)
    
    elif format_type == "html":
        return _format_html(result)
    
    else:  # text
        return _format_text(result)

def _format_text(result: dict) -> str:
    """Format as readable text."""
    lines = []
    
    lines.append("\n" + "="*70)
    lines.append("LEGAL CASE ANALYSIS REPORT")
    lines.append("="*70)
    
    # Case Facts
    lines.append(f"\n📋 CASE FACTS:")
    lines.append(result["case_facts"])
    
    # Petitioner
    p = result["petitioner"]
    lines.append(f"\n{'='*70}")
    lines.append(f"🟢 PETITIONER (Strength: {p['strength_score']}/100)")
    lines.append(f"{'='*70}")
    lines.append(f"Strategy: {p['overall_strategy']}")
    lines.append(f"\nCore Issues:")
    for issue in p["core_issues"]:
        lines.append(f"  • {issue}")
    
    lines.append(f"\nMain Arguments:")
    for arg in p["main_arguments"]:
        lines.append(f"\n  Argument #{arg.get('argument_number', 0)}: {arg.get('title', 'Untitled')}")
        lines.append(f"    Issue: {arg.get('issue', 'N/A')}")
        lines.append(f"    Rule: {arg.get('rule', 'N/A')[:100]}...")
        lines.append(f"    Key Citations: {', '.join(arg.get('key_citations', []))}")
    
    # Respondent
    r = result["respondent"]
    lines.append(f"\n{'='*70}")
    lines.append(f"🔴 RESPONDENT (Strength: {r['strength_score']}/100)")
    lines.append(f"{'='*70}")
    lines.append(f"Strategy: {r['defense_strategy']}")
    
    lines.append(f"\nCounter-Arguments:")
    for arg in r["counter_arguments"]:
        lines.append(f"\n  Counter #{arg.get('counter_number', 0)}: {arg.get('target', 'General')}")
        lines.append(f"    Challenge: {arg.get('challenge', 'N/A')}")
        lines.append(f"    Defense: {arg.get('defense_rule', 'N/A')[:100]}...")
        lines.append(f"    Key Citations: {', '.join(arg.get('key_citations', []))}")
    
    # Judge
    j = result["judicial_evaluation"]
    po = j.get("predicted_outcome", {})
    ca = j.get("comparative_assessment", {})
    
    lines.append(f"\n{'='*70}")
    lines.append(f"⚖️  JUDICIAL EVALUATION")
    lines.append(f"{'='*70}")
    lines.append(f"Predicted Outcome: {po.get('verdict', 'N/A')}")
    lines.append(f"Confidence: {po.get('confidence', 'N/A')}")
    lines.append(f"Stronger Side: {ca.get('stronger_side', 'N/A').upper()}")
    
    lines.append(f"\nCitation Verification:")
    cv = j.get("citation_verification", {})
    verified = sum(1 for v in cv.values() if v.get("status") == "verified")
    unverified = sum(1 for v in cv.values() if v.get("status") == "unverified")
    lines.append(f"  ✓ Verified: {verified}")
    lines.append(f"  ✗ Unverified: {unverified}")
    
    lines.append(f"\nLoop Holes Found:")
    lh = j.get("loop_holes", {})
    lines.append(f"  Petitioner Weaknesses: {len(lh.get('petitioner_weaknesses', []))}")
    lines.append(f"  Respondent Weaknesses: {len(lh.get('respondent_weaknesses', []))}")
    
    lines.append(f"\nWinning Strategy for Weaker Side:")
    strat = j.get("improvement_strategy", {})
    if ca.get("stronger_side") == "petitioner":
        for tip in strat.get("for_respondent", []):
            lines.append(f"  → {tip}")
    else:
        for tip in strat.get("for_petitioner", []):
            lines.append(f"  → {tip}")
    
    lines.append(f"\n{'='*70}")
    lines.append("END OF REPORT")
    lines.append(f"{'='*70}\n")
    
    return "\n".join(lines)

def _format_markdown(result: dict) -> str:
    """Format as markdown for documentation."""
    # Implementation for markdown export
    return _format_text(result)  # Simplified for now

def _format_html(result: dict) -> str:
    """Format as HTML for web display."""
    # Implementation for HTML frontend
    return _format_text(result)  # Simplified for now
