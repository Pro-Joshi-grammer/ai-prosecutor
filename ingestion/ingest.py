import pdfplumber
import os
import time
import re
from elasticsearch import Elasticsearch, helpers
from sentence_transformers import SentenceTransformer

# -------------------------------
# Elasticsearch connection
# -------------------------------
es = Elasticsearch(
    "http://localhost:9200",
    request_timeout=60,
    retry_on_timeout=True,
    max_retries=5,
)

INDEX_NAME = "legal_kb"

# -------------------------------
# Create index if missing
# -------------------------------
def create_index():
    if es.indices.exists(index=INDEX_NAME):
        return

    print("🆕 Creating index...")

    es.indices.create(
        index=INDEX_NAME,
        mappings={
            "properties": {
                "text": {"type": "text"},
                "law_name": {"type": "keyword"},
                "domain": {"type": "keyword"},
                "page": {"type": "integer"},
                "citations": {"type": "keyword"},
                "embedding": {
                    "type": "dense_vector",
                    "dims": 384,
                    "index": True,
                    "similarity": "cosine",
                },
            }
        },
    )

create_index()

# -------------------------------
# Load embedding model
# -------------------------------
model = SentenceTransformer("all-MiniLM-L6-v2")

# -------------------------------
# CONFIG
# -------------------------------
PDF_FOLDER = "legal_KB"
CHUNK_SIZE = 200
OVERLAP_SIZE = 50   # ✅ NEW (overlap improves semantic recall)
SLEEP_TIME = 0.005

if not os.path.exists(PDF_FOLDER):
    print(f"❌ Folder not found: {PDF_FOLDER}")
    exit()

# -------------------------------
# Check if file already indexed
# -------------------------------
def is_file_indexed(filename):
    try:
        res = es.search(
            index=INDEX_NAME,
            size=1,
            query={"term": {"law_name.keyword": filename}},
        )
        return res["hits"]["total"]["value"] > 0
    except:
        return False

# -------------------------------
# Extract text per page
# -------------------------------
def extract_pages(pdf_path):
    pages = []
    try:
        with pdfplumber.open(pdf_path) as pdf:
            for i, page in enumerate(pdf.pages):
                text = page.extract_text()

                if text:
                    upper = text.upper()

                    if any(x in upper for x in [
                        "GAZETTE",
                        "CONTENTS",
                        "ARRANGEMENT OF SECTIONS"
                    ]):
                        continue

                    # ✅ FIX: append pages (previously missing)
                    pages.append((i + 1, text))

    except Exception as e:
        print(f"⚠️ Error reading {pdf_path}: {e}")

    return pages

# -------------------------------
# Chunk text WITH overlap
# -------------------------------
def chunk_text(text, size=CHUNK_SIZE, overlap=OVERLAP_SIZE):
    words = text.split()
    step = size - overlap

    for i in range(0, len(words), step):
        yield " ".join(words[i:i + size])

# -------------------------------
# Extract citations
# -------------------------------
def extract_citations(text):
    citations = set()

    patterns = [
        r'Section\s+\d+[A-Za-z\-]*',
        r'Sec\.?\s*\d+[A-Za-z\-]*',
        r'S\.\s*\d+[A-Za-z\-]*',
        r'Article\s+\d+[A-Za-z\-]*',
        r'Art\.?\s*\d+[A-Za-z\-]*',
        r's\.\s*\d+',
        r'\b\d{1,3}[A-Za-z]?\.',
        r'\(\d{1,3}[A-Za-z]?\)'
    ]

    for p in patterns:
        matches = re.findall(p, text, re.IGNORECASE)
        citations.update(m.strip() for m in matches)

    return list(citations) if citations else ["Not specified"]

# -------------------------------
# Bulk generator
# -------------------------------
def generate_actions():

    total_chunks = 0
    processed_files = 0

    for root, _, files in os.walk(PDF_FOLDER):

        print(f"\n📂 Folder: {root}")

        for file in files:

            if not file.lower().endswith(".pdf"):
                continue

            if is_file_indexed(file):
                print(f"⏭ Skipping: {file}")
                continue

            path = os.path.join(root, file)
            print(f"📄 Processing: {file}")
            processed_files += 1

            pages = extract_pages(path)

            for page_number, page_text in pages:

                for chunk in chunk_text(page_text):

                    # ✅ NEW: enriched text improves embedding quality
                    enriched_text = (
                        f"Law: {file} | "
                        f"Domain: {os.path.basename(root)} | "
                        f"Page: {page_number} | "
                        f"Content: {chunk}"
                    )

                    vector = model.encode(enriched_text).tolist()

                    doc_id = f"{file}_{page_number}_{abs(hash(chunk))}"

                    yield {
                        "_index": INDEX_NAME,
                        "_id": doc_id,
                        "_source": {
                            "text": chunk,
                            "law_name": file,
                            "domain": os.path.basename(root),
                            "page": page_number,
                            "citations": extract_citations(chunk),
                            "embedding": vector,
                        },
                    }

                    total_chunks += 1
                    time.sleep(SLEEP_TIME)

    print(f"\n📊 Files processed: {processed_files}")
    print(f"📊 Chunks indexed: {total_chunks}")

# -------------------------------
# Start ingestion
# -------------------------------
print("\n🚀 Smart ingestion started...\n")

helpers.bulk(es, generate_actions(), request_timeout=120)

print("\n✅ Ingestion finished\n")