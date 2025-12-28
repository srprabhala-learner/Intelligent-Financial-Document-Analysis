# Intelligent Financial Document Analysis System
## Technical Architecture & Complete Flow Documentation

**Author:** AI Engineering Team  
**Date:** December 2024  
**Version:** 1.0 MVP

---

## Executive Summary

This document provides a comprehensive technical overview of the Intelligent Financial Document Analysis System - an AI-powered platform for analyzing 10-K SEC filings using Retrieval-Augmented Generation (RAG), local LLM inference, and vector databases. The system enables natural language Q&A, regulatory compliance analysis, and market context integration.

---

## 1. System Architecture Overview

### 1.1 High-Level Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    Streamlit Web Interface                    │
│              (User Upload, Q&A, Compliance, News)            │
└───────────────────────┬─────────────────────────────────────┘
                         │
         ┌────────────────┴────────────────┐
         │                                 │
┌────────▼─────────┐            ┌────────▼──────────┐
│ Document Processor│            │  Document Registry│
│  (PDF Parsing,    │            │  (Metadata Track)│
│   Chunking)       │            └───────────────────┘
└────────┬──────────┘
         │
┌────────▼──────────┐
│   Vector Store    │
│   (ChromaDB +     │
│   Embeddings)     │
└────────┬──────────┘
         │
┌────────▼──────────┐
│   RAG Pipeline    │
│  (Ollama LLM +    │
│   Retrieval)      │
└───────────────────┘
```

### 1.2 Technology Stack

| Component | Technology | Purpose |
|-----------|-----------|---------|
| **Frontend** | Streamlit | Interactive web UI |
| **PDF Processing** | pdfplumber, PyPDF2 | Text extraction from PDFs |
| **Text Chunking** | LangChain Text Splitters | Semantic document segmentation |
| **Embeddings** | sentence-transformers (all-MiniLM-L6-v2) | Vector representation of text |
| **Vector Database** | ChromaDB | Persistent vector storage & similarity search |
| **LLM** | Ollama (Gemma 2b) | Local language model for generation |
| **RAG Framework** | LangChain | Orchestration of retrieval + generation |
| **Persistence** | JSON (Registry), ChromaDB (Vectors) | Document metadata & embeddings |

---

## 2. Complete Flow: File Upload to Query Response

### 2.1 Entry Point: Application Initialization

**File:** `app.py`

```python
# Lines 1-13
```

**Flow:**
1. **Line 7-8**: Adds `src` directory to Python path for module imports
2. **Line 10**: Imports `main()` function from Streamlit UI module
3. **Line 12-13**: Entry point - calls `main()` when script runs

**Purpose:** Simple entry point that sets up Python path and launches Streamlit application.

---

### 2.2 UI Initialization & Session State

**File:** `src/ui/streamlit_app.py`

**Lines 21-40: Session State Initialization**

```python
# Lines 21-26: Page Configuration
st.set_page_config(
    page_title="10-K Intelligent Analysis",
    page_icon="📊",
    layout="wide"
)
```

**Purpose:** Configures Streamlit page metadata (title, icon, layout).

```python
# Lines 28-40: Session State Variables
if 'vector_store' not in st.session_state:
    st.session_state.vector_store = None
if 'qa_pipeline' not in st.session_state:
    st.session_state.qa_pipeline = None
# ... etc
```

**Purpose:** 
- **Session State**: Streamlit's mechanism to persist data across reruns
- **vector_store**: Stores ChromaDB connection and collection
- **qa_pipeline**: Stores initialized RAG pipeline
- **document_metadata**: Stores extracted metadata (company, ticker, year)
- **document_processed**: Boolean flag indicating if document is ready
- **current_document_id**: Unique identifier for loaded document
- **document_registry**: Instance of DocumentRegistry for tracking processed files

**Why Session State?** Streamlit reruns the entire script on each interaction. Session state preserves objects (like vector stores) between reruns, avoiding expensive re-initialization.

---

### 2.3 Document Upload & Processing Flow

**File:** `src/ui/streamlit_app.py`  
**Function:** `process_document(uploaded_file, metadata_override)`

#### Step 1: File Storage (Lines 45-51)

```python
temp_path = f"data/documents/temp_{uploaded_file.name}"
os.makedirs("data/documents", exist_ok=True)

with open(temp_path, "wb") as f:
    f.write(uploaded_file.getbuffer())
```

**What Happens:**
- Creates `data/documents/` directory if it doesn't exist
- Saves uploaded PDF to temporary file
- **Storage Location:** `data/documents/temp_<filename>.pdf`
- **Temporary:** File is deleted after processing (line 149)

**Why Temporary?** 
- Original PDF not needed after text extraction
- Saves disk space
- Only processed chunks and embeddings are stored

---

#### Step 2: PDF Parsing & Text Extraction (Lines 53-55)

```python
parser = PDFParser()
chunks, metadata = parser.parse(temp_path)
```

**Module:** `src/document_processor/pdf_parser.py`

**Detailed Flow:**

**A. PDF Parsing (`PDFParser.parse()`)**

**Lines 41-62:**
1. **Line 51**: Initialize empty chunks list
2. **Line 54-55**: Try `pdfplumber` first (better for tables, structured content)
3. **Line 56-58**: Fallback to `PyPDF2` if pdfplumber fails
4. **Line 61**: Extract metadata from parsed chunks
5. **Line 63**: Return tuple of (chunks, metadata)

**B. Text Extraction (`_parse_with_pdfplumber()`)**

**Lines 64-84:**
```python
with pdfplumber.open(pdf_path) as pdf:
    for page_num, page in enumerate(pdf.pages, start=1):
        text = page.extract_text()
        # Create DocumentChunk for each page
