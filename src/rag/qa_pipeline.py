"""Q&A Pipeline using RAG with local LLM (Ollama)."""

from typing import List, Dict, Optional
from langchain_ollama import ChatOllama
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from .vector_store import VectorStore


class QAPipeline:
    """RAG-based Q&A pipeline."""
    
    def __init__(
        self,
        vector_store: VectorStore,
        model_name: str = "gemma:2b",
        temperature: float = 0.3
    ):
        """
        Initialize Q&A pipeline.
        
        Args:
            vector_store: VectorStore instance
            model_name: Ollama model name
            temperature: Model temperature
        """
        self.vector_store = vector_store
        
        # Initialize LLM
        self.llm = ChatOllama(
            model=model_name,
            temperature=temperature,
            num_ctx=4096
        )
        
        # Create prompt template
        self.prompt_template = ChatPromptTemplate.from_messages([
            ("system", """You are a financial analyst assistant specializing in 10-K document analysis.
Your role is to provide accurate, concise answers based ONLY on the provided context from the 10-K document.
Always cite your sources with page numbers and section names when available.

Guidelines:
- Answer based solely on the provided context
- If information is not in the context, say so clearly
- Always include citations in format: [Section Name, Page X]
- Be precise and factual
- For financial figures, include the exact numbers from the document"""),
            ("human", """Context from 10-K document:
{context}

Question: {question}

Provide a clear, concise answer with citations:""")
        ])
        
        # Create chain
        self.chain = self.prompt_template | self.llm | StrOutputParser()
    
    def answer_question(
        self,
        question: str,
        k: int = 5,
        filter_metadata: Optional[Dict] = None
    ) -> Dict:
        """
        Answer a question using RAG.
        
        Args:
            question: User's question
            k: Number of chunks to retrieve
            filter_metadata: Optional metadata filters
            
        Returns:
            Dictionary with answer, citations, and sources
        """
        # Retrieve relevant chunks
        retrieved_docs = self.vector_store.search(
            query=question,
            k=k,
            filter_metadata=filter_metadata
        )
        
        if not retrieved_docs:
            return {
                'answer': "I couldn't find relevant information in the document to answer this question.",
                'citations': [],
                'sources': []
            }
        
        # Format context
        context_parts = []
        citations = []
        sources = []
        
        for doc in retrieved_docs:
            text = doc['text']
            metadata = doc.get('metadata', {})
            page = metadata.get('page_number', 'Unknown')
            section = metadata.get('section_name', 'Unknown Section')
            
            context_parts.append(f"[Page {page}, {section}]\n{text}")
            citations.append({
                'page': page,
                'section': section,
                'snippet': text[:200] + "..." if len(text) > 200 else text
            })
            sources.append(doc)
        
        context = "\n\n---\n\n".join(context_parts)
        
        # Generate answer
        try:
            answer = self.chain.invoke({
                "context": context,
                "question": question
            })
        except Exception as e:
            answer = f"Error generating answer: {str(e)}"
        
        return {
            'answer': answer,
            'citations': citations,
            'sources': sources,
            'retrieved_chunks': len(retrieved_docs)
        }

