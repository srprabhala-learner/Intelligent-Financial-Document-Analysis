"""Regulatory compliance gap analysis."""

from typing import List, Dict, Optional
from dataclasses import dataclass
from enum import Enum
from langchain_ollama import ChatOllama
from langchain_core.prompts import ChatPromptTemplate
from ..rag.vector_store import VectorStore


class CoverageStatus(Enum):
    """Coverage status for regulatory requirements."""
    COVERED = "Covered"
    PARTIALLY_COVERED = "Partially Covered"
    NOT_FOUND = "Not Found / Unclear"


@dataclass
class RegulatoryRequirement:
    """A regulatory requirement."""
    requirement_id: str
    regulation: str
    framework: str
    text: str
    category: str
    priority: int  # 1-5, 5 being highest


@dataclass
class ComplianceResult:
    """Result of compliance analysis for a requirement."""
    requirement_id: str
    requirement_text: str
    status: CoverageStatus
    citations: List[Dict]
    notes: str
    confidence: float


class RegulatoryAnalyzer:
    """Analyze 10-K compliance against regulatory requirements."""
    
    def __init__(
        self,
        vector_store: VectorStore,
        model_name: str = "gemma:2b"
    ):
        """
        Initialize regulatory analyzer.
        
        Args:
            vector_store: VectorStore instance
            model_name: Ollama model name
        """
        self.vector_store = vector_store
        self.llm = ChatOllama(model=model_name, temperature=0.2)
        
        # Compliance analysis prompt
        self.compliance_prompt = ChatPromptTemplate.from_messages([
            ("system", """You are a compliance analyst reviewing a 10-K document against regulatory requirements.
Your task is to determine if each requirement is:
1. COVERED - clearly and directly addressed in the document
2. PARTIALLY_COVERED - addressed but incomplete or ambiguous
3. NOT_FOUND - no relevant or sufficient disclosure found

Provide your assessment in JSON format:
{{
    "status": "COVERED|PARTIALLY_COVERED|NOT_FOUND",
    "notes": "Brief explanation",
    "confidence": 0.0-1.0
}}"""),
            ("human", """Regulatory Requirement:
{requirement}

Relevant sections from 10-K:
{context}

Analyze compliance:""")
        ])
    
    def analyze_requirement(
        self,
        requirement: RegulatoryRequirement,
        k: int = 5
    ) -> ComplianceResult:
        """
        Analyze a single regulatory requirement.
        
        Args:
            requirement: RegulatoryRequirement to analyze
            k: Number of chunks to retrieve
            
        Returns:
            ComplianceResult
        """
        # Search for relevant sections
        retrieved_docs = self.vector_store.search(
            query=requirement.text,
            k=k
        )
        
        if not retrieved_docs:
            return ComplianceResult(
                requirement_id=requirement.requirement_id,
                requirement_text=requirement.text,
                status=CoverageStatus.NOT_FOUND,
                citations=[],
                notes="No relevant sections found in document.",
                confidence=0.0
            )
        
        # Format context
        context_parts = []
        citations = []
        
        for doc in retrieved_docs:
            metadata = doc.get('metadata', {})
            page = metadata.get('page_number', 'Unknown')
            section = metadata.get('section_name', 'Unknown')
            
            context_parts.append(f"[Page {page}, {section}]\n{doc['text']}")
            citations.append({
                'page': page,
                'section': section,
                'snippet': doc['text'][:300]
            })
        
        context = "\n\n---\n\n".join(context_parts)
        
        # Analyze with LLM
        try:
            response = self.llm.invoke(
                self.compliance_prompt.format_messages(
                    requirement=requirement.text,
                    context=context
                )
            )
            
            # Parse response (simplified - in production, use structured output)
            response_text = response.content if hasattr(response, 'content') else str(response)
            
            # Determine status
            if "COVERED" in response_text.upper():
                status = CoverageStatus.COVERED
                confidence = 0.8
            elif "PARTIALLY" in response_text.upper():
                status = CoverageStatus.PARTIALLY_COVERED
                confidence = 0.5
            else:
                status = CoverageStatus.NOT_FOUND
                confidence = 0.3
            
            notes = response_text
        except Exception as e:
            status = CoverageStatus.NOT_FOUND
            notes = f"Error analyzing: {str(e)}"
            confidence = 0.0
        
        return ComplianceResult(
            requirement_id=requirement.requirement_id,
            requirement_text=requirement.text,
            status=status,
            citations=citations,
            notes=notes,
            confidence=confidence
        )
    
    def analyze_requirements(
        self,
        requirements: List[RegulatoryRequirement]
    ) -> List[ComplianceResult]:
        """
        Analyze multiple requirements.
        
        Args:
            requirements: List of RegulatoryRequirement objects
            
        Returns:
            List of ComplianceResult objects
        """
        results = []
        
        for req in requirements:
            result = self.analyze_requirement(req)
            results.append(result)
        
        return results
    
    def generate_compliance_report(
        self,
        results: List[ComplianceResult]
    ) -> Dict:
        """
        Generate compliance report summary.
        
        Args:
            results: List of ComplianceResult objects
            
        Returns:
            Dictionary with summary statistics
        """
        total = len(results)
        covered = sum(1 for r in results if r.status == CoverageStatus.COVERED)
        partially = sum(1 for r in results if r.status == CoverageStatus.PARTIALLY_COVERED)
        not_found = sum(1 for r in results if r.status == CoverageStatus.NOT_FOUND)
        
        # Group by category (if available)
        by_category = {}
        for result in results:
            # Extract category from requirement if available
            category = "General"
            if hasattr(result, 'category'):
                category = result.category
            
            if category not in by_category:
                by_category[category] = {'covered': 0, 'partial': 0, 'not_found': 0}
            
            if result.status == CoverageStatus.COVERED:
                by_category[category]['covered'] += 1
            elif result.status == CoverageStatus.PARTIALLY_COVERED:
                by_category[category]['partial'] += 1
            else:
                by_category[category]['not_found'] += 1
        
        return {
            'total_requirements': total,
            'covered': covered,
            'partially_covered': partially,
            'not_found': not_found,
            'coverage_percentage': (covered / total * 100) if total > 0 else 0,
            'by_category': by_category,
            'results': results
        }