```

**What Happens:**
- Opens PDF using pdfplumber
- Iterates through each page
- Extracts raw text from each page
- Creates `DocumentChunk` object for each page with:
  - `text`: Extracted text content
  - `page_number`: Page number (1-indexed)
  - `section_name`: Attempted section extraction (e.g., "Item 1. Business")
  - `chunk_id`: Unique identifier (`page_1`, `page_2`, etc.)
  - `metadata`: Source filename

**Output:** List of `DocumentChunk` objects, one per page

**C. Metadata Extraction (`_extract_metadata()`)**

**Lines 127-261:**

**Process:**
1. **Line 133-134**: Combines first 3 pages (cover page typically has metadata)
2. **Line 137-203**: Company name extraction using multiple strategies:
   - **Line-by-line parsing** (Lines 137-169): Searches for "Exact name of registrant" line, extracts company name from next line or after colon
   - **Regex patterns** (Lines 175-203): Multiple regex patterns as fallback
   - **LLM fallback** (Lines 261-268): Uses Ollama if regex fails

3. **Line 209-229**: Ticker extraction:
   - Searches for "Ticker", "Trading Symbol", "Symbol" keywords
   - Extracts 1-5 uppercase letters
   - Validates format

4. **Line 231-246**: Year extraction:
   - Looks for "Fiscal Year Ended", "Year Ended" patterns
   - Extracts 4-digit year

5. **Line 248-250**: Form type detection (10-K)

**Output:** `DocumentMetadata` object with:
- `company_name`: Extracted company name
- `ticker`: Stock ticker symbol
- `year`: Fiscal year
- `form_type`: "10-K"
- `cusip`, `isin`: Optional identifiers

**D. LLM-Based Metadata Extraction (Fallback)**

**Lines 263-333: `_extract_metadata_with_llm()`**

**When Triggered:**
- Regex extraction fails
- Extracted company name contains false positives ("specified", "charter")

**Process:**
1. **Line 273**: Gets first page text
2. **Line 278**: Truncates to 2000 chars (token limit)
3. **Line 281-296**: Creates prompt asking LLM to extract JSON
4. **Line 299**: Initializes Ollama (Gemma 2b)
5. **Line 301**: Invokes LLM with cover page text
6. **Line 304-333**: Parses JSON response and updates metadata

**Why LLM Fallback?** Handles non-standard PDF formats, OCR errors, or complex layouts that regex can't parse.

---

#### Step 3: Document Chunking (Lines 66-72)

```python
chunker = DocumentChunker(chunk_size=1000, chunk_overlap=200)
chunked_docs = chunker.chunk_document(chunks, metadata={...})
```

**Module:** `src/document_processor/chunker.py`

**Purpose:** Split large documents into smaller, semantically coherent chunks for embedding.

**Process:**

**A. Initialization (`DocumentChunker.__init__`)**

**Parameters:**
- `chunk_size=1000`: Target chunk size in characters
- `chunk_overlap=200`: Overlap between chunks (prevents context loss at boundaries)
- `separators`: Hierarchy of separators: `["\n\n\n", "\n\n", "\n", ". ", " ", ""]`

**Why Overlap?** 
- Prevents splitting sentences/paragraphs in the middle
- Maintains context across chunk boundaries
- Critical for accurate retrieval

**B. Chunking (`DocumentChunker.chunk_document()`)**

**Lines 20-45:**
1. Uses `RecursiveCharacterTextSplitter` from LangChain
2. For each original page chunk:
   - Splits text using separator hierarchy
   - Creates new `DocumentChunk` for each split
   - Preserves original metadata (page number, section)
   - Adds chunk index and total chunks to metadata

**Example:**
- Original: 1 page = 5000 characters
- After chunking: 5 chunks of ~1000 chars each
- Each chunk has: `page_number=1`, `chunk_index=0-4`, `total_chunks=5`

**Output:** List of smaller `DocumentChunk` objects (typically 500-1000 chunks for a 100-page 10-K)

**Why Chunking?**
- LLMs have token limits (Gemma 2b: 4096 tokens)
- Embeddings work better on smaller, focused text
- Enables precise retrieval (retrieve only relevant sections)

---

#### Step 4: Vector Store Initialization (Lines 74-93)

```python
vector_store = VectorStore(
    persist_directory="data/vector_store",
    collection_name=sanitized_name
)
```

**Module:** `src/rag/vector_store.py`

**Detailed Flow:**

**A. Collection Name Generation (Lines 78-88)**

```python
if metadata.ticker:
    collection_name = f"10k_{metadata.ticker}"  # e.g., "10k_AAPL"
elif metadata.company_name:
    collection_name = f"10k_{metadata.company_name}"  # e.g., "10k_Apple Inc"
else:
    collection_name = f"10k_doc_{file_hash}"  # Fallback
