"""PDF Parser for 10-K documents with metadata extraction."""

import re
from typing import List, Dict, Optional
from pathlib import Path
import PyPDF2
import pdfplumber
from dataclasses import dataclass
import json


@dataclass
class DocumentMetadata:
    """Metadata extracted from 10-K document."""
    company_name: Optional[str] = None
    ticker: Optional[str] = None
    year: Optional[str] = None
    form_type: Optional[str] = None
    cusip: Optional[str] = None
    isin: Optional[str] = None
    sector: Optional[str] = None
    filing_date: Optional[str] = None


@dataclass
class DocumentChunk:
    """A chunk of document with metadata."""
    text: str
    page_number: int
    section_name: Optional[str] = None
    chunk_id: Optional[str] = None
    metadata: Optional[Dict] = None


class PDFParser:
    """Parser for 10-K PDF documents."""
    
    def __init__(self):
        self.metadata = DocumentMetadata()
    
    def parse(self, pdf_path: str) -> tuple[List[DocumentChunk], DocumentMetadata]:
        """
        Parse PDF and extract text with metadata.
        
        Args:
            pdf_path: Path to PDF file
            
        Returns:
            Tuple of (chunks, metadata)
        """
        chunks = []
        
        # Try pdfplumber first (better for tables)
        try:
            chunks = self._parse_with_pdfplumber(pdf_path)
        except Exception as e:
            print(f"pdfplumber failed: {e}, trying PyPDF2...")
            chunks = self._parse_with_pypdf2(pdf_path)
        
        # Extract metadata
        metadata = self._extract_metadata(chunks)
        
        return chunks, metadata
    
    def _parse_with_pdfplumber(self, pdf_path: str) -> List[DocumentChunk]:
        """Parse using pdfplumber (better for tables)."""
        chunks = []
        
        with pdfplumber.open(pdf_path) as pdf:
            for page_num, page in enumerate(pdf.pages, start=1):
                text = page.extract_text()
                if text and text.strip():
                    # Try to extract section name from page
                    section_name = self._extract_section_name(text)
                    
                    chunk = DocumentChunk(
                        text=text.strip(),
                        page_number=page_num,
                        section_name=section_name,
                        chunk_id=f"page_{page_num}",
                        metadata={"source": Path(pdf_path).name}
                    )
                    chunks.append(chunk)
        
        return chunks
    
    def _parse_with_pypdf2(self, pdf_path: str) -> List[DocumentChunk]:
        """Fallback parser using PyPDF2."""
        chunks = []
        
        with open(pdf_path, 'rb') as file:
            pdf_reader = PyPDF2.PdfReader(file)
            
            for page_num, page in enumerate(pdf_reader.pages, start=1):
                text = page.extract_text()
                if text and text.strip():
                    section_name = self._extract_section_name(text)
                    
                    chunk = DocumentChunk(
                        text=text.strip(),
                        page_number=page_num,
                        section_name=section_name,
                        chunk_id=f"page_{page_num}",
                        metadata={"source": Path(pdf_path).name}
                    )
                    chunks.append(chunk)
        
        return chunks
    
    def _extract_section_name(self, text: str) -> Optional[str]:
        """Extract section name from text (e.g., 'Item 1. Business')."""
        # Common 10-K section patterns
        patterns = [
            r'Item\s+(\d+[A-Z]?)\s*[\.:]?\s*([A-Z][^\.]{0,100})',
            r'PART\s+[IVX]+[\.:]?\s*([A-Z][^\.]{0,100})',
            r'([A-Z][A-Z\s]{3,50})\s*$',  # All caps headings
        ]
        
        lines = text.split('\n')[:10]  # Check first 10 lines
        for line in lines:
            for pattern in patterns:
                match = re.search(pattern, line, re.IGNORECASE)
                if match:
                    return match.group(0).strip()
        
        return None
    
    def _extract_metadata(self, chunks: List[DocumentChunk]) -> DocumentMetadata:
        """Extract metadata from document chunks."""
        metadata = DocumentMetadata()
        
        # Combine first few pages for metadata extraction (focus on cover page)
        # Use first page primarily, as 10-K cover page has structured info
        first_page_text = chunks[0].text if chunks else ""
        combined_text = first_page_text + "\n" + "\n".join([chunk.text for chunk in chunks[1:3]])
        
        # Try line-by-line parsing first (more reliable for structured 10-K cover pages)
        lines = first_page_text.split('\n')
        for i, line in enumerate(lines):
            line_lower = line.lower().strip()
            
            # Look for "Exact name of registrant" line
            if 'exact name of registrant' in line_lower or 'name of registrant' in line_lower:
                # The company name is usually on the next line or after a colon
                if ':' in line:
                    # Extract text after colon
                    parts = line.split(':', 1)
                    if len(parts) > 1:
                        company_candidate = parts[1].strip()
                        # Clean up
                        company_candidate = re.sub(r'\s+as\s+specified.*$', '', company_candidate, flags=re.IGNORECASE)
                        company_candidate = re.sub(r'\s+in\s+its\s+charter.*$', '', company_candidate, flags=re.IGNORECASE)
                        if (3 < len(company_candidate) < 100 and 
                            'specified' not in company_candidate.lower() and
                            'charter' not in company_candidate.lower()):
                            metadata.company_name = company_candidate.strip()
                            break
                else:
                    # Check next line
                    if i + 1 < len(lines):
                        next_line = lines[i + 1].strip()
                        if next_line and len(next_line) > 3 and len(next_line) < 100:
                            # Validate it looks like a company name
                            if (not any(word in next_line.lower() for word in ['specified', 'charter', 'registrant', 'state', 'commission']) and
                                (next_line[0].isupper() or next_line.isupper())):
                                metadata.company_name = next_line
                                break
            
            # Look for ticker on same line or nearby
            if 'ticker' in line_lower or 'trading symbol' in line_lower or 'symbol' in line_lower:
                # Extract ticker
                ticker_match = re.search(r'[:\s]+([A-Z]{1,5})\b', line, re.IGNORECASE)
                if ticker_match:
                    ticker = ticker_match.group(1).strip().upper()
                    if 1 <= len(ticker) <= 5:
                        metadata.ticker = ticker
        
        # Fallback to regex patterns if line-by-line didn't work
        if not metadata.company_name:
            company_patterns = [
                # Pattern 1: "Exact name of registrant as specified in its charter: COMPANY NAME"
                r'(?:Exact name of registrant[^:]*|Name of registrant[^:]*|Registrant[^:]*):\s*([A-Z][A-Za-z0-9\s&,\.\-]{3,80}?)(?:\s*$|\n|(?=\s*(?:State|Commission|IRS|CUSIP|Ticker|Symbol|Address)))',
                # Pattern 2: Look for company name on its own line
                r'^([A-Z][A-Za-z0-9\s&,\.\-]{5,80}?)\s+(?:Inc\.|Incorporated|Corporation|Corp\.|LLC|Ltd\.|Limited|Company|Co\.)\s*$',
                # Pattern 3: Company name followed by address
                r'(?:Company Name|Name of Company|Registrant\'s name)[:\s]+([A-Z][A-Za-z0-9\s&,\.\-]{5,80}?)(?:\s+\(|\n|$|,|\s+Address)',
            ]
            
            for pattern in company_patterns:
                company_match = re.search(pattern, combined_text, re.IGNORECASE | re.MULTILINE)
                if company_match:
                    company_name = company_match.group(1).strip()
                    # Clean up
                    company_name = re.sub(r'\s+as\s+specified.*$', '', company_name, flags=re.IGNORECASE)
                    company_name = re.sub(r'\s+in\s+its\s+charter.*$', '', company_name, flags=re.IGNORECASE)
                    company_name = ' '.join(company_name.split())
                    # Validate
                    if (3 < len(company_name) < 100 and 
                        'specified' not in company_name.lower() and
                        'charter' not in company_name.lower() and
                        'registrant' not in company_name.lower()):
                        metadata.company_name = company_name
                        break
        
        # Extract ticker - multiple patterns
        ticker_patterns = [
            r'(?:Ticker|Trading Symbol|Symbol)[:\s]+([A-Z]{1,5})\b',
            r'\b([A-Z]{1,5})\s+\(NASDAQ|NYSE|AMEX|NYSE\s+Arca\)',
            r'\(([A-Z]{1,5})\)\s+(?:NASDAQ|NYSE|AMEX)',
            r'NASDAQ[:\s]+([A-Z]{1,5})\b',
            r'NYSE[:\s]+([A-Z]{1,5})\b',
        ]
        
        for pattern in ticker_patterns:
            ticker_match = re.search(pattern, combined_text, re.IGNORECASE)
            if ticker_match:
                ticker = ticker_match.group(1).strip().upper()
                if 1 <= len(ticker) <= 5:
                    metadata.ticker = ticker
                    break
        
        # Extract year - more patterns
        year_patterns = [
            r'(?:Fiscal\s+Year\s+Ended|Year\s+Ended|Fiscal\s+Year)[:\s]+(?:December\s+)?(\d{1,2}[,\s]+)?(\d{4})',
            r'(\d{4})\s+(?:Annual\s+Report|Fiscal\s+Year|Form\s+10-K)',
            r'For\s+the\s+(?:fiscal\s+)?year\s+ended\s+(?:December\s+)?(\d{1,2}[,\s]+)?(\d{4})',
            r'(\d{4})\s+FORM\s+10-K',
        ]
        
        for pattern in year_patterns:
            year_match = re.search(pattern, combined_text, re.IGNORECASE)
            if year_match:
                # Get the last group which should be the year
                year = year_match.group(year_match.lastindex).strip()
                if len(year) == 4 and year.isdigit():
                    metadata.year = year
                    break
        
        # Extract form type
        if re.search(r'FORM\s+10-K', combined_text, re.IGNORECASE):
            metadata.form_type = "10-K"
        
        # Extract CUSIP/ISIN
        cusip_match = re.search(r'CUSIP[:\s]+([A-Z0-9]{9})', combined_text, re.IGNORECASE)
        if cusip_match:
            metadata.cusip = cusip_match.group(1).strip()
        
        isin_match = re.search(r'ISIN[:\s]+([A-Z]{2}[A-Z0-9]{9}\d)', combined_text, re.IGNORECASE)
        if isin_match:
            metadata.isin = isin_match.group(1).strip()
        
        # If extraction failed or got bad values, try LLM-based extraction as fallback
        company_name_lower = (metadata.company_name or '').lower()
        if (not metadata.company_name or 
            not metadata.ticker or 
            'specified' in company_name_lower or
            'charter' in company_name_lower or
            'registrant' in company_name_lower):
            metadata = self._extract_metadata_with_llm(chunks, metadata)
        
        return metadata
    
    def _extract_metadata_with_llm(self, chunks: List[DocumentChunk], metadata: DocumentMetadata) -> DocumentMetadata:
        """
        Use LLM to extract metadata if regex patterns fail.
        This is a fallback for more accurate extraction.
        """
        try:
            from langchain_ollama import ChatOllama
            from langchain_core.prompts import ChatPromptTemplate
            
            # Get first page text
            first_page = chunks[0].text if chunks else ""
            if not first_page or len(first_page) < 100:
                return metadata
            
            # Truncate to first 2000 chars to avoid token limits
            page_text = first_page[:2000]
            
            # Create prompt
            prompt = ChatPromptTemplate.from_messages([
                ("system", """You are a financial document parser. Extract the following information from the 10-K cover page text.
Return ONLY a valid JSON object with these exact keys: company_name, ticker, year, form_type.
If a field is not found, use null."""),
                ("human", """Extract metadata from this 10-K cover page:

{text}

Return JSON format:
{{
    "company_name": "exact company name only, no extra text",
    "ticker": "stock ticker symbol (1-5 uppercase letters) or null",
    "year": "4-digit year or null",
    "form_type": "10-K or null"
}}""")
            ])
            
            # Initialize LLM
            llm = ChatOllama(model="gemma:2b", temperature=0.1)
            chain = prompt | llm
            
            # Extract
            response = chain.invoke({"text": page_text})
            response_text = response.content if hasattr(response, 'content') else str(response)
            
            # Parse JSON from response (might be wrapped in markdown)
            import json
            # Try to extract JSON from response
            json_match = re.search(r'\{[^}]+\}', response_text, re.DOTALL)
            if json_match:
                try:
                    extracted = json.loads(json_match.group(0))
                    if not metadata.company_name and extracted.get('company_name'):
                        metadata.company_name = extracted['company_name'].strip()
                    if not metadata.ticker and extracted.get('ticker'):
                        ticker = extracted['ticker'].strip().upper()
                        if 1 <= len(ticker) <= 5:
                            metadata.ticker = ticker
                    if not metadata.year and extracted.get('year'):
                        year = str(extracted['year']).strip()
                        if len(year) == 4 and year.isdigit():
                            metadata.year = year
                    if not metadata.form_type and extracted.get('form_type'):
                        metadata.form_type = extracted['form_type']
                except json.JSONDecodeError:
                    pass
        except Exception as e:
            # If LLM extraction fails, return metadata as-is
            print(f"LLM metadata extraction failed: {e}")
        
        return metadata

