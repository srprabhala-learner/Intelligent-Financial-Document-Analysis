"""Streamlit UI for 10-K Q&A and Compliance Analysis."""

import streamlit as st
import os
from pathlib import Path
import sys

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from typing import Dict, Optional
from src.document_processor import PDFParser, DocumentChunker
from src.rag import VectorStore, QAPipeline
from src.compliance import RegulatoryAnalyzer, RegulatoryRequirement, CoverageStatus
from src.market_context import NewsIntegrator
from src.document_processor.pdf_parser import DocumentMetadata
from src.document_registry import DocumentRegistry, DocumentRecord
from typing import Dict


# Page config
st.set_page_config(
    page_title="10-K Intelligent Analysis",
    page_icon="📊",
    layout="wide"
)

# Initialize session state
if 'vector_store' not in st.session_state:
    st.session_state.vector_store = None
if 'qa_pipeline' not in st.session_state:
    st.session_state.qa_pipeline = None
if 'document_metadata' not in st.session_state:
    st.session_state.document_metadata = None
if 'document_processed' not in st.session_state:
    st.session_state.document_processed = False
if 'current_document_id' not in st.session_state:
    st.session_state.current_document_id = None
if 'document_registry' not in st.session_state:
    st.session_state.document_registry = DocumentRegistry()


def process_document(uploaded_file, metadata_override: Dict = None):
    """Process uploaded PDF document."""
    with st.spinner("Processing document..."):
        # Save uploaded file temporarily
        temp_path = f"data/documents/temp_{uploaded_file.name}"
        os.makedirs("data/documents", exist_ok=True)
        
        with open(temp_path, "wb") as f:
            f.write(uploaded_file.getbuffer())
        
        # Parse PDF
        parser = PDFParser()
        chunks, metadata = parser.parse(temp_path)
        
        # Apply manual overrides if provided
        if metadata_override:
            if metadata_override.get('company_name'):
                metadata.company_name = metadata_override['company_name']
            if metadata_override.get('ticker'):
                metadata.ticker = metadata_override['ticker']
            if metadata_override.get('year'):
                metadata.year = metadata_override['year']
        
        # Chunk documents
        chunker = DocumentChunker(chunk_size=1000, chunk_overlap=200)
        chunked_docs = chunker.chunk_document(chunks, metadata={
            'company_name': metadata.company_name,
            'ticker': metadata.ticker,
            'year': metadata.year
        })
        
        # Create vector store with sanitized collection name
        # Use ticker if available, otherwise use company name, fallback to document hash
        from src.rag.vector_store import sanitize_collection_name
        
        if metadata.ticker:
            collection_name = f"10k_{metadata.ticker}"
        elif metadata.company_name:
            collection_name = f"10k_{metadata.company_name}"
        else:
            # Use file name hash as fallback
            import hashlib
            file_hash = hashlib.md5(uploaded_file.name.encode()).hexdigest()[:8]
            collection_name = f"10k_doc_{file_hash}"
        
        sanitized_name = sanitize_collection_name(collection_name)
        
        vector_store = VectorStore(
            persist_directory="data/vector_store",
            collection_name=sanitized_name
        )
        
        # Add documents to vector store
        # Filter out None values from metadata
        documents_to_add = []
        for chunk in chunked_docs:
            chunk_metadata = {
                'page_number': chunk.page_number,
            }
            # Only add section_name if it's not None
            if chunk.section_name:
                chunk_metadata['section_name'] = chunk.section_name
            # Add other metadata, filtering out None values
            if chunk.metadata:
                for key, value in chunk.metadata.items():
                    if value is not None:
                        chunk_metadata[key] = value
            
            documents_to_add.append({
                'text': chunk.text,
                'metadata': chunk_metadata
            })
        
        vector_store.add_documents(
            documents_to_add,
            document_id=uploaded_file.name
        )
        
        # Initialize Q&A pipeline
        qa_pipeline = QAPipeline(vector_store)
        
        # Generate document ID
        import hashlib
        document_id = hashlib.md5(f"{uploaded_file.name}_{metadata.company_name or ''}_{metadata.year or ''}".encode()).hexdigest()
        
        # Register document in registry
        registry = st.session_state.document_registry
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
        
        # Store in session state
        st.session_state.vector_store = vector_store
        st.session_state.qa_pipeline = qa_pipeline
        st.session_state.document_metadata = metadata
        st.session_state.document_processed = True
        st.session_state.current_document_id = document_id
        
        # Clean up temp file
        os.remove(temp_path)
        
        return True


