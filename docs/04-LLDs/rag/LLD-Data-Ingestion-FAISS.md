# Low-Level Design (LLD): Session FAISS RAG Engine (`data_ingestion.py`)

- **Document ID:** `DOC-LLD-FAISS`
- **Version:** 0.1.0
- **Status:** Under Review
- **Linked TDD:** `DOC-TDD-RAG` | **Linked Reqs:** `FR-008`–`FR-011`, `FR-023`, `BRL-006`, `BRL-007`, `NFR-002`, `NFR-003`

## 1. Module Purpose
Refactors `developer_v2/data_ingestion.py` so `DataIngestionModule` runs thread-safely per Streamlit session using an injected cached `384`-dim `HuggingFaceEmbedding`, normalized cosine FAISS search, `similarity_cutoff` filtering, and clean zero-document bypass.

## 2. Refactored Class & Method Signatures (`data_ingestion.py`)

```python
class DataIngestionModule:
    def __init__(
        self,
        embed_model: BaseEmbedding,
        embedding_dim: int = 384,
        chunk_size: int = 256,
        chunk_overlap: int = 32,
        metric: str = "cosine",
    ) -> None: ...

    def ingest(self, documents: Sequence[Document | IngestionInput | str]) -> int: ...

    def similarity_search(
        self,
        query: str,
        top_k: int = 5,
        similarity_cutoff: float = 0.0,
    ) -> list[dict[str, Any]]: ...

    @property
    def total_vectors(self) -> int: ...
```

## 3. Critical Fixes Over Existing `developer_v2/data_ingestion.py`
1. **Remove Eager Module Globals:** Delete top-level `Settings.embed_model = HuggingFaceEmbedding()` and `Settings.text_splitter = SentenceSplitter()` so importing `data_ingestion.py` does not trigger a model download/load before `@st.cache_resource`.
2. **Remove Constructor `Settings` Mutation:** Pass `embed_model=self.embed_model` and `transformations=[self.node_parser]` directly instead of mutating global `llama_index.core.Settings`.
3. **True Cosine Similarity:** When `metric.lower() == "cosine"`, L2-normalize `node.embedding` vectors (`vec / np.linalg.norm(vec)`) before inserting into `faiss.IndexFlatIP`, and normalize query embeddings if `VectorIndexRetriever` doesn't (or use `embed_model.get_query_embedding` + normalized search).
4. **Zero-Document Safe Retrieval (`BRL-007`):**
   - `similarity_search()` checks `if self.index is None or self.total_vectors == 0: return []`.
   - Applies `similarity_cutoff`: filters out hits where `score < similarity_cutoff` (for `"cosine"`/`"ip"`).
5. **Deduplication:** Maintain `self.ingested_doc_ids: set[str]` to skip duplicate `doc_id`s in the same session (`FR-009`).

## 4. Storage & Vector Operations
- `VectorStoreIndex(nodes=..., storage_context=self.storage_context, embed_model=self.embed_model)` on first non-empty `ingest()`, and `self.index.insert_nodes(new_nodes)` on subsequent uploads.