# AI Project Architect

An AI-powered Software Architect & SDLC Planning Assistant built with **Streamlit**, **LlamaIndex**, **LiteLLM**, **FAISS**, **Docker**, and **Streamlit Cloud deployment**.

It transforms a raw project idea—optionally grounded in session-uploaded reference documents—into a complete, step-by-step approved **SDLC documentation suite** (`SRS.md`, `HLD.md`, `TDD.md`, `LLD.md`, and `Workflows.md`).

---

## 📌 Project Overview

**AI Project Architect** acts as an interactive, guided software architect for solo developers, engineering teams, product managers, and students. Rather than jumping straight into unstructured answers or code, it enforces a disciplined **Software Development Life Cycle (SDLC)** flow:

* Clarifies requirements through structured project discovery
* Enforces explicit human-in-the-loop approval gates between every SDLC phase
* Grounds designs in your uploaded reference documents via session-isolated RAG
* Supports **Bring Your Own Key (BYOK)** across **OpenAI**, **Groq**, and **HuggingFace**
* Exports clean, copyable Markdown artifacts and portable session bundles

---

## ✨ Key Features

### 1. Gated 5-Stage SDLC Planning Workflow
* Enforces step-by-step progression with explicit **Approve & Continue** and **Request Revisions** loops:
  `Idea Intake` → `Discovery` → `SRS` → `HLD` → `TDD` → `LLD` → `Workflows`
* Approved upstream documents automatically become authoritative context for downstream stages.
* Generates structured artifacts with traceable IDs (`BR`, `FR`, `NFR`, `AC`) and embedded **Mermaid** diagrams (`C4`, flowcharts, sequence, and state diagrams).

### 2. Multi-Provider BYOK LLM Gateway & Live Quota Visibility
* Switch seamlessly between **OpenAI**, **Groq**, and **HuggingFace** models directly from the UI via **LiteLLM**.
* Uses session-only **BYOK (Bring Your Own Key)** authentication—zero server-side API keys or billing required.
* Tracks cumulative session requests/tokens and displays remaining provider rate limits (`x-ratelimit-remaining-requests`, `x-ratelimit-remaining-tokens`, reset windows) where exposed by the provider.

### 3. Session-Isolated LlamaIndex + FAISS RAG
* Extracts text from digital reference documents (`.pdf`, `.docx`, `.pptx`, `.xlsx`, `.csv`, `.html`, `.json`, `.yaml`, `.txt`, `.md`, and source code files) using `MarkItDown` + a UTF-8 fast-path.
* **Strict Upload Guard:** Explicitly rejects image files (`.png`, `.jpg`, `.jpeg`, `.webp`, etc.) and scanned/image-only PDFs with clear frontend warnings.
* **Zero-Document Continuity:** Works cleanly even when zero documents are uploaded by bypassing FAISS retrieval automatically.

### 4. Portable Exports & Session Recovery
* One-click copyable raw Markdown blocks directly inside chat responses.
* Individual `.md` download buttons for `SRS.md`, `HLD.md`, `TDD.md`, `LLD.md`, and `Workflows.md`.
* **Download & Re-Attach Chat History:** Export `session_history.json` (and human-readable `chat_history.md`) excluding API keys, and re-attach it in a new session to resume right where you left off after browser reloads.

### 5. Tunable Generation & Retrieval Controls
* **UI Sidebar:** Provider selection, model selection (plus custom model ID), BYOK key, and `temperature`.
* **Pipeline Defaults:** `similarity_top_k`, `similarity_cutoff`, `top_p`, and `max_tokens`.

---

## 🏗️ System Architecture

```mermaid
flowchart LR
    User[End User] --> UI[Streamlit UI & Export Controller]
    UI --> Parser[Document Parser & Validator]
    Parser -->|Valid Text| RAG[Session FAISS RAG Engine]
    Parser -->|Image / Scanned PDF| Warn[Frontend Rejection Warning]
    UI --> SesMgr[Session & History Manager]
    UI --> Orch[SDLC Orchestrator FSM]
    Orch --> Ctx[Prompt & Context Assembler]
    Ctx -->|If vectors > 0| RAG
    Orch --> LLM[LiteLLM Gateway - BYOK]
    LLM --> Providers[OpenAI / Groq / HuggingFace]
    LLM --> Usage[Usage & Quota Tracker]
    Usage --> UI
```

---

## 🧠 How It Works

