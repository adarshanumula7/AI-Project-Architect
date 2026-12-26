from __future__ import annotations

from llama_index.core.base.embeddings.base import BaseEmbedding

from data_ingestion import DataIngestionModule, IngestionInput


class _DeterministicFakeEmbedding(BaseEmbedding):
    """Lightweight offline 4-dim embedding for fast unit testing."""

    def __init__(self) -> None:
        super().__init__(model_name="fake-4d")

    @staticmethod
    def _embed(text: str) -> list[float]:
        t = text.lower()
        return [
            float(t.count("auth") + 1),
            float(t.count("faiss") + 1),
            float(t.count("streamlit") + 1),
            1.0,
        ]

    def _get_query_embedding(self, query: str) -> list[float]:
        return self._embed(query)

    async def _aget_query_embedding(self, query: str) -> list[float]:
        return self._embed(query)

    def _get_text_embedding(self, text: str) -> list[float]:
        return self._embed(text)

    def _get_text_embeddings(self, texts: list[str]) -> list[list[float]]:
        return [self._embed(t) for t in texts]


def test_zero_document_bypass_returns_empty() -> None:
    rag = DataIngestionModule(embed_model=_DeterministicFakeEmbedding(), embedding_dim=4)
    assert rag.total_vectors == 0
    assert rag.similarity_search("architecture plan", top_k=5) == []


def test_ingest_deduplicates_and_retrieves_cosine() -> None:
    rag = DataIngestionModule(embed_model=_DeterministicFakeEmbedding(), embedding_dim=4, metric="cosine")
    doc1 = IngestionInput(doc_id="doc_1", text="FAISS vector search with Streamlit session isolation.")
    doc2 = IngestionInput(doc_id="doc_2", text="Auth uses BYOK keys stored only in RAM.")

    added = rag.ingest([doc1, doc2])
    assert added == 2
    assert rag.total_vectors == 2

    # Duplicate doc_id skipped
    assert rag.ingest([doc1]) == 0
    assert rag.total_vectors == 2

    hits = rag.similarity_search("FAISS Streamlit", top_k=2, similarity_cutoff=0.5)
    assert len(hits) >= 1
    assert 0.0 <= hits[0]["score"] <= 1.01