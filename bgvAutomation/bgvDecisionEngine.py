"""
BGV Decision Engine

Implements the 6-rule red-flag evaluation logic for BGV report disposition.

Rules:
1. Discrepancy Found — Any verification with "Discrepancy" in status
2. Verification Blocked — Any "Closed - Not Verified per Guidelines"
3. Criminal/Sanctions Alert — Criminal or Sanctions data found
4. Employment Date Gaps — Gaps > 90 days between employments
5. Education Failure — Education status not "Complete - Data Verified"
6. Flagged Vendor Comments — Keywords detected in comments
"""

from datetime import datetime, timedelta
from typing import List, Optional
import logging

from bgvDataModel import (
    ParsedBGVReport, VerificationItem, DispositionResult, FlaggedItem
)

logger = logging.getLogger(__name__)

# Red-flag keywords in vendor comments
FLAGGED_KEYWORDS = [
    "discrepancy", "alert", "flagged", "unacceptable",
    "cannot verify", "unable to verify", "review", "issue", "concern",
    "incomplete", "rejected", "denied"
]

# Employment gap threshold (days)
EMPLOYMENT_GAP_THRESHOLD_DAYS = 90


def evaluate_disposition(report: ParsedBGVReport) -> DispositionResult:
    """
    Main decision logic: evaluate report against 6 red-flag rules.
    
    Returns DispositionResult with disposition (CLOSE/RED/REVIEW_NEEDED) and reasoning.
    """
    flagged_items: List[FlaggedItem] = []
    
    logger.info(f"Evaluating disposition for request {report.request_id}")
    
    # Rule 1: Discrepancy Check
    logger.debug("Checking Rule 1: Discrepancy Found")
    for item in report.verifications:
        if "Discrepancy" in item.status:
            flagged_items.append(FlaggedItem(
                type=item.type,
                rule="Rule 1: Discrepancy Found",
                details=f"Status: {item.status}. {item.comments}",
                severity="HIGH"
            ))
            logger.warning(f"  FLAGGED: {item.type} - {item.status}")
    
    # Rule 2: Verification Blocked
    logger.debug("Checking Rule 2: Verification Blocked")
    for item in report.verifications:
        if "Closed - Not Verified per Guidelines" in item.status:
            flagged_items.append(FlaggedItem(
                type=item.type,
                rule="Rule 2: Verification Blocked",
                details=f"Status: {item.status}",
                severity="HIGH"
            ))
            logger.warning(f"  FLAGGED: {item.type} - Not Verified per Guidelines")
    
    # Rule 3: Criminal/Sanctions
    logger.debug("Checking Rule 3: Criminal/Sanctions Alert")
    for item in report.verifications:
        if item.type == "Global Criminal Search":
            if item.status != "Complete - Information Not Found":
                flagged_items.append(FlaggedItem(
                    type=item.type,
                    rule="Rule 3: Criminal/Sanctions Alert",
                    details=f"Criminal check found data: {item.status}. {item.comments}",
                    severity="CRITICAL"
                ))
                logger.warning(f"  FLAGGED: Criminal Search - {item.status}")
        
        elif item.type == "Global Sanctions & Enforcement":
            if item.status != "Complete - No Data Found":
                flagged_items.append(FlaggedItem(
                    type=item.type,
                    rule="Rule 3: Criminal/Sanctions Alert",
                    details=f"Sanctions check found data: {item.status}",
                    severity="CRITICAL"
                ))
                logger.warning(f"  FLAGGED: Sanctions - {item.status}")
    
    # Rule 4: Employment Date Gaps
    logger.debug("Checking Rule 4: Employment Date Gaps")
    employment_gaps = check_employment_gaps(report.verifications)
    flagged_items.extend(employment_gaps)
    
    # Rule 5: Education Failure
    logger.debug("Checking Rule 5: Education Verification Failed")
    for item in report.verifications:
        if item.type == "Global Education":
            if item.status not in ["Complete - Data Verified", "Data Verified"]:
                flagged_items.append(FlaggedItem(
                    type=item.type,
                    rule="Rule 5: Education Verification Failed",
                    details=f"Status: {item.status}. {item.comments}",
                    severity="HIGH"
                ))
                logger.warning(f"  FLAGGED: Education - {item.status}")
    
    # Rule 6: Flagged Keywords
    logger.debug("Checking Rule 6: Flagged Vendor Comments")
    keyword_matches = check_flagged_keywords(report.raw_comments)
    if keyword_matches:
        flagged_items.append(FlaggedItem(
            type="Vendor Comments",
            rule="Rule 6: Flagged Keywords Detected",
            details=f"Keywords found: {', '.join(keyword_matches)}",
            severity="MEDIUM"
        ))
        logger.warning(f"  FLAGGED: Keywords - {keyword_matches}")
    
    # Determine disposition
    logger.info(f"Total flags: {len(flagged_items)}")
    
    if flagged_items:
        # Check for conflicting signals
        if report.adjudication_status == "Meets Company Standards":
            # Overall status says OK, but we found red flags → escalate for review
            disposition = "REVIEW_NEEDED"
            reason = f"Conflicting signals detected: Overall status '{report.adjudication_status}' but {len(flagged_items)} red-flag criteria met. Requires manual review."
            confidence = 0.85
        else:
            # Red flags confirmed
            disposition = "RED"
            reason = f"{len(flagged_items)} red-flag criteria met. Manual review required."
            confidence = 0.95
    else:
        # No flags found
        disposition = "CLOSE"
        reason = "All verifications complete with no discrepancies. Case approved for closure."
        confidence = 0.98
    
    logger.info(f"Disposition: {disposition} (confidence: {confidence})")
    
    return DispositionResult(
        disposition=disposition,
        reason=reason,
        flagged_items=flagged_items,
        confidence=confidence,
        timestamp=datetime.now().isoformat(),
        auto_recommendation_only=True  # Awaiting human approval
    )