1. User selects an LLM provider (**OpenAI**, **Groq**, or **HuggingFace**), chooses a model, enters their **BYOK API key**, and tunes `temperature` in the sidebar.
2. *(Optional)* User uploads digital reference documents—validated by `DocumentParserValidator`, chunked via `SentenceSplitter`, embedded with a cached `384`-dim `HuggingFaceEmbedding` model (`BAAI/bge-small-en-v1.5`), and indexed into a session-isolated FAISS store.
3. User enters a project idea in chat; the **SDLC Orchestrator FSM** transitions to `DISCOVERY` and asks targeted clarifying questions.
4. Once clarified, the assistant generates `SRS.md` and pauses at the **Approval Gate**—the user can either send feedback to revise or click **Approve & Continue** to advance sequentially through `HLD.md`, `TDD.md`, `LLD.md`, and `Workflows.md`.
5. At any stage, the user can copy raw Markdown, download individual `.md` deliverables, monitor live API usage/limits, or export `session_history.json` to resume in a later session.

---

## 🛠️ Technology Stack

| Layer | Technology | Purpose |
| :--- | :--- | :--- |
| **Frontend** | `Streamlit` | Interactive sidebar controls, gated chat UI, usage meter, `.md` & history downloads |
| **LLM Gateway** | `LiteLLM` | Unified OpenAI / Groq / HuggingFace routing, per-call BYOK auth & rate-limit headers |
| **RAG Framework** | `LlamaIndex` (`llama-index-core`, `embeddings-huggingface`, `vector-stores-faiss`) | Document chunking (`SentenceSplitter`), `384`-dim embeddings, retrieval |
| **Vector Store** | `FAISS` (`faiss-cpu`), `NumPy` | Per-session in-memory cosine/L2 vector similarity search |
| **File Parsing** | `MarkItDown` | Lightweight text extraction across PDF, DOCX, PPTX, XLSX, HTML, and CSV |
| **Deployment & CI/CD** | `Docker`, `Streamlit Cloud`, `GitHub Actions` | Containerized runtime and automated deployment workflows |

---

## 📂 Project Structure

```text
AI_Project_Architect/
├── app.py                                      # Streamlit entrypoint (CMP-UI)
├── pipeline.py                                 # Pipeline & config wiring
├── requirements.txt                            # Python dependencies
├── .gitignore
├── README.md                                   # Project documentation
│
├── src/                                        # Core modular application package
│   ├── __init__.py
│   ├── data_ingestion.py                           # Session-scoped FAISS RAG engine (DataIngestionModule)
│   ├── session_manager.py                      # st.session_state schema & JSON/MD history export/restore (CMP-SES)
│   ├── orchestrator.py                         # Gated SDLC FSM & revision loop engine (CMP-ORC)
│   ├── context_assembler.py                    # Stage prompt templates & token-budgeted context builder (CMP-CTX)
│   ├── document_parser.py                      # Multi-format extraction + image/scanned-PDF guard (CMP-PAR)
│   └── llm_gateway.py                          # LiteLLM BYOK gateway & rate-limit header tracker (CMP-LLM, CMP-USG)
│
├── tests/                                      # Unit tests
│   ├── test_document_parser.py
│   ├── test_data_ingestion.py
│   ├── test_orchestrator_fsm.py
│   ├── test_llm_gateway.py
│   └── test_session_history.py
│
└── docs/                                       # Complete SDLC Architecture & Design Blueprint
    ├── DOCUMENTATION_INDEX.md                  # Registry, statuses & end-to-end traceability matrix
    ├── 01-requirements/
    │   └── SRS.md                              # Software Requirements Specification (BR, BRL, FR, NFR, AC)
    ├── 02-architecture/
    │   ├── HLD.md                              # High-Level Design & C4 Level 1/2/3 + Data Flow diagrams
    │   └── ADRs/
    │       ├── ADR-001-llm-abstraction-byok.md
    │       ├── ADR-002-document-parsing-rag.md
    │       └── ADR-003-sdlc-state-machine.md
    ├── 03-technical-design/
    │   ├── frontend/
    │   │   └── TDD-UI-Streamlit.md
    │   ├── backend/
    │   │   ├── TDD-SDLC-Orchestrator.md
    │   │   └── TDD-RAG-Ingestion.md
    │   └── integrations/
    │       └── TDD-LLM-Gateway.md
    ├── 04-low-level-design/
    │   ├── ui/
    │   │   └── LLD-Streamlit-App.md
    │   ├── session/
    │   │   └── LLD-Session-History-Manager.md
    │   ├── orchestrator/
    │   │   ├── LLD-SDLC-FSM-Engine.md
    │   │   └── LLD-Prompt-Context-Assembler.md
    │   ├── rag/
    │   │   ├── LLD-Document-Parser-Validator.md
    │   │   └── LLD-Data-Ingestion-FAISS.md
    │   └── llm/
    │       └── LLD-LiteLLM-Gateway-Usage.md
    └── 05-workflows/
        ├── WF-001-Provider-BYOK-Usage-Tracking.md
        ├── WF-002-Document-Upload-Validation-RAG.md
        ├── WF-003-Guided-SDLC-Approval-Flow.md
        └── WF-004-Markdown-Export-Session-Resume.md
```

---

## ⚙️ Local Installation & Testing