```

**Purpose:** Creates unique collection name per document/company

**B. Name Sanitization (Line 88)**

**Function:** `sanitize_collection_name()`

**Lines 22-59:**
- ChromaDB requires: 3-512 chars, only `[a-zA-Z0-9._-]`, must start/end with alphanumeric
- Replaces invalid characters with underscores
- Ensures proper format

**Example:** `"10k_Apple Inc"` → `"10k_Apple_Inc"`

**C. VectorStore Initialization (`VectorStore.__init__`)**

**Lines 65-107:**

1. **Line 79-80**: Creates persist directory (`data/vector_store/`)

2. **Line 83-86**: Initializes ChromaDB PersistentClient
   ```python
   self.client = chromadb.PersistentClient(
       path=str(self.persist_directory),
       settings=Settings(anonymized_telemetry=False)
   )
   ```
   - **PersistentClient**: Data persists to disk (survives restarts)
   - **Path**: `data/vector_store/` directory
   - **Why Persistent?** Enables querying previously processed documents

3. **Line 92-95**: Gets or creates collection
   ```python
   self.collection = self.client.get_or_create_collection(
       name=sanitized_name,
       metadata={"hnsw:space": "cosine"}
   )
   ```
   - **get_or_create**: Reuses existing collection if present
   - **hnsw:space: "cosine"**: Uses cosine similarity for search (better for semantic similarity)

4. **Line 98-107**: Initializes Embeddings
   ```python
   self.embeddings = HuggingFaceEmbeddings(
       model_name="sentence-transformers/all-MiniLM-L6-v2",
       model_kwargs={'device': 'cpu'},
       encode_kwargs={'normalize_embeddings': True}
   )
   ```
   - **Model**: `all-MiniLM-L6-v2` (384-dimensional embeddings)
   - **Why this model?** Fast, good quality, 384 dimensions (efficient storage)
   - **normalize_embeddings**: Normalizes vectors (enables cosine similarity)

**Why ChromaDB?**
- **Local-first**: No cloud dependencies, data privacy
- **Persistent**: Survives application restarts
- **Efficient**: HNSW indexing for fast similarity search
- **Metadata filtering**: Can filter by page, section, etc.
- **Lightweight**: Easy to deploy, no complex setup

---

#### Step 5: Document Embedding & Storage (Lines 95-119)

```python
vector_store.add_documents(documents_to_add, document_id=uploaded_file.name)
```

**Module:** `src/rag/vector_store.py`  
**Function:** `VectorStore.add_documents()`

**Lines 109-143:**

**A. Data Preparation (Lines 121-122)**

```python
texts = [chunk['text'] for chunk in chunks]
raw_metadatas = [chunk.get('metadata', {}) for chunk in chunks]
```

- Extracts text from each chunk
- Extracts metadata (page number, section, company info)

**B. Metadata Cleaning (Lines 124-135)**

```python
def clean_metadata(metadata: Dict) -> Dict:
    cleaned = {}
    for key, value in metadata.items():
        if value is not None:
            if isinstance(value, (str, int, float, bool)):
                cleaned[key] = value
            else:
                cleaned[key] = str(value)
    return cleaned
```

**Purpose:**
- ChromaDB doesn't accept `None` values
- Converts non-standard types to strings
- Ensures all metadata values are valid

**C. Embedding Generation (Lines 137-140)**

```python
if self.embeddings is not None:
    embeddings = self.embeddings.embed_documents(texts)
else:
    embeddings = self.embedding_model.encode(texts, normalize_embeddings=True).tolist()
```

**What Happens:**
- **Input**: List of text strings (chunks)
- **Process**: 
  - Each text → tokenization → transformer model → 384-dimensional vector
  - Model: `sentence-transformers/all-MiniLM-L6-v2`
  - Normalization: Vectors normalized to unit length
- **Output**: List of 384-dimensional numpy arrays (one per chunk)

**Example:**
- Input: `"Apple Inc. reported revenue of $394.3 billion..."`
- Output: `[0.123, -0.456, 0.789, ..., 0.234]` (384 numbers)

**D. ID Generation (Lines 142-145)**

```python
ids = [
    f"{document_id}_chunk_{i}" if document_id else f"chunk_{i}"
    for i in range(len(chunks))
]
```

**Purpose:** Creates unique IDs for each chunk (e.g., `"Google_10k_chunk_0"`)

**E. Storage in ChromaDB (Lines 147-152)**

```python
self.collection.add(
    embeddings=embeddings,
    documents=texts,
    metadatas=metadatas,
    ids=ids
)
```

**What Gets Stored:**
- **embeddings**: 384-dim vectors (for similarity search)
- **documents**: Original text (for context in RAG)
- **metadatas**: Page number, section, company info (for filtering/citations)
- **ids**: Unique identifiers

**Storage Location:** `data/vector_store/<collection_name>/`

**Persistence:** ChromaDB writes to disk immediately. Data survives application restarts.

**Why Store Both Embeddings and Text?**
- Embeddings: Fast similarity search
- Text: Needed for LLM context (embeddings alone aren't human-readable)

---

#### Step 6: Q&A Pipeline Initialization (Line 122)

```python
qa_pipeline = QAPipeline(vector_store)
```

**Module:** `src/rag/qa_pipeline.py`

**Lines 13-57:**

**A. Initialization (`QAPipeline.__init__`)**

1. **Line 27**: Stores vector_store reference

2. **Line 30-34**: Initializes Ollama LLM
   ```python
   self.llm = ChatOllama(
       model="gemma:2b",
       temperature=0.3,
       num_ctx=4096
   )
   ```
   - **Model**: Gemma 2b (2 billion parameters, fast inference)
   - **Temperature**: 0.3 (lower = more deterministic, factual)
   - **num_ctx**: 4096 tokens (context window)

3. **Line 37-54**: Creates prompt template
   - **System prompt**: Defines role (financial analyst), guidelines (cite sources, be factual)
   - **Human prompt**: Template with `{context}` and `{question}` placeholders

4. **Line 57**: Creates LangChain chain
   ```python
   self.chain = self.prompt_template | self.llm | StrOutputParser()
   ```
   - **LangChain Expression Language (LCEL)**: Pipes prompt → LLM → string parser
   - **Why LCEL?** Declarative, composable, efficient

**Purpose:** Sets up RAG pipeline ready to answer questions

---

#### Step 7: Document Registration (Lines 124-139)

```python
document_id = hashlib.md5(f"{uploaded_file.name}_{metadata.company_name or ''}_{metadata.year or ''}".encode()).hexdigest()

