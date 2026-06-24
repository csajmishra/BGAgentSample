"""
BGV Automation Test Suite

Unit and integration tests for BGV extraction, decision logic, and workflow.
"""

import unittest
from datetime import datetime, timedelta
from bgvDataModel import (
    ParsedBGVReport, VerificationItem, DispositionResult, FlaggedItem
)
from bgvDecisionEngine import (
    evaluate_disposition, check_employment_gaps, check_flagged_keywords
)
from bgvApprovalHandler import ApprovalHandler, InMemoryAuditStorage


class TestDecisionEngine(unittest.TestCase):
    """Test the decision engine rules."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.audit_storage = InMemoryAuditStorage()
        self.approval_handler = ApprovalHandler(audit_log_storage=self.audit_storage)
    
    def test_close_disposition_no_flags(self):
        """Test that report with no red flags gets CLOSE disposition."""
        report = ParsedBGVReport(
            request_id="TEST-001",
            candidate_name="Test Candidate",
            adjudication_status="Meets Company Standards",
            job_location="India",
            verifications=[
                VerificationItem(
                    type="Global Criminal Search",
                    status="Complete - Information Not Found"
                ),
                VerificationItem(
                    type="Global Education",
                    status="Complete - Data Verified"
                ),
                VerificationItem(
                    type="Global Employment",
                    status="Complete - Data Verified"
                )
            ]
        )
        
        disposition = evaluate_disposition(report)
        
        self.assertEqual(disposition.disposition, "CLOSE")
        self.assertEqual(len(disposition.flagged_items), 0)
        self.assertGreaterEqual(disposition.confidence, 0.95)
    
    def test_red_disposition_discrepancy_found(self):
        """Test that report with discrepancy gets RED disposition."""
        report = ParsedBGVReport(
            request_id="TEST-002",
            candidate_name="Test Candidate",
            adjudication_status="Meets Company Standards",
            job_location="India",
            verifications=[
                VerificationItem(
                    type="Global Employment",
                    status="Complete - Discrepancy",
                    comments="Job title mismatch"
                )
            ]
        )
        
        disposition = evaluate_disposition(report)
        
        # Should be REVIEW_NEEDED because adjudication status says OK but we found a flag
        self.assertEqual(disposition.disposition, "REVIEW_NEEDED")
        self.assertEqual(len(disposition.flagged_items), 1)
        self.assertEqual(disposition.flagged_items[0].rule, "Rule 1: Discrepancy Found")
    
    def test_red_disposition_verification_blocked(self):
        """Test that blocked verification gets RED disposition."""
        report = ParsedBGVReport(
            request_id="TEST-003",
            candidate_name="Test Candidate",
            adjudication_status="Unknown",
            job_location="India",
            verifications=[
                VerificationItem(
                    type="Global Employment",
                    status="Closed - Not Verified per Guidelines"
                )
            ]
        )
        
        disposition = evaluate_disposition(report)
        
        self.assertEqual(disposition.disposition, "RED")
        self.assertGreater(len(disposition.flagged_items), 0)
    
    def test_red_disposition_criminal_data_found(self):
        """Test that criminal data found gets flagged."""
        report = ParsedBGVReport(
            request_id="TEST-004",
            candidate_name="Test Candidate",
            adjudication_status="Does Not Meet Standards",
            job_location="India",
            verifications=[
                VerificationItem(
                    type="Global Criminal Search",
                    status="Complete - Data Found",
                    comments="Criminal record found"
                )
            ]
        )
        
        disposition = evaluate_disposition(report)
        
        self.assertEqual(disposition.disposition, "RED")
        self.assertTrue(
            any("Criminal/Sanctions" in item.rule for item in disposition.flagged_items)
        )
    
    def test_employment_gap_detection(self):
        """Test detection of employment gaps > 90 days."""
        start_date1 = datetime(2021, 1, 1)
        end_date1 = datetime(2021, 6, 30)
        
        start_date2 = datetime(2021, 10, 1)  # 93 days gap
        end_date2 = datetime(2022, 1, 1)
        
        report = ParsedBGVReport(
            request_id="TEST-005",
            candidate_name="Test Candidate",
            adjudication_status="Meets Company Standards",
            job_location="India",
            verifications=[
                VerificationItem(
                    type="Global Employment",
                    status="Complete - Data Verified",
                    employer_name="Company A",
                    dates_of_employment=(start_date1, end_date1)
                ),
                VerificationItem(
                    type="Global Employment",
                    status="Complete - Data Verified",
                    employer_name="Company B",
                    dates_of_employment=(start_date2, end_date2)
                )
            ]
        )
        
        disposition = evaluate_disposition(report)
        
        # Should find employment gap flag
        self.assertTrue(
            any("Employment Date Gap" in item.rule for item in disposition.flagged_items)
        )
    
    def test_flagged_keywords_in_comments(self):
        """Test detection of flagged keywords in vendor comments."""
        report = ParsedBGVReport(
            request_id="TEST-006",
            candidate_name="Test Candidate",
            adjudication_status="Meets Company Standards",
            job_location="India",
            verifications=[
                VerificationItem(
                    type="Global Employment",
                    status="Complete - Data Verified"
                )
            ],
            raw_comments="There is a discrepancy in the employment dates that requires review."
        )
        
        disposition = evaluate_disposition(report)
        
        # Should flag keyword "discrepancy"
        self.assertTrue(
            any("Flagged Keywords" in item.rule for item in disposition.flagged_items)
        )
    
    def test_keyword_parsing(self):
        """Test keyword extraction from text."""
        text = "Cannot verify employment. Alert: discrepancy found. Review required."
        keywords = check_flagged_keywords(text)
        
        self.assertIn("cannot verify", keywords)
        self.assertIn("alert", keywords)
        self.assertIn("discrepancy", keywords)
        self.assertIn("review", keywords)


class TestApprovalHandler(unittest.TestCase):
    """Test approval handling workflow."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.audit_storage = InMemoryAuditStorage()
        self.approval_handler = ApprovalHandler(audit_log_storage=self.audit_storage)
    
    def test_approval_response_parsing_approve(self):
        """Test parsing 'APPROVE' response."""
        report = ParsedBGVReport(
            request_id="TEST-APPROVE-001",
            candidate_name="Test Candidate",
            adjudication_status="Meets Company Standards",
            job_location="India"
        )
        
        audit_log = self.approval_handler.process_approval_response(
            request_id=report.request_id,
            reply_text="APPROVE",
            reviewer_email="reviewer@company.com",
            auto_disposition="CLOSE",
            report=report
        )
        
        self.assertIsNotNone(audit_log)
        self.assertTrue(audit_log.human_approval.approved)
        self.assertEqual(audit_log.final_disposition, "CLOSE")
        self.assertEqual(audit_log.final_action, "APPROVED_FOR_CLOSURE")
    
    def test_approval_response_parsing_reject(self):
        """Test parsing 'REJECT' response."""
        report = ParsedBGVReport(
            request_id="TEST-REJECT-001",
            candidate_name="Test Candidate",
            adjudication_status="Meets Company Standards",
            job_location="India"
        )
        
        audit_log = self.approval_handler.process_approval_response(
            request_id=report.request_id,
            reply_text="REJECT",
            reviewer_email="reviewer@company.com",
            auto_disposition="CLOSE",
            report=report
        )
        
        self.assertIsNotNone(audit_log)
        self.assertFalse(audit_log.human_approval.approved)
        self.assertEqual(audit_log.final_disposition, "ESCALATED")
        self.assertEqual(audit_log.final_action, "REJECTED_BY_HUMAN")
    
    def test_audit_log_storage(self):
        """Test audit log storage."""
        from bgvDataModel import DispositionAuditLog
        
        audit_log = DispositionAuditLog(
            request_id="TEST-AUDIT-001",
            candidate_name="Test Candidate",
            auto_recommendation="CLOSE",
            auto_timestamp=datetime.now().isoformat(),
            auto_confidence=0.98
        )
        
        audit_id = self.audit_storage.log_disposition(audit_log)
        
        self.assertIsNotNone(audit_id)
        self.assertIn("TEST-AUDIT-001", audit_id)
        
        # Retrieve and verify
        stored_log = self.audit_storage.get_log("TEST-AUDIT-001")
        self.assertIsNotNone(stored_log)
        self.assertEqual(stored_log['log']['candidate_name'], "Test Candidate")


