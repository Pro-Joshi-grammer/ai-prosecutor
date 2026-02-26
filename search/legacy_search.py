from elasticsearch import Elasticsearch
from config import ES_URL, INDEX_NAME

es=Elasticsearch(ES_URL)

def legacy_search(query):
    return es.search(
        index=INDEX_NAME,
        size=8,
        query={"match":{"text":query}}
    )["hits"]["hits"]
