# Intelligent Financial Document Analysis & Risk Assessment System

An AI-powered system for analyzing 10-K documents with Q&A, compliance checking, and market context integration.

## 🎯 Features

### Core Features (MVP)

1. **Intelligent 10-K Q&A**
   - Upload 10-K PDF documents
   - Ask natural-language questions
   - Get answers with citations (page and section)
   - Semantic search using RAG (Retrieval Augmented Generation)

2. **Compliance Mode - Regulatory Gap Analysis**
   - Analyze 10-K against regulatory requirements
   - Support for SEC Reg S-K, Basel III, ESG frameworks
   - Generate compliance coverage reports
   - Identify gaps and missing disclosures

3. **Market Context - Live News Integration**
   - Fetch recent news for the company
   - Analyze risk changes since filing
   - Integrate market context into analysis

## 🚀 Quick Start

### Prerequisites

- Python 3.10 or higher
- Ollama installed and running (for local LLM)
- At least 8GB RAM recommended

### 1. Install Ollama

```bash
# Linux/macOS
curl -fsSL https://ollama.com/install.sh | sh

# Or download from https://ollama.com
```

### 2. Pull Required Model

```bash
ollama pull gemma:2b
```

### 3. Set Up Virtual Environment

```bash
# Create virtual environment
python3 -m venv .venv

# Activate virtual environment
source .venv/bin/activate  # Linux/macOS
# OR
.venv\Scripts\activate  # Windows
```

### 4. Install Dependencies

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

### 5. Configure Environment (Optional)

```bash
# Copy example env file
cp .env.example .env

# Edit .env and add your News API key (optional)
# Get free API key from https://newsapi.org/
```

### 6. Run the Application

```bash
streamlit run app.py
```

The application will open in your browser at `http://localhost:8501`

## 📁 Project Structure

```
Intelligent Financial Document Analysis/
├── app.py                          # Main Streamlit entry point
├── requirements.txt                # Python dependencies
├── README.md                       # This file
├── .env.example                    # Environment variables template
├── src/
│   ├── __init__.py
│   ├── document_processor/        # PDF parsing and chunking
│   │   ├── __init__.py
│   │   ├── pdf_parser.py          # PDF parser with metadata extraction
│   │   └── chunker.py             # Document chunking
│   ├── rag/                        # RAG pipeline
│   │   ├── __init__.py
│   │   ├── vector_store.py        # Vector store (ChromaDB)
│   │   └── qa_pipeline.py         # Q&A pipeline with Ollama
│   ├── compliance/                 # Compliance analysis
│   │   ├── __init__.py
│   │   └── regulatory_analyzer.py # Regulatory gap analysis
│   ├── market_context/             # News integration
│   │   ├── __init__.py
│   │   └── news_integrator.py     # News API integration
│   └── ui/
│       └── streamlit_app.py       # Streamlit UI
├── data/
│   ├── documents/                  # Uploaded PDFs (temporary)
│   ├── vector_store/               # ChromaDB vector store
│   └── regulations/                # Regulatory requirements (future)
└── tests/                          # Unit tests (future)
```

## 🎮 Usage Guide

### 1. Upload and Process Document

1. Click "Upload 10-K PDF" in the sidebar
2. Select your 10-K PDF file
3. Click "Process Document"
4. Wait for processing to complete (first time may take a few minutes)

### 2. Ask Questions (Q&A Tab)

1. Navigate to the "💬 Q&A" tab
2. Enter your question in the text box
3. Click "Ask"
4. View the answer with citations
5. Expand citations to see source text

**Example Questions:**
- "What are the main risk factors mentioned in the document?"
- "What was the company's revenue for the fiscal year?"
- "Describe the company's business model"
- "What are the key financial metrics?"

### 3. Compliance Analysis (Compliance Mode Tab)

1. Navigate to the "✅ Compliance Mode" tab
2. Select a regulatory framework
3. Click "Run Compliance Analysis"
4. View compliance summary and detailed results
5. Review gaps and missing disclosures

### 4. Market Context (Market Context Tab)

1. Navigate to the "📰 Market Context" tab
2. Click "Fetch Recent News"
3. Review recent news articles
4. Check risk impact analysis

## 🔧 Configuration

### Ollama Model

Default model is `gemma:2b`. To use a different model:

1. Pull the model: `ollama pull <model_name>`
2. Edit `src/rag/qa_pipeline.py` and change `model_name` parameter

Recommended models:
- `gemma:2b` - Fast, good for MVP (default)
- `llama3:8b` - Better quality, slower
- `mistral:7b` - Balanced performance

### Vector Store

Vector store uses ChromaDB and persists to `data/vector_store/`. To reset:

```bash
rm -rf data/vector_store/
```

### News API

For production use, get a free API key from [NewsAPI.org](https://newsapi.org/):

1. Sign up for free account
2. Get API key
3. Add to `.env` file: `NEWS_API_KEY=your_key_here`

Without API key, the system uses mock news data for demonstration.

## 🐛 Troubleshooting

### Issue: Ollama not found

**Solution:** Make sure Ollama is installed and running:
```bash
ollama serve
```

### Issue: Model not found

**Solution:** Pull the required model:
```bash
ollama pull gemma:2b
```

### Issue: Out of memory

**Solution:** Use a smaller model or increase system RAM. Try `gemma:2b` instead of larger models.

### Issue: PDF parsing errors

**Solution:** Ensure PDF is not corrupted and contains extractable text. Scanned PDFs may require OCR preprocessing.

### Issue: Import errors

**Solution:** Make sure virtual environment is activated and all dependencies are installed:
```bash
pip install -r requirements.txt
```

## 📊 Technical Architecture

### Document Processing Pipeline

1. **PDF Parsing**: Extract text, tables, and metadata using pdfplumber/PyPDF2
2. **Metadata Extraction**: Extract company name, ticker, year, CUSIP, etc.
3. **Chunking**: Split document into semantically coherent chunks (1000 chars, 200 overlap)
4. **Embedding**: Generate embeddings using sentence-transformers
5. **Vector Store**: Store embeddings in ChromaDB for semantic search

### RAG Pipeline

1. **Query Embedding**: Convert user question to embedding
2. **Retrieval**: Find top-k relevant chunks using cosine similarity
3. **Context Assembly**: Combine retrieved chunks with metadata
4. **Generation**: Use Ollama LLM to generate answer from context
5. **Citation**: Extract page numbers and sections from metadata

### Compliance Analysis

1. **Requirement Matching**: Use vector search to find relevant sections
2. **LLM Analysis**: Determine coverage status (Covered/Partial/Not Found)
3. **Report Generation**: Aggregate results by category
4. **Gap Identification**: Highlight missing or incomplete disclosures

## 🚧 Future Enhancements

- [ ] Support for multiple document types (10-Q, 8-K, etc.)
- [ ] Advanced table extraction and analysis
- [ ] Custom regulatory requirement library
- [ ] Export compliance reports to PDF/Excel
- [ ] Multi-document comparison
- [ ] Historical trend analysis
- [ ] Integration with financial data APIs
- [ ] User authentication and document management
- [ ] Batch processing for multiple documents

## 📝 License

This project is for educational and demonstration purposes.

## 🤝 Contributing

This is an MVP project. Contributions and suggestions are welcome!

## 📧 Support

For issues or questions, please open an issue in the repository.

---

**Built with:** Python, Streamlit, LangChain, Ollama, ChromaDB, Sentence Transformers
