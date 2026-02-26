from sentence_transformers import SentenceTransformer
from elasticsearch import Elasticsearch
from utils.text_utils import chunk_text
from utils.citation_extractor import extract_citations
import pdfplumber, os
from config import ES_URL, INDEX_NAME

es=Elasticsearch(ES_URL)
model=SentenceTransformer("all-MiniLM-L6-v2")

def ingest_uploaded_file(filepath):
    with pdfplumber.open(filepath) as pdf:
        for i,page in enumerate(pdf.pages):
            text=page.extract_text()
            if not text:
                continue

            for chunk in chunk_text(text):
                vector=model.encode(chunk).tolist()

                es.index(index=INDEX_NAME, document={
                    "text":chunk,
                    "law_name":os.path.basename(filepath),
                    "domain":"user_upload",
                    "page":i+1,
                    "citations":extract_citations(chunk),
                    "embedding":vector
                })
