# Intelligent Financial Document Analysis System
## Executive Summary for Project Evaluators

---

## Project Overview

An AI-powered platform for analyzing SEC 10-K filings using **Retrieval-Augmented Generation (RAG)**, enabling natural language Q&A, regulatory compliance analysis, and market context integration.

**Key Differentiators:**
- ✅ **100% Local Processing** - No cloud dependencies, complete data privacy
- ✅ **Persistent Storage** - Documents remain queryable after restart
- ✅ **Multi-Modal Extraction** - Handles both text-based and scanned PDFs
- ✅ **Compliance Analysis** - Automated regulatory gap detection
- ✅ **Market Integration** - Real-time news and risk analysis

---

## Complete Flow: File Upload to Answer

### Step 1: File Upload
- User uploads 10-K PDF via Streamlit UI
- File temporarily saved to `data/documents/temp_*.pdf`

### Step 2: PDF Parsing
- **Module**: `src/document_processor/pdf_parser.py`
- **Process**:
  1. Extract text using `pdfplumber` (primary) or `PyPDF2` (fallback)
  2. Extract metadata (company name, ticker, year) using:
     - Line-by-line parsing
     - Regex patterns
     - LLM fallback (Ollama) if needed
  3. Identify document sections (Item 1, Item 1A, etc.)
- **Output**: List of `DocumentChunk` objects (one per page) + `DocumentMetadata`

### Step 3: Document Chunking
- **Module**: `src/document_processor/chunker.py`
- **Process**:
  - Split large pages into smaller chunks (1000 chars, 200 overlap)
  - Preserve metadata (page number, section) for each chunk
- **Output**: ~500-1000 chunks for a typical 100-page 10-K

### Step 4: Embedding Generation
- **Module**: `src/rag/vector_store.py`
- **Model**: `sentence-transformers/all-MiniLM-L6-v2` (384 dimensions)
- **Process**:
  - Convert each chunk text → 384-dimensional vector
  - Normalize vectors (unit length) for cosine similarity
- **Output**: List of 384-dim vectors (one per chunk)

### Step 5: Vector Storage
- **Database**: ChromaDB (local, persistent)
- **Location**: `data/vector_store/<collection_name>/`
- **Storage**:
  - Embeddings (for similarity search)
  - Original text (for LLM context)
  - Metadata (page, section, company info)
  - Unique IDs per chunk
- **Collection Naming**: `10k_<TICKER>` or `10k_<COMPANY_NAME>`

### Step 6: Document Registration
- **Module**: `src/document_registry.py`
- **Storage**: `data/document_registry.json`
- **Purpose**: Track processed documents for persistence
- **Data**: Document ID, filename, collection name, metadata, processing date

### Step 7: Q&A Pipeline Initialization
- **Module**: `src/rag/qa_pipeline.py`
- **Components**:
  - VectorStore reference
  - Ollama LLM (Gemma 2b, local)
  - LangChain prompt template
  - LCEL chain (prompt → LLM → parser)

---

## Query Processing Flow

### When User Asks a Question:

1. **Query Embedding** (50-100ms)
   - Convert question to 384-dim vector (same model as documents)

2. **Vector Search** (50-200ms)
   - ChromaDB HNSW index finds top-5 most similar chunks
   - Uses cosine similarity (dot product of normalized vectors)

3. **Context Assembly** (<10ms)
   - Combine retrieved chunks into formatted context
   - Add page/section citations

4. **LLM Generation** (2-5s)
   - Send context + question to Ollama (Gemma 2b)
   - LLM generates answer based ONLY on retrieved context
   - Temperature 0.3 ensures factual responses

5. **Response Formatting**
   - Return answer + citations + source snippets

---

## Technology Stack & Rationale

