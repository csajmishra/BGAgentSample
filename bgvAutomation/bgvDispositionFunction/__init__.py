"""
BGV Disposition Azure Function

HTTP-triggered Azure Function that orchestrates the entire BGV disposition workflow:
1. Extract PDF
2. Evaluate disposition
3. Send approval email
4. Return result

Endpoint: POST /api/bgv-disposition
Parameters:
  - pdf_report (file): BGV PDF file
  - email (form): Recipient email address
"""

import azure.functions as func
import logging
import json
import os
from io import BytesIO

# Import BGV modules
import sys
sys.path.append(os.path.dirname(__file__))

from bgvExtractor import extract_bgv_report_from_bytes
from bgvDecisionEngine import evaluate_disposition
from emailNotifier import send_approval_request_email
from bgvApprovalHandler import ApprovalHandler, InMemoryAuditStorage

# Configure logging
logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)


# Initialize approval handler with in-memory storage
audit_storage = InMemoryAuditStorage()
approval_handler = ApprovalHandler(audit_log_storage=audit_storage)


async def main(req: func.HttpRequest) -> func.HttpResponse:
    """
    Main Azure Function handler for BGV disposition.
    """
    logger.info("BGV Disposition function triggered")
    
    try:
        # 1. Validate inputs
        logger.debug("Validating request inputs")
        pdf_file = req.files.get('pdf_report')
        recipient_email = req.form.get('email')
        
        if not pdf_file:
            logger.warning("Missing pdf_report file in request")
            return func.HttpResponse(
                json.dumps({"error": "Missing 'pdf_report' file"}),
                status_code=400,
                mimetype="application/json"
            )
        
        if not recipient_email:
            logger.warning("Missing email parameter in request")
            return func.HttpResponse(
                json.dumps({"error": "Missing 'email' parameter"}),
                status_code=400,
                mimetype="application/json"
            )
        
        logger.info(f"Processing BGV report for email: {recipient_email}")
        
        # 2. Extract PDF
        logger.debug("Extracting BGV report from PDF")
        try:
            pdf_bytes = pdf_file.getvalue()
            parsed_report = extract_bgv_report_from_bytes(pdf_bytes)
            logger.info(f"Successfully extracted report: {parsed_report.request_id}")
        except Exception as e:
            logger.error(f"Error extracting PDF: {str(e)}", exc_info=True)
            return func.HttpResponse(
                json.dumps({"error": f"Failed to extract PDF: {str(e)}"}),
                status_code=400,
                mimetype="application/json"
            )
        
        # 3. Evaluate disposition
        logger.debug("Evaluating disposition")
        try:
            disposition = evaluate_disposition(parsed_report)
            logger.info(f"Disposition: {disposition.disposition} (confidence: {disposition.confidence})")
        except Exception as e:
            logger.error(f"Error evaluating disposition: {str(e)}", exc_info=True)
            return func.HttpResponse(
                json.dumps({"error": f"Failed to evaluate disposition: {str(e)}"}),
                status_code=500,
                mimetype="application/json"
            )
        
        # 4. Log automated decision
        logger.debug("Logging automated decision")
        audit_id = approval_handler.log_disposition_decision(parsed_report, disposition)
        
        # 5. Send approval email
        logger.debug(f"Sending approval email to {recipient_email}")
        smtp_config = {
            'server': os.getenv('SMTP_SERVER', 'smtp.office365.com'),
            'port': int(os.getenv('SMTP_PORT', '587')),
            'sender': os.getenv('SENDER_EMAIL', 'bgv-automation@company.com'),
            'password': os.getenv('SENDER_PASSWORD', '')
        }
        
        email_sent = send_approval_request_email(
            parsed_report,
            disposition,
            recipient_email,
            smtp_config=smtp_config
        )
        
        if not email_sent:
            logger.warning(f"Failed to send approval email to {recipient_email}")
        
        # 6. Return result
        logger.info(f"BGV disposition processing complete for {parsed_report.request_id}")
        
        response = {
            "success": True,
            "request_id": parsed_report.request_id,
            "candidate_name": parsed_report.candidate_name,
            "disposition": disposition.disposition,
            "reason": disposition.reason,
            "confidence": disposition.confidence,
            "flagged_items": len(disposition.flagged_items),
            "email_sent": email_sent,
            "audit_id": audit_id,
            "status": "PENDING_APPROVAL",
            "message": f"Disposition recommendation ({disposition.disposition}) sent to {recipient_email}. Awaiting human approval."
        }
        
        return func.HttpResponse(
            json.dumps(response, indent=2),
            status_code=200,
            mimetype="application/json"
        )
    
    except Exception as e:
        logger.error(f"Unexpected error in BGV disposition function: {str(e)}", exc_info=True)
        return func.HttpResponse(
            json.dumps({"error": f"Internal server error: {str(e)}"}),
            status_code=500,
            mimetype="application/json"
        )
