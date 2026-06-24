"""
BGV Report Data Models

Defines structured data classes for parsing and representing
Background Verification reports from vendors like HireRight.
"""

from dataclasses import dataclass, field, asdict
from typing import List, Optional, Dict, Tuple
from datetime import datetime
import json


@dataclass
class VerificationItem:
    """Represents a single verification check within a BGV report."""
    
    type: str  # e.g., "Global Criminal Search", "Global Employment", "Global Education"
    status: str  # e.g., "Complete - Data Verified", "Closed - Not Verified per Guidelines"
    location: str = ""
    comments: str = ""
    dates_of_employment: Optional[Tuple[datetime, datetime]] = None  # (start_date, end_date) for employment
    employer_name: str = ""
    job_title: str = ""
    
    def to_dict(self) -> dict:
        """Convert to dictionary, handling datetime serialization."""
        d = asdict(self)
        if self.dates_of_employment:
            d['dates_of_employment'] = [
                self.dates_of_employment[0].isoformat() if self.dates_of_employment[0] else None,
                self.dates_of_employment[1].isoformat() if self.dates_of_employment[1] else None
            ]
        return d


@dataclass
class ParsedBGVReport:
    """Represents a complete, parsed BGV report."""
    
    request_id: str
    candidate_name: str
    adjudication_status: str  # e.g., "Meets Company Standards"
    job_location: str
    verifications: List[VerificationItem] = field(default_factory=list)
    timestamps: Dict[str, str] = field(default_factory=dict)  # e.g., {"submission": "...", "completion": "..."}
    raw_comments: str = ""
    business_unit: str = ""
    requested_by: str = ""
    
    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        d = {
            'request_id': self.request_id,
            'candidate_name': self.candidate_name,
            'adjudication_status': self.adjudication_status,
            'job_location': self.job_location,
            'business_unit': self.business_unit,
            'requested_by': self.requested_by,
            'verifications': [v.to_dict() for v in self.verifications],
            'timestamps': self.timestamps,
            'raw_comments': self.raw_comments
        }
        return d
    
    def to_json(self) -> str:
        """Convert to JSON string."""
        return json.dumps(self.to_dict(), indent=2)


@dataclass
class FlaggedItem:
    """Represents a red-flag finding in a BGV report."""
    
    type: str  # e.g., "Discrepancy Found", "Verification Blocked", "Employment Gap"
    rule: str  # Which of the 6 rules triggered this flag
    details: str  # Explanation
    severity: str = "HIGH"  # HIGH, MEDIUM, LOW


@dataclass
class DispositionResult:
    """Represents the final disposition decision."""
    
    disposition: str  # "CLOSE", "RED", "REVIEW_NEEDED"
    reason: str  # Summary explanation
    flagged_items: List[FlaggedItem] = field(default_factory=list)
    confidence: float = 0.95  # 0.0 - 1.0
    ai_reasoning: Optional[str] = None  # If AI was invoked for edge cases
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())
    auto_recommendation_only: bool = True  # True = awaiting human approval; False = finalized
    
    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return {
            'disposition': self.disposition,
            'reason': self.reason,
            'flagged_items': [asdict(item) for item in self.flagged_items],
            'confidence': self.confidence,
            'ai_reasoning': self.ai_reasoning,
            'timestamp': self.timestamp,
            'auto_recommendation_only': self.auto_recommendation_only
        }
    
    def to_json(self) -> str:
        """Convert to JSON string."""
        return json.dumps(self.to_dict(), indent=2)


@dataclass
class HumanApproval:
    """Represents human approval/rejection of an automated disposition."""
    
    request_id: str
    approved: bool  # True = APPROVE, False = REJECT
    reviewer_email: str
    approval_timestamp: str = field(default_factory=lambda: datetime.now().isoformat())
    reviewer_comments: Optional[str] = None
    
    def to_dict(self) -> dict:
        return {
            'request_id': self.request_id,
            'approved': self.approved,
            'reviewer_email': self.reviewer_email,
            'approval_timestamp': self.approval_timestamp,
            'reviewer_comments': self.reviewer_comments
        }


@dataclass
class DispositionAuditLog:
    """Complete audit trail: auto-decision + human approval."""
    
    request_id: str
    candidate_name: str
    auto_recommendation: str  # Initial disposition
    auto_timestamp: str
    auto_confidence: float
    flagged_items: List[Dict] = field(default_factory=list)
    human_approval: Optional[HumanApproval] = None
    final_disposition: Optional[str] = None  # After human approval
    final_action: str = "PENDING"  # APPROVED_FOR_CLOSURE, ESCALATED_FOR_REVIEW, PENDING
    
    def to_dict(self) -> dict:
        return {
            'request_id': self.request_id,
            'candidate_name': self.candidate_name,
            'auto_recommendation': self.auto_recommendation,
            'auto_timestamp': self.auto_timestamp,
            'auto_confidence': self.auto_confidence,
            'flagged_items': self.flagged_items,
            'human_approval': self.human_approval.to_dict() if self.human_approval else None,
            'final_disposition': self.final_disposition,
            'final_action': self.final_action
        }