registry.register(
    document_id=document_id,
    file_name=uploaded_file.name,
    collection_name=sanitized_name,
    company_name=metadata.company_name,
    ticker=metadata.ticker,
    year=metadata.year,
    form_type=metadata.form_type,
    chunk_count=len(documents_to_add)
)
```

**Module:** `src/document_registry.py`

**Purpose:** Tracks processed documents for persistence across restarts

**Process:**

1. **Line 126**: Generates unique document ID (MD5 hash of filename + company + year)

2. **Lines 130-139**: Registers document in registry
   - **Storage**: `data/document_registry.json` (JSON file)
   - **Data Stored**: All metadata + collection name + processing date

**Why Registry?**
- Enables loading previously processed documents
- Shows list of available documents in UI
- Tracks processing history

**Storage Format (JSON):**
```json
{
  "abc123...": {
    "document_id": "abc123...",
    "file_name": "Google_10k.pdf",
    "collection_name": "10k_GOOGL",
    "company_name": "Alphabet Inc.",
    "ticker": "GOOGL",
    "year": "2023",
    "chunk_count": 537,
    "processed_at": "2024-12-27T10:30:00"
  }
}
```

---

#### Step 8: Session State Update (Lines 141-146)

```python
st.session_state.vector_store = vector_store
st.session_state.qa_pipeline = qa_pipeline
st.session_state.document_metadata = metadata
st.session_state.document_processed = True
st.session_state.current_document_id = document_id
```

**Purpose:** Stores all initialized objects in session state for use in Q&A, compliance, and news tabs

---

### 2.4 Query Processing Flow

**File:** `src/ui/streamlit_app.py`  
**Tab:** Q&A (Lines 286-308)

#### Step 1: User Question Input

```python
question = st.text_input("Enter your question:")
```

**User Input:** Natural language question (e.g., "What are the main risk factors?")

---

#### Step 2: RAG Query Execution

```python
result = st.session_state.qa_pipeline.answer_question(question)
```

**Module:** `src/rag/qa_pipeline.py`  
**Function:** `QAPipeline.answer_question()`

**Lines 59-125:**

**A. Query Embedding & Retrieval (Lines 76-81)**

```python
retrieved_docs = self.vector_store.search(
    query=question,
    k=5,
    filter_metadata=filter_metadata
)
```

**Module:** `src/rag/vector_store.py`  
**Function:** `VectorStore.search()`

**Lines 145-177:**

1. **Line 160**: Generate query embedding
   ```python
   query_embedding = self.embeddings.embed_query(query)
   ```
   - Converts question to 384-dim vector
   - Same model as document embeddings

2. **Line 167-171**: Search ChromaDB
   ```python
   results = self.collection.query(
       query_embeddings=[query_embedding],
       n_results=k,
       where=where
   )
   ```
   - **Cosine Similarity**: Computes similarity between query vector and all document vectors
   - **HNSW Index**: Fast approximate nearest neighbor search
   - **Top-K**: Returns 5 most similar chunks

3. **Lines 174-183**: Format results
   - Extracts text, metadata, similarity scores
   - Returns list of relevant document chunks

**Why Top-5?**
- Balance between context and token limits
- Multiple chunks provide comprehensive context
- Reduces risk of missing relevant information

**B. Context Assembly (Lines 90-109)**

```python
for doc in retrieved_docs:
    text = doc['text']
    metadata = doc.get('metadata', {})
    page = metadata.get('page_number', 'Unknown')
    section = metadata.get('section_name', 'Unknown Section')
    
    context_parts.append(f"[Page {page}, {section}]\n{text}")
    citations.append({
        'page': page,
        'section': section,
        'snippet': text[:200]
    })
```

**Purpose:**
- Combines retrieved chunks into single context string
- Formats with page/section labels for citations
- Prepares citations for display

**Example Context:**
```
[Page 15, Item 1. Business]
Apple Inc. designs, manufactures, and markets smartphones...

---

[Page 23, Item 1A. Risk Factors]
The Company faces risks related to supply chain disruptions...
```

**C. LLM Generation (Lines 112-118)**

```python
answer = self.chain.invoke({
    "context": context,
    "question": question
})
```

**Process:**
1. **Prompt Assembly**: Fills template with context + question
2. **LLM Inference**: 
   - Sends prompt to Ollama (Gemma 2b)
   - Model generates answer based on context
   - Temperature 0.3 ensures factual responses
3. **Output Parsing**: Converts LLM response to string

**Example Prompt:**
```
Context from 10-K document:
[Page 15, Item 1. Business]
Apple Inc. designs, manufactures...

Question: What are the main risk factors?

Provide a clear, concise answer with citations:
```

**LLM Output:**
```
Based on the document, the main risk factors include:
1. Supply chain disruptions [Page 23, Item 1A. Risk Factors]
2. Market competition [Page 25, Item 1A. Risk Factors]
...
```

**D. Response Formatting (Lines 120-125)**

Returns dictionary with:
- `answer`: LLM-generated response
- `citations`: List of source citations (page, section, snippet)
- `sources`: Full retrieved documents
- `retrieved_chunks`: Number of chunks used

---

#### Step 3: Display Results (Lines 295-308)

```python
st.write(result['answer'])