def main():
    """Main Streamlit app."""
    st.title("📊 Intelligent 10-K Document Analysis")
    st.markdown("**AI-Powered Q&A, Compliance Analysis, and Market Context**")
    
    # Sidebar
    with st.sidebar:
        st.header("📁 Document Management")
        
        # Load existing documents
        registry = st.session_state.document_registry
        existing_docs = registry.list_all()
        
        if existing_docs:
            st.subheader("📚 Previously Processed Documents")
            
            # Create selection list
            doc_options = {}
            for doc in existing_docs:
                display_name = f"{doc.company_name or doc.file_name}"
                if doc.ticker:
                    display_name += f" ({doc.ticker})"
                if doc.year:
                    display_name += f" - {doc.year}"
                doc_options[display_name] = doc
            
            selected_doc_name = st.selectbox(
                "Select a document:",
                options=["-- Upload New Document --"] + list(doc_options.keys()),
                key="doc_selector"
            )
            
            if selected_doc_name != "-- Upload New Document --" and selected_doc_name in doc_options:
                selected_doc = doc_options[selected_doc_name]
                
                # Load selected document if not already loaded
                if (st.session_state.current_document_id != selected_doc.document_id or 
                    not st.session_state.document_processed):
                    
                    if st.button("📖 Load Document", type="primary"):
                        with st.spinner("Loading document..."):
                            # Load vector store
                            vector_store = VectorStore.load_collection(
                                collection_name=selected_doc.collection_name
                            )
                            
                            # Initialize Q&A pipeline
                            qa_pipeline = QAPipeline(vector_store)
                            
                            # Create metadata object
                            metadata = DocumentMetadata(
                                company_name=selected_doc.company_name,
                                ticker=selected_doc.ticker,
                                year=selected_doc.year,
                                form_type=selected_doc.form_type
                            )
                            
                            # Update session state
                            st.session_state.vector_store = vector_store
                            st.session_state.qa_pipeline = qa_pipeline
                            st.session_state.document_metadata = metadata
                            st.session_state.document_processed = True
                            st.session_state.current_document_id = selected_doc.document_id
                            
                            st.success("✅ Document loaded!")
                            st.rerun()
                
                # Show document info
                st.info(f"""
                **Company:** {selected_doc.company_name or 'N/A'}  
                **Ticker:** {selected_doc.ticker or 'N/A'}  
                **Year:** {selected_doc.year or 'N/A'}  
                **Form:** {selected_doc.form_type or 'N/A'}  
                **Chunks:** {selected_doc.chunk_count}  
                **Processed:** {selected_doc.processed_at[:10] if selected_doc.processed_at else 'N/A'}
                """)
        
        st.divider()
        st.subheader("📤 Upload New Document")
        
        uploaded_file = st.file_uploader(
            "Upload 10-K PDF",
            type=["pdf"],
            help="Upload a 10-K annual report PDF"
        )
        
        if uploaded_file and not st.session_state.document_processed:
            # Quick preview of extracted metadata before processing
            metadata_override = None
            with st.expander("🔍 Preview & Correct Metadata (Optional)", expanded=False):
                st.info("If metadata extraction is incorrect, you can correct it here before processing.")
                
                # Quick parse to preview metadata
                temp_path = f"data/documents/temp_preview_{uploaded_file.name}"
                os.makedirs("data/documents", exist_ok=True)
                
                preview_metadata = DocumentMetadata()
                try:
                    with open(temp_path, "wb") as f:
                        f.write(uploaded_file.getbuffer())
                    
                    parser = PDFParser()
                    preview_chunks, preview_metadata = parser.parse(temp_path)
                except Exception as e:
                    st.warning(f"Could not preview metadata: {e}")
                finally:
                    # Clean up temp file if it exists
                    if os.path.exists(temp_path):
                        try:
                            os.remove(temp_path)
                        except Exception:
                            pass
                
                col1, col2, col3 = st.columns(3)
                with col1:
                    company_name = st.text_input(
                        "Company Name:",
                        value=preview_metadata.company_name or "",
                        key="preview_company"
                    )
                with col2:
                    ticker = st.text_input(
                        "Ticker:",
                        value=preview_metadata.ticker or "",
                        key="preview_ticker"
                    ).upper()
                with col3:
                    year = st.text_input(
                        "Year:",
                        value=preview_metadata.year or "",
                        key="preview_year"
                    )
                
                if company_name or ticker or year:
                    metadata_override = {
                        'company_name': company_name if company_name else None,
                        'ticker': ticker if ticker else None,
                        'year': year if year else None
                    }
            
            if st.button("Process Document", type="primary"):
                if process_document(uploaded_file, metadata_override):
                    st.success("✅ Document processed successfully!")
                    st.rerun()
        
        if st.session_state.document_processed:
            st.success("✅ Document Ready")
            if st.session_state.document_metadata:
                doc_metadata = st.session_state.document_metadata
                # Handle both DocumentMetadata object and dict
                if hasattr(doc_metadata, 'company_name'):
                    # It's a DocumentMetadata object
                    company = doc_metadata.company_name or 'N/A'
                    ticker = doc_metadata.ticker or 'N/A'
                    year = doc_metadata.year or 'N/A'
                    form = doc_metadata.form_type or 'N/A'
                else:
                    # It's a dict
                    company = doc_metadata.get('company_name', 'N/A')
                    ticker = doc_metadata.get('ticker', 'N/A')
                    year = doc_metadata.get('year', 'N/A')
                    form = doc_metadata.get('form_type', 'N/A')
                
                st.info(f"""
                **Company:** {company}  
                **Ticker:** {ticker}  
                **Year:** {year}  
                **Form:** {form}
                """)
            
            if st.button("🔄 Process New Document"):
                st.session_state.document_processed = False
                st.session_state.vector_store = None
                st.session_state.qa_pipeline = None
                st.session_state.current_document_id = None
                st.rerun()
    
    # Main content
    if not st.session_state.document_processed:
        st.info("👈 Please upload a 10-K PDF document to get started.")
        return
    
    # Tabs
    tab1, tab2, tab3 = st.tabs(["💬 Q&A", "✅ Compliance Mode", "📰 Market Context"])
    
    # Tab 1: Q&A
    with tab1:
        st.header("Ask Questions About the 10-K")
        
        question = st.text_input(
            "Enter your question:",
            placeholder="e.g., What are the main risk factors mentioned in the document?"
        )
        
        if st.button("Ask", type="primary") and question:
            with st.spinner("Searching document and generating answer..."):
                result = st.session_state.qa_pipeline.answer_question(question)
                
                # Display answer
                st.subheader("Answer")
                st.write(result['answer'])
                
                # Display citations
                if result['citations']:
                    st.subheader("📚 Citations")
                    for i, citation in enumerate(result['citations'], 1):
                        with st.expander(f"Source {i}: Page {citation['page']}, {citation['section']}"):
                            st.write(citation['snippet'])
    
    # Tab 2: Compliance Mode
    with tab2:
        st.header("Regulatory Compliance Analysis")
        
        # Sample regulatory requirements (in production, load from database)
        st.subheader("Select Regulatory Framework")
        framework = st.selectbox(
            "Framework:",
            ["SEC 10-K Requirements (Reg S-K)", "Basel III (Banks)", "ESG Disclosure (TCFD)", "Custom"]
        )
        
        if st.button("Run Compliance Analysis", type="primary"):
            # Sample requirements for demo
            sample_requirements = [
                RegulatoryRequirement(
                    requirement_id="SEC-1",
                    regulation="SEC",
                    framework="Reg S-K",
                    text="Disclosure of risk factors that may affect the company's business, financial condition, or results of operations.",
                    category="Risk Factors",
                    priority=5
                ),
                RegulatoryRequirement(
                    requirement_id="SEC-2",
                    regulation="SEC",
                    framework="Reg S-K",
                    text="Description of the company's business, including principal products and services.",
                    category="Business Description",
                    priority=5
                ),
                RegulatoryRequirement(
                    requirement_id="SEC-3",
                    regulation="SEC",
                    framework="Reg S-K",
                    text="Discussion and analysis of financial condition and results of operations (MD&A).",
                    category="MD&A",
                    priority=5
                )
            ]
            
            with st.spinner("Analyzing compliance..."):
                analyzer = RegulatoryAnalyzer(st.session_state.vector_store)
                results = analyzer.analyze_requirements(sample_requirements)
                report = analyzer.generate_compliance_report(results)
                
                # Display summary
                col1, col2, col3, col4 = st.columns(4)
                col1.metric("Total Requirements", report['total_requirements'])
                col2.metric("Covered", report['covered'], f"{report['coverage_percentage']:.1f}%")
                col3.metric("Partially Covered", report['partially_covered'])
                col4.metric("Not Found", report['not_found'])
                
                # Display detailed results
                st.subheader("Detailed Results")
                for result in results:
                    status_color = {
                        CoverageStatus.COVERED: "🟢",
                        CoverageStatus.PARTIALLY_COVERED: "🟡",
                        CoverageStatus.NOT_FOUND: "🔴"
                    }
                    
                    with st.expander(f"{status_color[result.status]} {result.requirement_id}: {result.requirement_text[:100]}..."):
                        st.write(f"**Status:** {result.status.value}")
                        st.write(f"**Notes:** {result.notes}")
                        st.write(f"**Confidence:** {result.confidence:.2f}")
                        
                        if result.citations:
                            st.write("**Citations:**")
                            for cit in result.citations:
                                st.write(f"- Page {cit['page']}, {cit['section']}")
    
    # Tab 3: Market Context
    with tab3:
        st.header("Market Context & Recent News")
        
        if st.session_state.document_metadata:
            doc_metadata = st.session_state.document_metadata
            
            # Handle both DocumentMetadata object and dict
            if hasattr(doc_metadata, 'company_name'):
                company_name = doc_metadata.company_name or "Company"
                ticker = doc_metadata.ticker
            else:
                company_name = doc_metadata.get('company_name', 'Company')
                ticker = doc_metadata.get('ticker')
            
            if st.button("Fetch Recent News", type="primary"):
                with st.spinner("Fetching news..."):
                    news_integrator = NewsIntegrator()
                    news_articles = news_integrator.get_company_news(
                        company_name=company_name,
                        ticker=ticker,
                        days=30,
                        max_results=10
                    )
                    
                    st.subheader(f"Recent News for {company_name}")
                    
                    for article in news_articles:
                        with st.container():
                            st.markdown(f"### {article.title}")
                            st.write(article.description)
                            st.caption(f"Source: {article.source} | {article.published_at}")
                            st.markdown(f"[Read more]({article.url})")
                            st.divider()
                    
                    # Risk analysis
                    st.subheader("Risk Impact Analysis")
                    risk_analysis = news_integrator.analyze_risk_changes(news_articles, [])
                    
                    if risk_analysis['new_risks']:
                        st.warning("⚠️ New risks identified from recent news:")
                        for risk in risk_analysis['new_risks']:
                            st.write(f"- **{risk['source']}**")
                            st.write(f"  {risk['description']}")
        else:
            st.info("Document metadata not available for news search.")


if __name__ == "__main__":
    main()