### 1. Clone Repository
```bash
git clone <your-repo-url>
cd AI_Project_Architect
```

### 2. Create Virtual Environment
**Windows**
```bash
python -m venv .venv
.venv\Scripts\activate
```

**Linux / macOS**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install Dependencies
```bash
pip install -r requirements.txt
```

Core runtime dependencies (`requirements.txt`):
```text
streamlit
litellm
llama-index-core
llama-index-embeddings-huggingface
llama-index-vector-stores-faiss
faiss-cpu
sentence-transformers
markitdown[pdf,docx,pptx,xlsx,xls]
numpy
```

### 4. Run Unit Tests & Start App
```bash
pytest -v
streamlit run app.py
```

The app will open locally at `http://localhost:8501`.

---

## 🔧 Configuration Defaults (`PipelineConfig`)

| Parameter | Scope | Default | Description |
| :--- | :--- | :--- | :--- |
| `temperature` | UI Sidebar | `0.3` | Controls generation determinism vs. creativity (`0.0`–`1.0`) |
| `similarity_top_k` | Pipeline (`CMP-RAG`) | `5` | Number of FAISS chunks retrieved per query |
| `similarity_cutoff` | Pipeline (`CMP-RAG`) | `0.0` | Minimum cosine similarity score threshold for retrieved chunks |
| `top_p` | Pipeline (`CMP-LLM`) | `0.95` | LLM nucleus sampling threshold |
| `max_tokens` | Pipeline (`CMP-LLM`) | `4096` | Maximum tokens generated per SDLC stage response |

---

## 🐳 Docker & Cloud Deployment

### Build & Run Locally with Docker
The `Dockerfile` builds a slim runtime image (excluding `docs/`, `tests/`, `.git/`, and `.venv/` via `.dockerignore`), runs as non-root UID `1000`, pre-caches `BAAI/bge-small-en-v1.5`, and exposes port `7860`:

```bash
docker build -t ai-project-architect .
docker run --rm -p 7860:7860 ai-project-architect
```

Open `http://localhost:7860` in your browser. *(No environment API keys are required on the server because users enter BYOK keys directly in the UI.)*

### Deployment Options
* **Streamlit Community Cloud:** Deploy directly from your public GitHub repository by selecting `app.py` as the main file (no Docker required).
* **Hugging Face Spaces (`sdk: docker`):** Uses the YAML frontmatter at the top of this `README.md` (`app_port: 7860`). Can be synced automatically via `.github/workflows/sync-to-hf.yml` using `HF_TOKEN` stored in GitHub Repository Secrets (`Settings → Secrets and variables → Actions`).
* **Google Cloud Run / Container Platforms:** Deploy the Docker image directly on port `7860` with `2 GiB` memory recommended for `BAAI/bge-small-en-v1.5` + `faiss-cpu`.

---

## 🔒 Security & Privacy Design

* **BYOK Secret Ephemerality:** User API keys exist strictly in `st.session_state` RAM, are passed per request to `litellm.completion()`, and are **never** written to `os.environ`, disk, logs, exception traces, or exported history files.
* **Strict Session Isolation:** Each browser session holds its own `DataIngestionModule` and in-memory FAISS index; only the read-only `384`-dim embedding model is cached once per worker (`@st.cache_resource`).
* **Upload Validation Guard:** Blocks image files and zero-text scanned PDFs before indexing (`25 MB` per-file limit).

---

## 🚧 Scope Boundaries & Future Enhancements

### Current Scope Boundaries
* **In-Memory Session State:** No user login or database persistence across browser reloads (mitigated via downloadable/re-attachable `session_history.json`).
* **Planning & Architecture Only:** Generates SDLC plans and design documentation (`SRS`–`Workflows`), not application source code.
* **Single-User Session:** No real-time multi-user collaboration or API billing management.
* **Digital Text Only:** Images and scanned/image-only PDFs are rejected (no OCR).

### Future Enhancements
* Persistent project workspaces & user authentication (database-backed vector/document storage)
* One-click `.zip` `docs/` bundle export & direct GitHub PR creation
* OCR support for scanned PDFs and architecture diagram image ingestion
* Automated repository ingestion from GitHub URLs

---

## 📚 Documentation Blueprint

See [`docs/DOCUMENTATION_INDEX.md`](docs/DOCUMENTATION_INDEX.md) for the complete SDLC blueprint and end-to-end traceability matrix linking:
`Business Requirement (BR)` → `Functional Requirement (FR)` → `HLD Component` → `TDD` → `LLD Module` → `Workflow` → `Acceptance Criteria (AC)`.

---

## 👨‍💻 Author

**Adarsh Anumula**
AI Engineer | Software Engineer

GitHub: [https://github.com/adarshanumula7](https://github.com/adarshanumula7)

---

If you found this project useful, consider giving it a ⭐ on GitHub!