| Component | Technology | Why This Choice |
|-----------|-----------|-----------------|
| **Frontend** | Streamlit | Rapid prototyping, Python-native, no frontend code |
| **PDF Processing** | pdfplumber + PyPDF2 | Robust extraction, handles tables and text |
| **Embeddings** | sentence-transformers/all-MiniLM-L6-v2 | Fast (CPU), good quality, 384-dim (efficient) |
| **Vector DB** | ChromaDB | Local, persistent, metadata filtering, HNSW indexing |
| **LLM** | Ollama (Gemma 2b) | Local, free, privacy, 4096-token context |
| **RAG Framework** | LangChain | Industry standard, LCEL for composability |

---

## Data Storage Architecture

```
data/
├── documents/
│   └── temp_*.pdf          # Temporary (deleted after processing)
├── vector_store/
│   ├── 10k_AAPL/           # ChromaDB collection (persistent)
│   │   ├── chroma.sqlite3  # Metadata
│   │   └── ...             # Vector index files
│   └── 10k_GOOGL/
│       └── ...
└── document_registry.json  # Processed documents metadata
```

**Persistence:**
- ✅ **Vector Store**: ChromaDB automatically persists to disk
- ✅ **Registry**: JSON file saved after each registration
- ✅ **Survives Restarts**: All data persists, documents remain queryable

---

## Key Modules Explained

### 1. Document Processor (`src/document_processor/`)
- **PDF Parser**: Extracts text and metadata from PDFs
- **Chunker**: Splits documents into semantic chunks

### 2. RAG Module (`src/rag/`)
- **Vector Store**: Manages embeddings and similarity search
- **Q&A Pipeline**: Orchestrates retrieval + generation

### 3. Compliance Module (`src/compliance/`)
- **Regulatory Analyzer**: Checks 10-K against regulatory requirements
- Uses vector search + LLM to determine coverage status

### 4. Market Context (`src/market_context/`)
- **News Integrator**: Fetches recent news for companies
- Analyzes risk impact and emerging threats

### 5. Document Registry (`src/document_registry.py`)
- Tracks processed documents
- Enables loading previously processed documents

---

## Performance Metrics

**Processing (100-page 10-K):**
- PDF Parsing: 5-10s
- Embedding Generation: 30-60s
- Total: 40-80s (one-time)

**Query:**
- Vector Search: 50-200ms
- LLM Generation: 2-5s
- Total: 2.5-5.5s per question

**Storage:**
- ~2-3 MB per document (embeddings + index)

---

## Security & Privacy

- ✅ **100% Local Processing** - No data leaves the machine
- ✅ **No Cloud Dependencies** - Works offline
- ✅ **User-Owned Data** - Complete control
- ✅ **Input Validation** - Prevents injection attacks
- ✅ **Error Handling** - Graceful failures

---

## Why This Architecture?

### Local-First Design
- **Privacy**: Financial documents never leave user's machine
- **Cost**: No API costs, no cloud fees
- **Control**: Full control over models and data

### Persistent Storage
- Documents remain queryable after restart
- No need to re-process
- Efficient storage (~2-3 MB per document)

### Robust Extraction
- Multiple fallbacks (pdfplumber → PyPDF2)
- LLM-based metadata extraction if regex fails
- Handles various PDF formats

### Production-Ready
- Error handling at every step
- Input validation
- Graceful degradation
- Comprehensive logging

---

## Future Enhancements

1. Multi-document comparison
2. Advanced table extraction
3. Custom regulatory requirements
4. Export reports (PDF/Excel)
5. Historical trend analysis
6. GPU acceleration
7. Advanced RAG techniques (re-ranking, multi-query)

---

## Conclusion

This system demonstrates a **production-ready RAG implementation** for financial document analysis, balancing:
- **Performance** (fast queries)
- **Privacy** (local-first)**
- **Functionality** (Q&A, compliance, market context)
- **Scalability** (can handle multiple documents)

**Ideal for:** Financial analysts, compliance officers, risk managers, and researchers who need to quickly analyze 10-K filings with AI assistance.

---

**For detailed technical documentation, see `TECHNICAL_ARCHITECTURE.md`**

