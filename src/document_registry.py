"""Document registry for tracking processed documents."""

import json
import os
from pathlib import Path
from typing import List, Dict, Optional
from dataclasses import dataclass, asdict
from datetime import datetime


@dataclass
class DocumentRecord:
    """Record of a processed document."""
    document_id: str
    file_name: str
    collection_name: str
    company_name: Optional[str] = None
    ticker: Optional[str] = None
    year: Optional[str] = None
    form_type: Optional[str] = None
    processed_at: str = None
    chunk_count: int = 0
    
    def __post_init__(self):
        if self.processed_at is None:
            self.processed_at = datetime.now().isoformat()


class DocumentRegistry:
    """Registry for managing processed documents."""
    
    def __init__(self, registry_path: str = "data/document_registry.json"):
        """
        Initialize document registry.
        
        Args:
            registry_path: Path to JSON file storing registry
        """
        self.registry_path = Path(registry_path)
        self.registry_path.parent.mkdir(parents=True, exist_ok=True)
        self.records: Dict[str, DocumentRecord] = {}
        self.load()
    
    def load(self):
        """Load registry from disk."""
        if self.registry_path.exists():
            try:
                with open(self.registry_path, 'r') as f:
                    data = json.load(f)
                    self.records = {
                        doc_id: DocumentRecord(**record)
                        for doc_id, record in data.items()
                    }
            except Exception as e:
                print(f"Error loading registry: {e}")
                self.records = {}
        else:
            self.records = {}
    
    def save(self):
        """Save registry to disk."""
        try:
            data = {
                doc_id: asdict(record)
                for doc_id, record in self.records.items()
            }
            with open(self.registry_path, 'w') as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            print(f"Error saving registry: {e}")
    
    def register(
        self,
        document_id: str,
        file_name: str,
        collection_name: str,
        company_name: Optional[str] = None,
        ticker: Optional[str] = None,
        year: Optional[str] = None,
        form_type: Optional[str] = None,
        chunk_count: int = 0
    ) -> DocumentRecord:
        """
        Register a processed document.
        
        Args:
            document_id: Unique document identifier
            file_name: Original file name
            collection_name: ChromaDB collection name
            company_name: Company name
            ticker: Stock ticker
            year: Fiscal year
            form_type: Form type (e.g., 10-K)
            chunk_count: Number of chunks
            
        Returns:
            DocumentRecord
        """
        record = DocumentRecord(
            document_id=document_id,
            file_name=file_name,
            collection_name=collection_name,
            company_name=company_name,
            ticker=ticker,
            year=year,
            form_type=form_type,
            chunk_count=chunk_count
        )
        self.records[document_id] = record
        self.save()
        return record
    
    def get(self, document_id: str) -> Optional[DocumentRecord]:
        """Get a document record by ID."""
        return self.records.get(document_id)
    
    def list_all(self) -> List[DocumentRecord]:
        """List all registered documents."""
        return list(self.records.values())
    
    def get_by_collection(self, collection_name: str) -> Optional[DocumentRecord]:
        """Get document record by collection name."""
        for record in self.records.values():
            if record.collection_name == collection_name:
                return record
        return None
    
    def delete(self, document_id: str) -> bool:
        """
        Delete a document record.
        
        Args:
            document_id: Document ID to delete
            
        Returns:
            True if deleted, False if not found
        """
        if document_id in self.records:
            del self.records[document_id]
            self.save()
            return True
        return False

