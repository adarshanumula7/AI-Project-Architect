from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Sequence

import faiss
import numpy as np
from llama_index.core import Document, StorageContext, VectorStoreIndex
from llama_index.core.base.embeddings.base import BaseEmbedding
from llama_index.core.node_parser import SentenceSplitter
from llama_index.core.retrievers import VectorIndexRetriever
from llama_index.core.schema import BaseNode, NodeWithScore, QueryBundle
from llama_index.vector_stores.faiss import FaissVectorStore


def _l2_normalize(vector: list[float]) -> list[float]:
    arr = np.asarray(vector, dtype=np.float32)
    norm = float(np.linalg.norm(arr))
    if norm == 0.0:
        return arr.tolist()
    return (arr / norm).tolist()


class _NormalizedEmbeddingProxy(BaseEmbedding):
    """Wraps any BaseEmbedding to guarantee L2-normalized vectors for cosine similarity."""

    _inner: BaseEmbedding

    def __init__(self, inner: BaseEmbedding) -> None:
        super().__init__(model_name=getattr(inner, "model_name", "normalized-proxy"))
        self._inner = inner

    def _get_query_embedding(self, query: str) -> list[float]:
        return _l2_normalize(self._inner.get_query_embedding(query))

    async def _aget_query_embedding(self, query: str) -> list[float]:
        return _l2_normalize(await self._inner.aget_query_embedding(query))

    def _get_text_embedding(self, text: str) -> list[float]:
        return _l2_normalize(self._inner.get_text_embedding(text))

    def _get_text_embeddings(self, texts: list[str]) -> list[list[float]]:
        return [_l2_normalize(vec) for vec in self._inner.get_text_embedding_batch(texts)]


@dataclass
class IngestionInput:
    """Represents a user-attached document (either raw text or a file path)."""

    doc_id: str
    text: str | None = None
    file_path: str | Path | None = None
    metadata: dict[str, Any] | None = None

    def to_document(self) -> Document:
        meta = dict(self.metadata or {})
        meta["doc_id"] = self.doc_id

        if self.text is not None:
            return Document(text=self.text, metadata=meta, id_=self.doc_id)

        if self.file_path is not None:
            path = Path(self.file_path)
            content = path.read_text(encoding="utf-8")
            meta.setdefault("source", str(path))
            return Document(text=content, metadata=meta, id_=self.doc_id)

        raise ValueError(f"IngestionInput '{self.doc_id}' must provide either text or file_path.")


