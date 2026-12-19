from __future__ import annotations

from typing import TYPE_CHECKING, Any

import chromadb

from app.config import settings

if TYPE_CHECKING:
    from chromadb.api import ClientAPI

COLLECTION_NAME = "floatchat_argo_meta"

_client: ClientAPI | None = None


def get_chroma_client() -> Any:
    global _client
    if _client is None:
        _client = chromadb.PersistentClient(path=settings.chroma_persist_dir)
    return _client


def get_argo_collection() -> Any:
    client = get_chroma_client()
    return client.get_or_create_collection(name=COLLECTION_NAME)