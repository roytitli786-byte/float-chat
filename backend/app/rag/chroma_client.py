import chromadb
from app.config import settings

COLLECTION_NAME = "floatchat_argo_meta"

_client: chromadb.PersistentClient | None = None


def get_chroma_client() -> chromadb.PersistentClient:
    global _client
    if _client is None:
        _client = chromadb.PersistentClient(path=settings.chroma_persist_dir)
    return _client


def get_argo_collection():
    client = get_chroma_client()
    return client.get_or_create_collection(name=COLLECTION_NAME)