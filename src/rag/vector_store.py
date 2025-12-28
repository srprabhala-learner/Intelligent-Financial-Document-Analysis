"""Vector store for document embeddings and retrieval."""

import os
import re
from typing import List, Dict, Optional
from pathlib import Path
import chromadb
from chromadb.config import Settings

# Import HuggingFaceEmbeddings from langchain_huggingface
try:
    from langchain_huggingface import HuggingFaceEmbeddings
except ImportError:
    # Fallback: try langchain_community or use sentence-transformers directly
    try:
        from langchain_community.embeddings import HuggingFaceEmbeddings
    except ImportError:
        from sentence_transformers import SentenceTransformer
        HuggingFaceEmbeddings = None


def sanitize_collection_name(name: str) -> str:
    """
    Sanitize collection name to meet ChromaDB requirements:
    - 3-512 characters
    - Only [a-zA-Z0-9._-]
    - Must start and end with [a-zA-Z0-9]
    
    Args:
        name: Original collection name
        
    Returns:
        Sanitized collection name
    """
    # Replace spaces and special characters with underscores
    sanitized = re.sub(r'[^a-zA-Z0-9._-]', '_', name)
    
    # Remove leading/trailing non-alphanumeric characters
    sanitized = re.sub(r'^[^a-zA-Z0-9]+|[^a-zA-Z0-9]+$', '', sanitized)
    
    # Ensure it starts and ends with alphanumeric
    if not sanitized or not sanitized[0].isalnum():
        sanitized = 'doc_' + sanitized
    if not sanitized[-1].isalnum():
        sanitized = sanitized.rstrip('._-') + '_doc'
    
    # Ensure minimum length of 3
    if len(sanitized) < 3:
        sanitized = sanitized + '_doc'
    
    # Truncate to max 512 characters
    if len(sanitized) > 512:
        sanitized = sanitized[:512]
        # Ensure it still ends with alphanumeric
        sanitized = re.sub(r'[^a-zA-Z0-9]+$', '', sanitized)
        if len(sanitized) < 3:
            sanitized = 'doc_' + sanitized[:509]
    
    return sanitized


class VectorStore:
    """Vector store using ChromaDB for document embeddings."""
    
    def __init__(
        self,
        persist_directory: str = "data/vector_store",
        collection_name: str = "10k_documents",
        embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    ):
        """
        Initialize vector store.
        
        Args:
            persist_directory: Directory to persist vector store
            collection_name: Name of the collection
            embedding_model: HuggingFace model for embeddings
        """
        self.persist_directory = Path(persist_directory)
        self.persist_directory.mkdir(parents=True, exist_ok=True)
        
        # Initialize ChromaDB client
        self.client = chromadb.PersistentClient(
            path=str(self.persist_directory),
            settings=Settings(anonymized_telemetry=False)
        )
        
        # Sanitize collection name to meet ChromaDB requirements
        sanitized_name = sanitize_collection_name(collection_name)
        
        # Get or create collection
        self.collection = self.client.get_or_create_collection(
            name=sanitized_name,
            metadata={"hnsw:space": "cosine"}
        )
        
        # Initialize embeddings
        if HuggingFaceEmbeddings is not None:
            self.embeddings = HuggingFaceEmbeddings(
                model_name=embedding_model,
                model_kwargs={'device': 'cpu'},
                encode_kwargs={'normalize_embeddings': True}
            )
        else:
            # Fallback: use sentence-transformers directly
            self.embedding_model = SentenceTransformer(embedding_model)
            self.embeddings = None  # Will use direct model calls
    
    def add_documents(
        self,
        chunks: List[Dict],
        document_id: str = None
    ):
        """
        Add document chunks to vector store.
        
        Args:
            chunks: List of chunk dictionaries with 'text' and 'metadata'
            document_id: Optional document identifier
        """
        texts = [chunk['text'] for chunk in chunks]
        raw_metadatas = [chunk.get('metadata', {}) for chunk in chunks]
        
        # Filter out None values from metadata (ChromaDB doesn't accept None)
        def clean_metadata(metadata: Dict) -> Dict:
            """Remove None values and convert to strings where needed."""
            cleaned = {}
            for key, value in metadata.items():
                if value is not None:
                    # Convert to string if not already a valid type
                    if isinstance(value, (str, int, float, bool)):
                        cleaned[key] = value
                    else:
                        cleaned[key] = str(value)
            return cleaned
        
        metadatas = [clean_metadata(meta) for meta in raw_metadatas]
        
        # Generate embeddings
        if self.embeddings is not None:
            embeddings = self.embeddings.embed_documents(texts)
        else:
            # Use sentence-transformers directly
            embeddings = self.embedding_model.encode(texts, normalize_embeddings=True).tolist()
        
        # Generate IDs
        ids = [
            f"{document_id}_chunk_{i}" if document_id else f"chunk_{i}"
            for i in range(len(chunks))
        ]
        
        # Add to collection
        self.collection.add(
            embeddings=embeddings,
            documents=texts,
            metadatas=metadatas,
            ids=ids
        )
    
    def search(
        self,
        query: str,
        k: int = 5,
        filter_metadata: Optional[Dict] = None
    ) -> List[Dict]:
        """
        Search for similar documents.
        
        Args:
            query: Search query
            k: Number of results to return
            filter_metadata: Optional metadata filters
            
        Returns:
            List of relevant documents with scores
        """
        # Generate query embedding
        if self.embeddings is not None:
            query_embedding = self.embeddings.embed_query(query)
        else:
            # Use sentence-transformers directly
            query_embedding = self.embedding_model.encode([query], normalize_embeddings=True)[0].tolist()
        
        # Build where clause for filtering
        where = filter_metadata if filter_metadata else None
        
        # Search
        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=k,
            where=where
        )
        
        # Format results
        formatted_results = []
        if results['documents'] and len(results['documents'][0]) > 0:
            for i in range(len(results['documents'][0])):
                formatted_results.append({
                    'text': results['documents'][0][i],
                    'metadata': results['metadatas'][0][i] if results['metadatas'] else {},
                    'distance': results['distances'][0][i] if results['distances'] else None,
                    'id': results['ids'][0][i] if results['ids'] else None
                })
        
        return formatted_results
    
    def delete_collection(self):
        """Delete the collection."""
        self.client.delete_collection(name=self.collection.name)
    
    def get_collection_info(self) -> Dict:
        """Get information about the collection."""
        return {
            'name': self.collection.name,
            'count': self.collection.count()
        }
    
    @staticmethod
    def list_collections(persist_directory: str = "data/vector_store") -> List[str]:
        """
        List all available collections in the vector store.
        
        Args:
            persist_directory: Directory where vector store is persisted
            
        Returns:
            List of collection names
        """
        try:
            client = chromadb.PersistentClient(
                path=persist_directory,
                settings=Settings(anonymized_telemetry=False)
            )
            collections = client.list_collections()
            return [col.name for col in collections]
        except Exception as e:
            print(f"Error listing collections: {e}")
            return []
    
    @staticmethod
    def load_collection(
        collection_name: str,
        persist_directory: str = "data/vector_store",
        embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    ) -> 'VectorStore':
        """
        Load an existing collection.
        
        Args:
            collection_name: Name of the collection to load
            persist_directory: Directory where vector store is persisted
            embedding_model: Embedding model name
            
        Returns:
            VectorStore instance
        """
        vector_store = VectorStore(
            persist_directory=persist_directory,
            collection_name=collection_name,
            embedding_model=embedding_model
        )
        return vector_store

