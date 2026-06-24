"""
BGV Approval Handler

Processes human approvals/rejections from email replies
and finalizes dispositions with audit logging.
"""

import logging
from datetime import datetime
from typing import Optional, Dict

from bgvDataModel import (
    HumanApproval, DispositionAuditLog, DispositionResult, ParsedBGVReport
)
from emailNotifier import parse_approval_response, send_approval_confirmation_email

logger = logging.getLogger(__name__)


class ApprovalHandler:
    """Handles human approval workflow and audit logging."""
    
    def __init__(self, audit_log_storage=None):
        """
        Initialize approval handler.
        
        Args:
            audit_log_storage: Optional storage backend (e.g., Azure Table Storage, database)
        """
        self.audit_storage = audit_log_storage
    
    def process_approval_response(
        self,
        request_id: str,
        reply_text: str,
        reviewer_email: str,
        auto_disposition: str,
        report: ParsedBGVReport
    ) -> Optional[DispositionAuditLog]:
        """
        Process human approval response.
        
        Args:
            request_id: BGV request ID
            reply_text: Human's email reply
            reviewer_email: Reviewer's email
            auto_disposition: Original automated disposition
            report: Original report for logging
            
        Returns:
            DispositionAuditLog with final disposition, or None if parsing failed
        """
        logger.info(f"Processing approval response for {request_id} from {reviewer_email}")
        
        # Parse approval
        approved = parse_approval_response(reply_text)
        if approved is None:
            logger.error(f"Could not parse approval response for {request_id}")
            return None
        
        # Create approval record
        human_approval = HumanApproval(
            request_id=request_id,
            approved=approved,
            reviewer_email=reviewer_email,
            approval_timestamp=datetime.now().isoformat(),
            reviewer_comments=reply_text
        )
        
        # Determine final disposition
        if approved:
            final_disposition = auto_disposition  # Keep auto recommendation
            final_action = "APPROVED_FOR_CLOSURE" if auto_disposition == "CLOSE" else f"APPROVED_AS_{auto_disposition}"
            logger.info(f"Request {request_id}: APPROVED. Final disposition: {final_disposition}")
        else:
            final_disposition = "ESCALATED"
            final_action = "REJECTED_BY_HUMAN"
            logger.info(f"Request {request_id}: REJECTED. Escalating for manual review")
        
        # Create audit log entry
        audit_log = DispositionAuditLog(
            request_id=request_id,
            candidate_name=report.candidate_name,
            auto_recommendation=auto_disposition,
            auto_timestamp=datetime.now().isoformat(),  # Would be from original disposition
            auto_confidence=0.95,  # Would be from original disposition
            flagged_items=[],  # Would be from original disposition
            human_approval=human_approval,
            final_disposition=final_disposition,
            final_action=final_action
        )
        
        # Log to storage
        if self.audit_storage:
            try:
                self.audit_storage.log_disposition(audit_log)
                logger.info(f"Audit log saved for {request_id}")
            except Exception as e:
                logger.error(f"Error saving audit log: {str(e)}", exc_info=True)
        
        return audit_log
    
    def log_disposition_decision(
        self,
        report: ParsedBGVReport,
        disposition: DispositionResult,
        auto_only: bool = True
    ) -> str:
        """
        Log an automated disposition decision (before human approval).
        
        Args:
            report: Parsed BGV report
            disposition: Disposition result
            auto_only: If True, marks as awaiting human review
            
        Returns:
            Audit log ID
        """
        audit_log = DispositionAuditLog(
            request_id=report.request_id,
            candidate_name=report.candidate_name,
            auto_recommendation=disposition.disposition,
            auto_timestamp=disposition.timestamp,
            auto_confidence=disposition.confidence,
            flagged_items=[f.to_dict() if hasattr(f, 'to_dict') else dict(f) for f in disposition.flagged_items],
            final_action="PENDING"
        )
        
        # Log to storage
        if self.audit_storage:
            try:
                audit_id = self.audit_storage.log_disposition(audit_log)
                logger.info(f"Disposition logged with audit ID: {audit_id}")
                return audit_id
            except Exception as e:
                logger.error(f"Error logging disposition: {str(e)}", exc_info=True)
                return str(disposition.timestamp)
        
        return str(disposition.timestamp)
    
    def finalize_disposition(
        self,
        audit_log: DispositionAuditLog,
        recipient_email: str,
        smtp_config: Optional[Dict] = None
    ) -> bool:
        """
        Finalize disposition after human approval and send confirmation.
        
        Args:
            audit_log: Audit log with human approval
            recipient_email: Email to send confirmation to
            smtp_config: Optional SMTP config
            
        Returns:
            True if finalization successful
        """
        try:
            # Send confirmation email
            success = send_approval_confirmation_email(
                request_id=audit_log.request_id,
                candidate_name=audit_log.candidate_name,
                final_disposition=audit_log.final_action,
                reviewer_email=audit_log.human_approval.reviewer_email if audit_log.human_approval else "Unknown",
                recipient_email=recipient_email,
                smtp_config=smtp_config
            )
            
            if success:
                logger.info(f"Finalization confirmed for {audit_log.request_id}")
            
            return success
        
        except Exception as e:
            logger.error(f"Error finalizing disposition: {str(e)}", exc_info=True)
            return False


class InMemoryAuditStorage:
    """Simple in-memory audit log storage for testing/demo."""
    
    def __init__(self):
        self.logs = []
    
    def log_disposition(self, audit_log: DispositionAuditLog) -> str:
        """Log disposition and return audit ID."""
        audit_id = f"AUDIT-{len(self.logs) + 1}-{audit_log.request_id}"
        self.logs.append({
            'audit_id': audit_id,
            'log': audit_log.to_dict()
        })
        return audit_id
    
    def get_log(self, request_id: str) -> Optional[Dict]:
        """Retrieve audit log by request ID."""
        for entry in self.logs:
            if entry['log']['request_id'] == request_id:
                return entry
        return None
    
    def list_logs(self) -> list:
        """List all audit logs."""
        return self.logs


def create_mock_approval_response(approved: bool, reviewer_email: str = "reviewer@company.com") -> Dict:
    """Create a mock approval response for testing."""
    return {
        'approved': approved,
        'reviewer_email': reviewer_email,
        'reply_text': 'APPROVE' if approved else 'REJECT',
        'timestamp': datetime.now().isoformat()
    }
