from app.rag.knowledge_base import seed_knowledge_base
from app.rag.chroma_client import get_argo_collection


def retrieve_argo_context(
    query: str,
    n_results: int = 4,
    category: str | None = None,
) -> list[dict]:
    seed_knowledge_base()
    collection = get_argo_collection()

    where_filter = {"category": category} if category else None
    results = collection.query(
        query_texts=[query],
        n_results=n_results,
        where=where_filter,
    )

    ids = results.get("ids", [[]])[0]
    docs = results.get("documents", [[]])[0]
    metas = results.get("metadatas", [[]])[0]
    distances = results.get("distances", [[]])[0]

    items: list[dict] = []
    for idx, doc_text in enumerate(docs):
        items.append({
            "id": ids[idx] if idx < len(ids) else f"doc_{idx}",
            "text": doc_text,
            "metadata": metas[idx] if idx < len(metas) else {},
            "distance": distances[idx] if idx < len(distances) else None,
        })
    return items


def format_context_for_prompt(query: str, n_results: int = 4) -> str:
    chunks = retrieve_argo_context(query=query, n_results=n_results)
    if not chunks:
        return ""
    return "\n".join(f"- [{c['id']}] {c['text']}" for c in chunks)