def check_employment_gaps(verifications: List[VerificationItem]) -> List[FlaggedItem]:
    """
    Check for employment date gaps > EMPLOYMENT_GAP_THRESHOLD_DAYS.
    
    Returns list of FlaggedItems for gaps that exceed threshold.
    """
    gaps: List[FlaggedItem] = []
    
    # Extract employment items with dates
    employment_items = [
        v for v in verifications 
        if v.type == "Global Employment" and v.dates_of_employment
    ]
    
    if len(employment_items) < 2:
        return gaps
    
    # Sort by end date
    sorted_items = sorted(
        employment_items,
        key=lambda x: x.dates_of_employment[1] if x.dates_of_employment and x.dates_of_employment[1] else datetime.min
    )
    
    # Check gaps between consecutive employments
    for i in range(len(sorted_items) - 1):
        end_date = sorted_items[i].dates_of_employment[1]
        next_start_date = sorted_items[i + 1].dates_of_employment[0]
        
        if end_date and next_start_date:
            gap_days = (next_start_date - end_date).days
            
            if gap_days > EMPLOYMENT_GAP_THRESHOLD_DAYS:
                gaps.append(FlaggedItem(
                    type="Employment Gap",
                    rule="Rule 4: Employment Date Gap > 90 days",
                    details=f"Gap of {gap_days} days between {sorted_items[i].employer_name or 'Previous'} (ended {end_date.date()}) and {sorted_items[i+1].employer_name or 'Next'} (started {next_start_date.date()})",
                    severity="MEDIUM"
                ))
                logger.warning(f"  FLAGGED: Employment gap {gap_days} days")
    
    return gaps


def check_flagged_keywords(text: str) -> List[str]:
    """
    Check if text contains any flagged keywords.
    
    Returns list of keywords found (case-insensitive).
    """
    if not text:
        return []
    
    found = []
    text_lower = text.lower()
    
    for keyword in FLAGGED_KEYWORDS:
        if keyword in text_lower:
            found.append(keyword)
    
    return list(set(found))  # Remove duplicates


def get_rule_summary(disposition: DispositionResult) -> str:
    """Generate a human-readable summary of rules that fired."""
    if not disposition.flagged_items:
        return "No red flags detected."
    
    summary_lines = []
    for i, item in enumerate(disposition.flagged_items, 1):
        summary_lines.append(f"{i}. {item.rule}")
        summary_lines.append(f"   Type: {item.type}")
        summary_lines.append(f"   Details: {item.details}")
    
    return "\n".join(summary_lines)