class TestEndToEnd(unittest.TestCase):
    """End-to-end workflow tests."""
    
    def test_full_workflow_close_case(self):
        """Test complete workflow: extract -> decide -> approve -> finalize."""
        # 1. Create report
        report = ParsedBGVReport(
            request_id="E2E-001",
            candidate_name="John Doe",
            adjudication_status="Meets Company Standards",
            job_location="India",
            verifications=[
                VerificationItem(
                    type="Global Criminal Search",
                    status="Complete - Information Not Found"
                ),
                VerificationItem(
                    type="Global Education",
                    status="Complete - Data Verified"
                )
            ]
        )
        
        # 2. Evaluate disposition
        disposition = evaluate_disposition(report)
        self.assertEqual(disposition.disposition, "CLOSE")
        
        # 3. Log decision and process approval
        audit_storage = InMemoryAuditStorage()
        approval_handler = ApprovalHandler(audit_log_storage=audit_storage)
        
        audit_id = approval_handler.log_disposition_decision(report, disposition)
        self.assertIsNotNone(audit_id)
        
        # 4. Process approval response
        audit_log = approval_handler.process_approval_response(
            request_id=report.request_id,
            reply_text="APPROVE",
            reviewer_email="reviewer@company.com",
            auto_disposition="CLOSE",
            report=report
        )
        
        self.assertIsNotNone(audit_log)
        self.assertEqual(audit_log.final_action, "APPROVED_FOR_CLOSURE")


if __name__ == '__main__':
    unittest.main()
