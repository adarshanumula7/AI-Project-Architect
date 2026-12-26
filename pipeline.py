from __future__ import annotations

from llama_index.core.base.embeddings.base import BaseEmbedding

from src.data_ingestion import DataIngestionModule
from src.context_assembler import PromptContextAssembler
from src.document_parser import DocumentParserValidator
from src.llm_gateway import LLMGateway, PipelineConfig, UsageQuotaTracker
from src.orchestrator import SDLCOrchestrator


class Pipeline:
    """
    Central v2 pipeline wiring:
    - Refactored from developer_v2 (fixes HuggingFaceEmbedding class-vs-instance bug & removes MockLLM)
    - Coordinates DocumentParserValidator, DataIngestionModule, LLMGateway, and SDLCOrchestrator.
    """

    def __init__(
        self,
        embed_model: BaseEmbedding,
        config: PipelineConfig | None = None,
        rag_module: DataIngestionModule | None = None,
        usage_tracker: UsageQuotaTracker | None = None,
    ) -> None:
        self.config = config or PipelineConfig()
        self.dataIngestion = rag_module or DataIngestionModule(
            embed_model=embed_model,
            embedding_dim=384,
            metric="cosine",
        )
        self.document_parser = DocumentParserValidator()
        self.llm_gateway = LLMGateway()
        self.usage_tracker = usage_tracker or UsageQuotaTracker()
        self.context_assembler = PromptContextAssembler()
        self.orchestrator = SDLCOrchestrator(
            context_assembler=self.context_assembler,
            llm_gateway=self.llm_gateway,
            pipeline_config=self.config,
        )