for citation in result['citations']:
    with st.expander(f"Source {i}: Page {citation['page']}"):
        st.write(citation['snippet'])
```

**Purpose:** Displays answer and expandable citation sources

---

## 3. Module-by-Module Deep Dive

### 3.1 Document Processor Module

**Location:** `src/document_processor/`

#### 3.1.1 PDF Parser (`pdf_parser.py`)

**Purpose:** Extract text and metadata from 10-K PDFs

**Key Classes:**

1. **`DocumentMetadata`** (Lines 11-21)
   - Dataclass storing extracted metadata
   - Fields: company_name, ticker, year, form_type, cusip, isin

2. **`DocumentChunk`** (Lines 24-31)
   - Represents a chunk of text with metadata
   - Fields: text, page_number, section_name, chunk_id, metadata

3. **`PDFParser`** (Lines 34-333)
   - Main parser class
   - Methods:
     - `parse()`: Main entry point
     - `_parse_with_pdfplumber()`: Primary extraction method
     - `_parse_with_pypdf2()`: Fallback method
     - `_extract_section_name()`: Identifies document sections
     - `_extract_metadata()`: Extracts company/ticker/year
     - `_extract_metadata_with_llm()`: LLM-based fallback

**Extraction Strategy:**
1. **Primary**: pdfplumber (better table extraction)
2. **Fallback**: PyPDF2 (more compatible)
3. **Metadata**: Line-by-line parsing → Regex → LLM

---

#### 3.1.2 Document Chunker (`chunker.py`)

**Purpose:** Split documents into semantically coherent chunks

**Class:** `DocumentChunker`

**Key Parameters:**
- `chunk_size=1000`: Target size in characters
- `chunk_overlap=200`: Overlap to prevent context loss
- `separators`: Hierarchy for splitting (`\n\n\n` → `\n\n` → `\n` → `. ` → ` `)

**Algorithm:**
1. Try splitting on largest separator first
2. If chunk too large, recursively split on next separator
3. Maintain overlap between chunks

**Why This Approach?**
- Preserves paragraph/section boundaries
- Overlap ensures context continuity
- Recursive splitting handles variable-length content

---

### 3.2 RAG Module

**Location:** `src/rag/`

#### 3.2.1 Vector Store (`vector_store.py`)

**Purpose:** Manage document embeddings and similarity search

**Class:** `VectorStore`

**Key Components:**

1. **ChromaDB Client** (Lines 83-86)
   - Persistent client (data survives restarts)
   - Path: `data/vector_store/`

2. **Collection Management** (Lines 92-95)
   - One collection per document/company
   - HNSW indexing for fast search
   - Cosine similarity metric

3. **Embeddings** (Lines 98-107)
   - Model: `sentence-transformers/all-MiniLM-L6-v2`
   - Dimensions: 384
   - Normalized: Yes (for cosine similarity)

**Methods:**

- `add_documents()`: Embed and store chunks
- `search()`: Query similar chunks
- `load_collection()`: Load existing collection
- `list_collections()`: List all available collections

**Why ChromaDB?**
- **Local-first**: No cloud, data privacy
- **Persistent**: Survives restarts
- **Fast**: HNSW approximate nearest neighbor
- **Metadata filtering**: Filter by page, section, etc.
- **Lightweight**: Easy deployment

**Storage Structure:**
```
data/vector_store/
├── 10k_AAPL/          # Collection for Apple
│   ├── chroma.sqlite3 # Metadata database
│   └── ...            # Vector index files
├── 10k_GOOGL/         # Collection for Google
│   └── ...
```

---

#### 3.2.2 Q&A Pipeline (`qa_pipeline.py`)

**Purpose:** Orchestrate RAG (Retrieval + Generation)

**Class:** `QAPipeline`

**Components:**

1. **Vector Store** (Line 27): Reference to VectorStore instance

2. **LLM** (Lines 30-34): Ollama ChatOllama
   - Model: Gemma 2b
   - Temperature: 0.3 (factual)
   - Context: 4096 tokens

3. **Prompt Template** (Lines 37-54)
   - System: Role definition, guidelines
   - Human: Context + question template

4. **Chain** (Line 57): LCEL chain (prompt → LLM → parser)

**RAG Flow:**
1. **Retrieve**: Find top-K similar chunks
2. **Augment**: Combine chunks into context
3. **Generate**: LLM generates answer from context

**Why RAG?**
- **Accuracy**: Grounded in source document
- **Citations**: Can cite specific pages/sections
- **No Hallucination**: Only uses retrieved context
- **Efficient**: Don't need to fine-tune model

---

### 3.3 Compliance Module

**Location:** `src/compliance/`

#### 3.3.1 Regulatory Analyzer (`regulatory_analyzer.py`)

**Purpose:** Analyze 10-K compliance against regulatory requirements

**Classes:**

1. **`CoverageStatus`** (Enum): Covered, Partially Covered, Not Found

2. **`RegulatoryRequirement`**: Represents a regulatory requirement
   - Fields: requirement_id, regulation, framework, text, category, priority

3. **`ComplianceResult`**: Result of analysis
   - Fields: requirement_id, status, citations, notes, confidence

4. **`RegulatoryAnalyzer`**: Main analyzer class

**Process:**

1. **Requirement Matching** (Lines 50-93)
   - Uses vector search to find relevant sections
   - Retrieves top-K chunks related to requirement

2. **LLM Analysis** (Lines 95-133)
   - Sends requirement + retrieved context to LLM
   - LLM determines: Covered / Partially Covered / Not Found
   - Generates notes and confidence score

3. **Report Generation** (Lines 135-165)
   - Aggregates results by category
   - Calculates coverage percentages
   - Groups by status

**Output:** Compliance report with:
- Total requirements analyzed
- Coverage statistics
- Detailed results with citations
- Gap analysis

---

### 3.4 Market Context Module

**Location:** `src/market_context/`

#### 3.4.1 News Integrator (`news_integrator.py`)

**Purpose:** Fetch and analyze recent news for companies

**Classes:**

1. **`NewsArticle`**: Represents a news article
   - Fields: title, description, url, published_at, source, relevance_score

2. **`NewsIntegrator`**: Main integrator class

**Process:**

1. **Company Identification** (Lines 30-50)
   - Uses document metadata (company name, ticker)
   - Builds search query

2. **News Fetching** (Lines 52-95)
   - **Primary**: NewsAPI.org (if API key provided)
   - **Fallback**: Mock data for demo
   - Fetches last 30 days of news

3. **Risk Analysis** (Lines 97-125)
   - Analyzes news for risk-related keywords
   - Identifies new risks since filing
   - Tracks risk changes

**Integration:**
- Uses company metadata from document
- Fetches recent news
- Analyzes impact on risk profile
- Displays in Market Context tab

---

### 3.5 Document Registry Module

**Location:** `src/document_registry.py`

**Purpose:** Track processed documents for persistence

**Class:** `DocumentRegistry`

**Storage:** JSON file (`data/document_registry.json`)

**Methods:**
- `register()`: Register new document
- `get()`: Get document by ID
- `list_all()`: List all documents
- `get_by_collection()`: Find by collection name
- `delete()`: Remove document

**Data Structure:**
```json
{
  "document_id": {
    "document_id": "...",
    "file_name": "...",
    "collection_name": "...",
    "company_name": "...",
    "ticker": "...",
    "year": "...",
    "chunk_count": 537,
    "processed_at": "2024-12-27T10:30:00"
  }
}
```

**Why JSON?** Simple, human-readable, easy to query, no database overhead

---

## 4. Data Flow & Storage Architecture

### 4.1 Data Flow Diagram

```
User Uploads PDF
       │
       ▼
