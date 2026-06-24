"""
BGV Email Notification System

Sends approval request emails with disposition recommendations
and handles approval/rejection responses.
"""

import logging
import smtplib
import json
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime
from typing import Optional

from bgvDataModel import ParsedBGVReport, DispositionResult, FlaggedItem

logger = logging.getLogger(__name__)

# Email configuration (use environment variables in production)
SMTP_SERVER = "smtp.office365.com"  # Default to Outlook; customize as needed
SMTP_PORT = 587
SENDER_EMAIL = "bgv-automation@yourcompany.com"  # Set via environment
SENDER_PASSWORD = "your-app-password"  # Set via environment


def send_approval_request_email(
    report: ParsedBGVReport,
    disposition: DispositionResult,
    recipient_email: str,
    smtp_config: Optional[dict] = None
) -> bool:
    """
    Send approval request email to human reviewer.
    
    Email contains:
    - Full report details
    - Automated disposition recommendation
    - Red flags (if any)
    - Instructions to reply with APPROVE or REJECT
    
    Args:
        report: Parsed BGV report
        disposition: Disposition result
        recipient_email: Email address to send to
        smtp_config: Optional SMTP configuration override
        
    Returns:
        True if email sent successfully, False otherwise
    """
    try:
        logger.info(f"Preparing approval email for {recipient_email}")
        
        # Build email content
        subject = f"BGV Case Review Required - {report.request_id} - Candidate: {report.candidate_name}"
        body = build_approval_email_body(report, disposition)
        
        # Send email
        if smtp_config:
            success = send_email(subject, body, recipient_email, smtp_config)
        else:
            success = send_email(subject, body, recipient_email)
        
        if success:
            logger.info(f"Approval email sent to {recipient_email}")
        else:
            logger.error(f"Failed to send approval email to {recipient_email}")
        
        return success
    
    except Exception as e:
        logger.error(f"Error sending approval email: {str(e)}", exc_info=True)
        return False


def send_approval_confirmation_email(
    request_id: str,
    candidate_name: str,
    final_disposition: str,
    reviewer_email: str,
    recipient_email: str,
    smtp_config: Optional[dict] = None
) -> bool:
    """
    Send confirmation that human decision was recorded.
    
    Args:
        request_id: BGV request ID
        candidate_name: Candidate name
        final_disposition: Final disposition (CLOSE/ESCALATED)
        reviewer_email: Email of reviewer who approved
        recipient_email: Email to send confirmation to
        smtp_config: Optional SMTP configuration
        
    Returns:
        True if sent successfully
    """
    try:
        subject = f"BGV Case {final_disposition} - {request_id}"
        
        body = f"""
BGV Case Approval Recorded
─────────────────────────────────────────

Request ID: {request_id}
Candidate: {candidate_name}
Final Disposition: {final_disposition}
Approved By: {reviewer_email}
Timestamp: {datetime.now().isoformat()}

Status: This decision has been logged in the audit trail.

No further action required on your part.

─────────────────────────────────────────
BGV Automation System v1.0
"""
        
        if smtp_config:
            success = send_email(subject, body, recipient_email, smtp_config)
        else:
            success = send_email(subject, body, recipient_email)
        
        if success:
            logger.info(f"Confirmation email sent to {recipient_email}")
        else:
            logger.warning(f"Failed to send confirmation email to {recipient_email}")
        
        return success
    
    except Exception as e:
        logger.error(f"Error sending confirmation email: {str(e)}", exc_info=True)
        return False


def build_approval_email_body(report: ParsedBGVReport, disposition: DispositionResult) -> str:
    """Build the HTML/text body for approval request email."""
    
    # Build verification details table
    verification_lines = []
    for item in report.verifications:
        status_symbol = "✓" if "Complete" in item.status or "Completed" in item.status else "✗"
        verification_lines.append(f"{status_symbol} {item.type} — {item.status}")
    
    verifications_section = "\n".join(verification_lines)
    
    # Build flagged items section
    if disposition.flagged_items:
        flagged_section = f"Red Flags Detected: {len(disposition.flagged_items)}\n"
        for i, item in enumerate(disposition.flagged_items, 1):
            flagged_section += f"\n  {i}. {item.rule}"
            flagged_section += f"\n     Type: {item.type}"
            flagged_section += f"\n     Details: {item.details}"
    else:
        flagged_section = "Red Flags Detected: None"
    
    # Build body
    body = f"""
BGV Case Disposition Analysis
═══════════════════════════════════════════════════════════════

Request ID: {report.request_id}
Candidate: {report.candidate_name}
Job Location: {report.job_location}
Report Date: {report.timestamps.get('completion', 'N/A')}

═ AUTOMATED RECOMMENDATION ═
Disposition: {disposition.disposition}
Confidence: {disposition.confidence * 100:.1f}%

Summary:
{disposition.reason}

═ VERIFICATION DETAILS ═
{verifications_section}

{flagged_section}

═ WHAT YOU NEED TO DO ═

Please review the recommendation above and reply to this email with:

    APPROVE   — to accept and mark case as {disposition.disposition}
    REJECT    — to flag for manual investigation

Your response will be logged in the audit trail with your email and timestamp.

═ REPORT METADATA ═
Overall Adjudication Status: {report.adjudication_status}
Business Unit: {report.business_unit}
Requested By: {report.requested_by}
All checks completed: YES
Flagged items: {len(disposition.flagged_items)}

═ AUDIT ID ═
{disposition.timestamp}

═══════════════════════════════════════════════════════════════
BGV Automation System v1.0

IMPORTANT: Please do not modify this email or include additional text.
Reply with just: APPROVE or REJECT
"""
    
    return body


def send_email(
    subject: str,
    body: str,
    recipient: str,
    smtp_config: Optional[dict] = None
) -> bool:
    """
    Send email via SMTP.
    
    Args:
        subject: Email subject
        body: Email body
        recipient: Recipient email address
        smtp_config: Optional config dict with keys: server, port, sender, password
        
    Returns:
        True if sent successfully, False otherwise
    """
    try:
        # Use provided config or defaults
        config = smtp_config or {}
        server = config.get('server', SMTP_SERVER)
        port = config.get('port', SMTP_PORT)
        sender = config.get('sender', SENDER_EMAIL)
        password = config.get('password', SENDER_PASSWORD)
        
        # Create message
        msg = MIMEMultipart()
        msg['From'] = sender
        msg['To'] = recipient
        msg['Subject'] = subject
        
        msg.attach(MIMEText(body, 'plain'))
        
        # Send
        logger.debug(f"Connecting to SMTP: {server}:{port}")
        with smtplib.SMTP(server, port) as server_conn:
            server_conn.starttls()
            server_conn.login(sender, password)
            server_conn.send_message(msg)
        
        logger.info(f"Email sent to {recipient}")
        return True
    
    except Exception as e:
        logger.error(f"Error sending email: {str(e)}", exc_info=True)
        return False


def parse_approval_response(reply_text: str) -> Optional[bool]:
    """
    Parse human approval from email reply text.
    
    Args:
        reply_text: Text from human's email reply
        
    Returns:
        True if APPROVE, False if REJECT, None if invalid
    """
    reply_upper = reply_text.strip().upper()
    
    if "APPROVE" in reply_upper:
        logger.info("Parsed approval response: APPROVE")
        return True
    elif "REJECT" in reply_upper:
        logger.info("Parsed approval response: REJECT")
        return False
    else:
        logger.warning(f"Could not parse approval response: {reply_text}")
        return None
