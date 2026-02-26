import re

def extract_citations(text):
    citations = set()

    patterns = [
        r'Section\s+\d+[A-Za-z\-]*',
        r'Article\s+\d+[A-Za-z\-]*',
        r'\b\d+[A-Za-z\-]*\.',
        r'\(\d+[A-Za-z\-]*\)',
        r's\.\s*\d+',
    ]

    for p in patterns:
        matches = re.findall(p, text, re.IGNORECASE)
        citations.update(matches)

    filtered = [c for c in citations if len(c) > 2]
    return filtered if filtered else ["Not specified"]