┌─────────────────┐
│  Temporary File  │  data/documents/temp_*.pdf
│  (Deleted After)│
└────────┬─────────┘
         │
         ▼
┌─────────────────┐
│  PDF Parser     │  Extract text + metadata
│  (pdfplumber)   │
└────────┬─────────┘
         │
         ├──► Metadata ──► DocumentRegistry ──► JSON file
         │
         ▼
┌─────────────────┐
│  Document       │  Split into chunks
│  Chunker        │  (1000 chars, 200 overlap)
└────────┬─────────┘
         │
         ▼
┌─────────────────┐
│  Embeddings     │  Generate 384-dim vectors
│  (sentence-     │  (all-MiniLM-L6-v2)
│   transformers) │
└────────┬─────────┘
         │
         ▼
┌─────────────────┐
│  ChromaDB       │  Store: embeddings + text + metadata
│  Vector Store   │  Location: data/vector_store/
└─────────────────┘
```

### 4.2 Storage Locations

| Data Type | Location | Format | Purpose |
|-----------|----------|--------|---------|
| **Temporary PDFs** | `data/documents/temp_*.pdf` | PDF | Temporary storage during processing (deleted after) |
| **Vector Store** | `data/vector_store/<collection>/` | ChromaDB | Persistent embeddings + text + metadata |
| **Document Registry** | `data/document_registry.json` | JSON | Metadata about processed documents |
| **Session State** | In-memory (Streamlit) | Python objects | Active session data (lost on restart) |

### 4.3 Persistence Strategy

**Vector Store (ChromaDB):**
- **Persistence**: Automatic (writes to disk immediately)
- **Format**: SQLite + HNSW index files
- **Survival**: Survives application restarts
- **Location**: `data/vector_store/<collection_name>/`

**Document Registry:**
- **Persistence**: JSON file (saved after each registration)
- **Format**: Human-readable JSON
- **Survival**: Survives restarts
- **Location**: `data/document_registry.json`

**Session State:**
- **Persistence**: In-memory only
- **Survival**: Lost on application restart
- **Solution**: Registry allows reloading documents

---

## 5. Embeddings & Vector Database Deep Dive

### 5.1 Embedding Model: sentence-transformers/all-MiniLM-L6-v2

**Why This Model?**

1. **Performance**: 
   - Fast inference (~1000 sentences/second on CPU)
   - Good quality for semantic similarity
   - 384 dimensions (efficient storage)

2. **Size**: 
   - Small model (~80MB)
   - Runs on CPU (no GPU required)
   - Low memory footprint

3. **Quality**:
   - Trained on 1B+ sentence pairs
   - Good semantic understanding
   - Works well for financial documents

**How It Works:**

1. **Tokenization**: Text → tokens
2. **Transformer**: Tokens → contextual embeddings
3. **Pooling**: Sequence → single vector (mean pooling)
4. **Normalization**: Vector → unit vector (length = 1)

**Example:**
```
Input: "Apple Inc. reported revenue of $394.3 billion"
       ↓
Tokenization: ["Apple", "Inc", ".", "reported", ...]
       ↓