class DataIngestionModule:
    """
    Session-scoped RAG engine:
    - Does NOT mutate global LlamaIndex Settings or load embeddings at import time.
    - Supports cosine L2-normalization, duplicate doc_id skipping, and 0-doc bypass.
    """

    def __init__(
        self,
        embed_model: BaseEmbedding,
        embedding_dim: int = 384,
        chunk_size: int = 256,
        chunk_overlap: int = 32,
        metric: str = "cosine",
    ) -> None:
        if embedding_dim <= 0:
            raise ValueError("embedding_dim must be a positive integer.")

        self.metric = metric.lower()
        self.raw_embed_model = embed_model
        self.embed_model: BaseEmbedding = (
            _NormalizedEmbeddingProxy(embed_model) if self.metric == "cosine" else embed_model
        )
        self.embedding_dim = embedding_dim
        self.node_parser = SentenceSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
        )

        faiss_index = self._create_faiss_index(embedding_dim=embedding_dim, metric=self.metric)
        self.vector_store = FaissVectorStore(faiss_index=faiss_index)
        self.storage_context = StorageContext.from_defaults(vector_store=self.vector_store)

        self.nodes: list[BaseNode] = []
        self.ingested_doc_ids: set[str] = set()
        self.index: VectorStoreIndex | None = None

    @staticmethod
    def _create_faiss_index(embedding_dim: int, metric: str) -> faiss.Index:
        normalized = metric.lower()
        if normalized == "l2":
            return faiss.IndexFlatL2(embedding_dim)
        if normalized in {"ip", "cosine"}:
            return faiss.IndexFlatIP(embedding_dim)
        raise ValueError(f"Unsupported FAISS metric '{metric}'. Use 'l2', 'ip', or 'cosine'.")

    def tokenize_and_embed(
        self,
        documents: Sequence[Document | IngestionInput | str],
    ) -> list[BaseNode]:
        llama_docs: list[Document] = []
        for idx, item in enumerate(documents):
            if isinstance(item, Document):
                doc_id = item.doc_id or item.id_
                if doc_id and doc_id in self.ingested_doc_ids:
                    continue
                llama_docs.append(item)
                if doc_id:
                    self.ingested_doc_ids.add(doc_id)
            elif isinstance(item, IngestionInput):
                if item.doc_id in self.ingested_doc_ids:
                    continue
                llama_docs.append(item.to_document())
                self.ingested_doc_ids.add(item.doc_id)
            elif isinstance(item, str):
                if not item.strip():
                    continue
                doc_id = f"str_{len(self.ingested_doc_ids)}_{idx}"
                llama_docs.append(Document(text=item, metadata={"doc_id": doc_id}, id_=doc_id))
                self.ingested_doc_ids.add(doc_id)
            else:
                raise ValueError(f"Unsupported document type: {type(item)!r}")

        if not llama_docs:
            return []

        nodes = self.node_parser.get_nodes_from_documents(llama_docs, show_progress=False)
        if not nodes:
            return []

        texts = [node.get_content(metadata_mode="none") for node in nodes]
        embeddings = self.embed_model.get_text_embedding_batch(texts)

        for node, embedding in zip(nodes, embeddings):
            if len(embedding) != self.embedding_dim:
                raise ValueError(
                    f"Embedding dimension mismatch: expected {self.embedding_dim}, got {len(embedding)}."
                )
            node.embedding = embedding

        return nodes

    def ingest(self, documents: Sequence[Document | IngestionInput | str]) -> int:
        new_nodes = self.tokenize_and_embed(documents)
        if not new_nodes:
            return 0

        self.nodes.extend(new_nodes)

        if self.index is None:
            self.index = VectorStoreIndex(
                nodes=new_nodes,
                storage_context=self.storage_context,
                embed_model=self.embed_model,
                show_progress=False,
            )
        else:
            self.index.insert_nodes(new_nodes)

        return len(new_nodes)

    def get_retriever(self, similarity_top_k: int = 5) -> VectorIndexRetriever:
        if self.index is None or self.total_vectors == 0:
            raise RuntimeError("No documents have been ingested yet. Call ingest() first.")
        return VectorIndexRetriever(
            index=self.index,
            similarity_top_k=min(similarity_top_k, self.total_vectors),
        )

    def similarity_search(
        self,
        query: str,
        top_k: int = 5,
        similarity_cutoff: float = 0.0,
    ) -> list[dict[str, Any]]:
        """Returns [] cleanly when zero documents are indexed (BRL-007)."""
        if self.index is None or self.total_vectors == 0 or not query.strip():
            return []

        retriever = self.get_retriever(similarity_top_k=top_k)
        results: list[NodeWithScore] = retriever.retrieve(QueryBundle(query_str=query))

        hits: list[dict[str, Any]] = []
        for item in results:
            score = float(item.score) if item.score is not None else None
            if (
                self.metric in {"cosine", "ip"}
                and similarity_cutoff > 0.0
                and score is not None
                and score < similarity_cutoff
            ):
                continue
            hits.append(
                {
                    "node_id": item.node.node_id,
                    "score": score,
                    "text": item.node.get_content(metadata_mode="none"),
                    "metadata": dict(item.node.metadata),
                }
            )
        return hits

    @property
    def total_vectors(self) -> int:
        return int(self.vector_store.client.ntotal)