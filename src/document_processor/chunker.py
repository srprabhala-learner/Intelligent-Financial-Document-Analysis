"""Document chunking with semantic coherence and metadata preservation."""

from typing import List
from langchain_text_splitters import RecursiveCharacterTextSplitter
from .pdf_parser import DocumentChunk


class DocumentChunker:
    """Chunk documents into semantically coherent segments."""
    
    def __init__(
        self,
        chunk_size: int = 1000,
        chunk_overlap: int = 200,
        separators: List[str] = None
    ):
        """
        Initialize chunker.
        
        Args:
            chunk_size: Target chunk size in characters
            chunk_overlap: Overlap between chunks
            separators: List of separators to use for splitting
        """
        if separators is None:
            separators = ["\n\n\n", "\n\n", "\n", ". ", " ", ""]
        
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            separators=separators,
            length_function=len,
        )
    
    def chunk_document(
        self,
        chunks: List[DocumentChunk],
        metadata: dict = None
    ) -> List[DocumentChunk]:
        """
        Chunk document into semantically coherent segments.
        
        Args:
            chunks: List of DocumentChunk objects from parser
            metadata: Additional metadata to attach
            
        Returns:
            List of chunked DocumentChunk objects
        """
        chunked_docs = []
        
        for original_chunk in chunks:
            # Split the text
            text_chunks = self.text_splitter.split_text(original_chunk.text)
            
            for idx, text_chunk in enumerate(text_chunks):
                # Create new chunk with preserved metadata
                new_chunk = DocumentChunk(
                    text=text_chunk,
                    page_number=original_chunk.page_number,
                    section_name=original_chunk.section_name,
                    chunk_id=f"{original_chunk.chunk_id}_chunk_{idx}",
                    metadata={
                        **(original_chunk.metadata or {}),
                        **(metadata or {}),
                        "chunk_index": idx,
                        "total_chunks": len(text_chunks)
                    }
                )
                chunked_docs.append(new_chunk)
        
        return chunked_docs

