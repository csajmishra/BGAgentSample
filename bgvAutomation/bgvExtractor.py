"""
BGV Report Extraction

Extracts structured data from BGV PDF reports using Azure Document Intelligence.

Supports HireRight-style reports. Can be extended for other vendors.
"""

import logging
import json
import re
from datetime import datetime
from typing import Optional, List, Dict, Tuple
import PyPDF2

from bgvDataModel import ParsedBGVReport, VerificationItem

logger = logging.getLogger(__name__)


class BGVExtractor:
    """Extracts BGV report data from PDF files."""
    
    def __init__(self, api_key: str = None, endpoint: str = None):
        """
        Initialize extractor.
        
        Args:
            api_key: Azure Document Intelligence API key (optional for fallback extraction)
            endpoint: Azure Document Intelligence endpoint (optional for fallback extraction)
        """
        self.api_key = api_key
        self.endpoint = endpoint
    
    def extract_from_pdf(self, pdf_path: str) -> ParsedBGVReport:
        """
        Extract BGV report from PDF file.
        
        This is a fallback text-based extraction using PyPDF2.
        For production, integrate with Azure Document Intelligence API.
        
        Args:
            pdf_path: Path to PDF file
            
        Returns:
            ParsedBGVReport with extracted data
        """
        logger.info(f"Extracting BGV report from: {pdf_path}")
        
        try:
            # Read PDF text
            text = self._extract_text_from_pdf(pdf_path)
            
            # Parse into structured format
            report = self._parse_text_to_report(text)
            
            logger.info(f"Successfully extracted report: {report.request_id}")
            return report
        
        except Exception as e:
            logger.error(f"Error extracting PDF: {str(e)}", exc_info=True)
            raise
    
    def _extract_text_from_pdf(self, pdf_path: str) -> str:
        """Extract raw text from PDF using PyPDF2."""
        text = ""
        try:
            with open(pdf_path, 'rb') as file:
                pdf_reader = PyPDF2.PdfReader(file)
                for page in pdf_reader.pages:
                    text += page.extract_text()
        except Exception as e:
            logger.error(f"Error reading PDF: {str(e)}")
            raise
        
        return text
    
    def _parse_text_to_report(self, text: str) -> ParsedBGVReport:
        """
        Parse extracted PDF text into structured ParsedBGVReport.
        
        This is a regex-based parser for HireRight reports.
        Customize for your specific report format.
        """
        
        # Extract basic info
        request_id = self._extract_field(text, r"Request #: ([\w\-]+)")
        candidate_name = self._extract_field(text, r"Candidate\s*Name[\s\n]+(.*?)[\n]", default="Unknown")
        
        adjudication_status = "Meets Company Standards"  # Default; extract if available
        if "Meets Company Standards" in text:
            adjudication_status = "Meets Company Standards"
        
        job_location = self._extract_field(text, r"Job Location:\s*(.*?)[\n]", default="Unknown")
        business_unit = self._extract_field(text, r"Business Unit:\s*(.*?)[\n]", default="")
        requested_by = self._extract_field(text, r"Requested By:\s*(.*?)[\n]", default="")
        
        # Extract timestamps
        completion_date = self._extract_field(text, r"Request Completion Date:\s*(.*?)[\n]", default="")
        submission_date = self._extract_field(text, r"Date Request Submitted:\s*(.*?)[\n]", default="")
        
        timestamps = {
            "submission": submission_date,
            "completion": completion_date
        }
        
        # Extract verifications
        verifications = self._extract_verifications(text)
        
        # Extract raw comments (HireRight comments section)
        raw_comments = self._extract_hireright_comments(text)
        
        return ParsedBGVReport(
            request_id=request_id,
            candidate_name=candidate_name,
            adjudication_status=adjudication_status,
            job_location=job_location,
            business_unit=business_unit,
            requested_by=requested_by,
            verifications=verifications,
            timestamps=timestamps,
            raw_comments=raw_comments
        )
    
    def _extract_verifications(self, text: str) -> List[VerificationItem]:
        """Extract individual verification items from report."""
        verifications = []
        
        # Known HireRight verification types
        check_types = [
            "Global Criminal Search",
            "Global Sanctions & Enforcement",
            "Global Education",
            "Global Employment",
            "Global ID Check",
            "Moonlighting",
            "Managed Adjudication",
            "India Database Check"
        ]
        
        for check_type in check_types:
            # Look for this check type in the report
            if check_type in text:
                # Try to extract status
                pattern = rf"{check_type}.*?Status:\s*(Complete[^,]*|Closed[^,]*|Completed[^\n]*)"
                status_match = re.search(pattern, text, re.IGNORECASE | re.DOTALL)
                
                if status_match:
                    status = status_match.group(1).strip()
                else:
                    status = "Unknown"
                
                # Extract location if available
                location_pattern = rf"{check_type}.*?Location:\s*([^\n]+)"
                location_match = re.search(location_pattern, text, re.IGNORECASE)
                location = location_match.group(1).strip() if location_match else ""
                
                # Extract comments (HireRight Comments section)
                comments = ""
                
                verification = VerificationItem(
                    type=check_type,
                    status=status,
                    location=location,
                    comments=comments
                )
                
                verifications.append(verification)
        
        return verifications
    
    def _extract_hireright_comments(self, text: str) -> str:
        """Extract all HireRight comments from report."""
        comments = []
        
        # Look for HireRight Comments sections
        hireright_pattern = r"HireRight Comments?:(.*?)(?=\n\n|\Z)"
        matches = re.findall(hireright_pattern, text, re.IGNORECASE | re.DOTALL)
        
        for match in matches:
            comments.append(match.strip())
        
        return " ".join(comments)
    
    def _extract_field(self, text: str, pattern: str, default: str = "") -> str:
        """Extract field using regex pattern."""
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return match.group(1).strip()
        return default


def extract_bgv_report_from_file(pdf_file_path: str) -> ParsedBGVReport:
    """
    Convenience function to extract BGV report from PDF file.
    
    Args:
        pdf_file_path: Path to PDF file
        
    Returns:
        ParsedBGVReport
    """
    extractor = BGVExtractor()
    return extractor.extract_from_pdf(pdf_file_path)


def extract_bgv_report_from_bytes(pdf_bytes: bytes) -> ParsedBGVReport:
    """
    Extract BGV report from PDF bytes (for file uploads).
    
    Args:
        pdf_bytes: PDF file content as bytes
        
    Returns:
        ParsedBGVReport
    """
    import tempfile
    import os
    
    # Write bytes to temp file
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
        tmp.write(pdf_bytes)
        tmp_path = tmp.name
    
    try:
        extractor = BGVExtractor()
        return extractor.extract_from_pdf(tmp_path)
    finally:
        os.remove(tmp_path)