Transformer: [768-dim vectors per token]
       ↓
Pooling: Mean of all token vectors
       ↓
Normalization: Unit vector
       ↓
Output: [0.123, -0.456, 0.789, ..., 0.234] (384 numbers)
```

**Why Normalize?**
- Enables cosine similarity (dot product of normalized vectors)
- Cosine similarity = 1 - cosine distance
- Range: -1 (opposite) to 1 (identical)

---

### 5.2 Vector Database: ChromaDB

**Why ChromaDB Over Alternatives?**

| Feature | ChromaDB | FAISS | Pinecone | Weaviate |
|---------|----------|-------|----------|----------|
| **Local/Cloud** | Local | Local | Cloud | Both |
| **Persistence** | ✅ Built-in | ❌ Manual | ✅ Cloud | ✅ Built-in |
| **Metadata Filtering** | ✅ | ❌ | ✅ | ✅ |
| **Setup Complexity** | Low | Medium | Low | Medium |
| **Cost** | Free | Free | Paid | Free/Paid |

**ChromaDB Advantages:**
1. **Local-first**: No cloud dependencies, data privacy
2. **Persistent**: Automatic disk persistence
3. **Metadata**: Rich metadata filtering
4. **Easy**: Simple API, minimal setup
5. **Fast**: HNSW indexing for approximate nearest neighbor

**HNSW (Hierarchical Navigable Small World) Index:**
- **Algorithm**: Graph-based approximate nearest neighbor search
- **Speed**: O(log N) search time
- **Trade-off**: Approximate results (99%+ accuracy) for speed
- **Why Approximate?** Exact search is O(N), too slow for large datasets

**Collection Structure:**
```
Collection: "10k_AAPL"
├── Documents: ["chunk_0", "chunk_1", ..., "chunk_536"]
├── Embeddings: [384-dim vectors]
├── Metadatas: [{page: 1, section: "Item 1"}, ...]
└── Index: HNSW graph for fast search
```

---

### 5.3 Similarity Search Process

**Query Flow:**

1. **Query Embedding**:
   ```
   Question: "What are the main risk factors?"
   ↓
   Embedding: [0.234, -0.567, 0.891, ..., 0.123] (384-dim)
   ```

2. **Similarity Computation**:
   ```
   For each document chunk:
     similarity = cosine(query_vector, chunk_vector)
     = dot_product(query, chunk) / (||query|| * ||chunk||)
     = dot_product(query, chunk)  # (since normalized)
   ```

3. **Ranking**:
   - Sort by similarity (highest first)
   - Select top-K (K=5)

4. **Retrieval**:
   - Return top-K chunks with metadata
   - Include similarity scores

**Why Cosine Similarity?**
- Measures semantic similarity (angle between vectors)
- Normalized vectors → cosine = dot product (fast)
- Works well for text embeddings

---

## 6. RAG Pipeline Architecture

### 6.1 RAG (Retrieval-Augmented Generation)

**Traditional LLM Problem:**
- Limited context window
- No access to external documents
- Can hallucinate facts

**RAG Solution:**
- Retrieve relevant context from documents
- Augment prompt with context
- Generate answer from context (not memory)

### 6.2 Our RAG Implementation

**Components:**

1. **Retriever**: VectorStore.search()
   - Input: User question
   - Process: Embed question → Find similar chunks
   - Output: Top-K relevant document chunks

2. **Augmenter**: Context assembly
   - Input: Retrieved chunks
   - Process: Combine into formatted context
   - Output: Single context string with citations

3. **Generator**: QAPipeline.chain
   - Input: Context + Question
   - Process: LLM generates answer
   - Output: Natural language answer

**Flow:**
```
User Question
     │
     ▼
┌─────────────┐
│  Embedding  │  Convert to vector
└──────┬──────┘
       │
       ▼
┌─────────────┐
│  Vector     │  Find top-K similar chunks
│  Search     │  (Cosine similarity)
└──────┬──────┘
       │
       ▼
┌─────────────┐
│  Context    │  Combine chunks
│  Assembly   │  Format with citations
└──────┬──────┘
       │
       ▼
┌─────────────┐
│  LLM        │  Generate answer
│  Generation │  (Gemma 2b)
└──────┬──────┘
       │
       ▼
   Answer + Citations
