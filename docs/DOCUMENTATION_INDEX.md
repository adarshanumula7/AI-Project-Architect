# Documentation Index — AI Software Engineering Assistant Chatbot (v2)

- **Project:** AI Software Engineering Assistant Chatbot (v2)
- **Version:** 0.4.0
- **Last Updated:** 2026-12-26

| Doc ID | File Path | Phase | Version | Status | Upstream |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `DOC-IDX` | `docs/DOCUMENTATION_INDEX.md` | Meta | 0.4.0 | Under Review | All Phases |
| `DOC-SRS` | `docs/01-requirements/SRS.md` | Phase 1 | 0.2.0 | Approved | Discovery + `developer_v2` |
| `DOC-HLD` | `docs/02-architecture/HLD.md` | Phase 2 | 0.2.0 | Approved | `DOC-SRS` |
| `DOC-ADR-001` | `docs/02-architecture/ADRs/ADR-001-llm-abstraction-byok.md` | Phase 2 | 0.2.0 | Approved | `DOC-SRS` |
| `DOC-ADR-002` | `docs/02-architecture/ADRs/ADR-002-document-parsing-rag.md` | Phase 2 | 0.2.0 | Approved | `DOC-SRS` |
| `DOC-ADR-003` | `docs/02-architecture/ADRs/ADR-003-sdlc-state-machine.md` | Phase 2 | 0.2.0 | Approved | `DOC-SRS` |
| `DOC-TDD-UI` | `docs/03-technical-design/frontend/TDD-UI-Streamlit.md` | Phase 3 | 0.1.0 | Under Review | `DOC-HLD` |
| `DOC-TDD-ORC` | `docs/03-technical-design/backend/TDD-SDLC-Orchestrator.md` | Phase 3 | 0.1.0 | Under Review | `DOC-HLD` |
| `DOC-TDD-RAG` | `docs/03-technical-design/backend/TDD-RAG-Ingestion.md` | Phase 3 | 0.1.0 | Under Review | `DOC-HLD` |
| `DOC-TDD-LLM` | `docs/03-technical-design/integrations/TDD-LLM-Gateway.md` | Phase 3 | 0.1.0 | Under Review | `DOC-HLD` |
| `DOC-LLD-UI` | `docs/04-low-level-design/ui/LLD-Streamlit-App.md` | Phase 4 | 0.1.0 | Under Review | `DOC-TDD-UI` |
| `DOC-LLD-SES` | `docs/04-low-level-design/session/LLD-Session-History-Manager.md` | Phase 4 | 0.1.0 | Under Review | `DOC-TDD-UI`, `DOC-TDD-ORC` |
| `DOC-LLD-FSM` | `docs/04-low-level-design/orchestrator/LLD-SDLC-FSM-Engine.md` | Phase 4 | 0.1.0 | Under Review | `DOC-TDD-ORC` |
| `DOC-LLD-CTX` | `docs/04-low-level-design/orchestrator/LLD-Prompt-Context-Assembler.md` | Phase 4 | 0.1.0 | Under Review | `DOC-TDD-ORC`, `DOC-TDD-RAG` |
| `DOC-LLD-PAR` | `docs/04-low-level-design/rag/LLD-Document-Parser-Validator.md` | Phase 4 | 0.1.0 | Under Review | `DOC-TDD-RAG` |
| `DOC-LLD-FAISS` | `docs/04-low-level-design/rag/LLD-Data-Ingestion-FAISS.md` | Phase 4 | 0.1.0 | Under Review | `DOC-TDD-RAG` |
| `DOC-LLD-LLM` | `docs/04-low-level-design/llm/LLD-LiteLLM-Gateway-Usage.md` | Phase 4 | 0.1.0 | Under Review | `DOC-TDD-LLM` |
| `WF-001` | `docs/05-workflows/WF-001-Provider-BYOK-Usage-Tracking.md` | Phase 5 | 0.1.0 | Under Review | `BR-002`, `BR-005` |
| `WF-002` | `docs/05-workflows/WF-002-Document-Upload-Validation-RAG.md` | Phase 5 | 0.1.0 | Under Review | `BR-003` |
| `WF-003` | `docs/05-workflows/WF-003-Guided-SDLC-Approval-Flow.md` | Phase 5 | 0.1.0 | Under Review | `BR-001` |
| `WF-004` | `docs/05-workflows/WF-004-Markdown-Export-Session-Resume.md` | Phase 5 | 0.1.0 | Under Review | `BR-004` |