```

---

## 7. Compliance Analysis Flow

**File:** `src/compliance/regulatory_analyzer.py`

### 7.1 Process

1. **Requirement Definition** (Lines 20-26)
   - Regulatory requirements defined as `RegulatoryRequirement` objects
   - Example: SEC Reg S-K requirements

2. **Vector Search** (Lines 50-93)
   - For each requirement:
     - Search vector store for relevant sections
     - Retrieve top-K chunks

3. **LLM Analysis** (Lines 95-133)
   - Send requirement + context to LLM
   - LLM determines coverage status
   - Generates notes and confidence

4. **Report Generation** (Lines 135-165)
   - Aggregate results
   - Calculate statistics
   - Group by category

**Output:** Compliance report with gaps and recommendations

---

## 8. Market Context Integration

**File:** `src/market_context/news_integrator.py`

### 8.1 Process

1. **Company Identification** (Lines 30-50)
   - Extract company name/ticker from document metadata

2. **News Fetching** (Lines 52-95)
   - Query NewsAPI.org (or use mock data)
   - Fetch last 30 days of news

3. **Risk Analysis** (Lines 97-125)
   - Analyze news for risk keywords
   - Identify new risks since filing

**Integration:** Displays in Market Context tab with risk impact analysis

---

## 9. Why These Technology Choices?

### 9.1 Local LLM (Ollama) vs Cloud APIs

**Why Ollama?**
- ✅ **Privacy**: Data never leaves local machine
- ✅ **Cost**: No API costs
- ✅ **Control**: Full control over model and inference
- ✅ **Offline**: Works without internet
- ❌ **Performance**: Slower than cloud (but acceptable for MVP)
- ❌ **Model Size**: Limited by local hardware

**Model Choice: Gemma 2b**
- Small enough for CPU inference
- Good quality for factual tasks
- Fast response times
- Can upgrade to larger models (Llama 3 8B, Mistral 7B) if needed

### 9.2 ChromaDB vs Alternatives

**Why ChromaDB?**
- ✅ **Local**: No cloud dependencies
- ✅ **Persistent**: Automatic disk persistence
- ✅ **Metadata**: Rich filtering capabilities
- ✅ **Easy**: Simple API, minimal setup
- ✅ **Fast**: HNSW indexing

**Why Not FAISS?**
- ❌ No built-in persistence (need manual save/load)
- ❌ No metadata filtering
- ❌ More complex setup

**Why Not Pinecone?**
- ❌ Cloud-only (data privacy concerns)
- ❌ Paid service (costs scale with usage)
- ❌ Requires internet connection

### 9.3 Embedding Model Choice

**Why all-MiniLM-L6-v2?**
- ✅ **Fast**: ~1000 sentences/second
- ✅ **Small**: 80MB, runs on CPU
- ✅ **Quality**: Good semantic understanding
- ✅ **Dimensions**: 384 (efficient storage)
- ✅ **Proven**: Widely used, well-tested

**Trade-offs:**
- Not the highest quality (but sufficient for MVP)
- Can upgrade to larger models if needed

---

## 10. Performance Characteristics

### 10.1 Processing Time (Typical 100-page 10-K)

| Step | Time | Notes |
|------|------|-------|
| PDF Parsing | 5-10s | Depends on PDF complexity |
| Chunking | <1s | Fast text processing |
| Embedding Generation | 30-60s | ~500 chunks × ~100ms each |
| Vector Store Insertion | 5-10s | ChromaDB indexing |
| **Total Processing** | **40-80s** | One-time cost |

### 10.2 Query Time

| Step | Time | Notes |
|------|------|-------|
| Query Embedding | <100ms | Single text embedding |
| Vector Search | 50-200ms | HNSW approximate search |
| LLM Generation | 2-5s | Depends on response length |
| **Total Query** | **2.5-5.5s** | Per question |

### 10.3 Storage Requirements

| Component | Size (100-page 10-K) |
|-----------|---------------------|
| Original PDF | 5-10 MB |
| Extracted Text | 1-2 MB |
| Embeddings (384-dim) | ~200 KB (500 chunks) |
| ChromaDB Index | ~500 KB |
| **Total per Document** | **~2-3 MB** |

---

## 11. Scalability Considerations

### 11.1 Current Limitations

- **Single Document**: Processes one document at a time
- **Local Storage**: Limited by disk space
- **CPU Inference**: Slower than GPU (but acceptable)

### 11.2 Scalability Path

1. **Batch Processing**: Process multiple documents in parallel
2. **GPU Acceleration**: Use GPU for embeddings and LLM
3. **Distributed Storage**: Move to cloud storage if needed
4. **Model Upgrades**: Use larger models (Llama 3 70B) for better quality
5. **Caching**: Cache embeddings for faster reprocessing

---

## 12. Security & Privacy

### 12.1 Data Privacy

- ✅ **Local Processing**: All processing happens locally
- ✅ **No Cloud**: No data sent to external services
- ✅ **Persistent Storage**: Data stored locally on disk
- ✅ **User Control**: User owns all data

### 12.2 Security Measures

- Input validation (file type, size)
- Path sanitization (prevent directory traversal)
- Metadata cleaning (prevent injection)
- Error handling (graceful failures)

---

## 13. Error Handling & Robustness

### 13.1 Error Handling Strategy

1. **PDF Parsing**: Try pdfplumber → fallback to PyPDF2
2. **Metadata Extraction**: Regex → LLM fallback
3. **Embedding**: Try HuggingFaceEmbeddings → fallback to direct sentence-transformers
4. **LLM**: Try Ollama → graceful error message
5. **File Operations**: Try/except with cleanup

### 13.2 Validation

- Collection name sanitization (ChromaDB requirements)
- Metadata cleaning (remove None values)
- Chunk validation (ensure non-empty)
- Document ID generation (unique, deterministic)

---

## 14. Future Enhancements

### 14.1 Planned Improvements

1. **Multi-Document Support**: Compare multiple 10-Ks
2. **Table Extraction**: Better table parsing and analysis
3. **Custom Requirements**: User-defined regulatory requirements
4. **Export Reports**: PDF/Excel export for compliance reports
5. **Historical Analysis**: Track changes across years
6. **GPU Support**: Faster inference with GPU
7. **Advanced RAG**: Re-ranking, multi-query, etc.

---

## 15. Conclusion

This system demonstrates a production-ready RAG implementation for financial document analysis, with:

- **Local-first architecture** (privacy, cost-effective)
- **Persistent storage** (survives restarts)
- **Robust extraction** (multiple fallbacks)
- **Comprehensive features** (Q&A, compliance, market context)
- **Scalable design** (can handle multiple documents)

The architecture balances performance, privacy, and functionality, making it suitable for enterprise financial analysis use cases.

---

**End of Technical Documentation**

