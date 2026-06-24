# Quick Start Guide: BGV Automation

## 5-Minute Setup (Local Development)

### Step 1: Clone and Setup (2 min)

```bash
# Navigate to project
cd bgvAutomation

# Create virtual environment
python -m venv venv

# Activate environment
# Windows:
venv\Scripts\activate
# macOS/Linux:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### Step 2: Configure (1 min)

```bash
# Copy config template
cp .env.example .env

# Edit .env with your SMTP credentials
# Minimal required:
#   SENDER_EMAIL=your-email@company.com
#   SENDER_PASSWORD=your-app-password
```

### Step 3: Run Tests (1 min)

```bash
# Run unit tests
python -m pytest tests/test_bgv_automation.py::TestDecisionEngine -v

# Expected output:
# test_close_disposition_no_flags PASSED
# test_red_disposition_discrepancy_found PASSED
# ...
```

### Step 4: Start Function (1 min)

```bash
# Start Azure Functions runtime
func start

# Output should show:
# Listening on 'http://0.0.0.0:7071'
# Functions:
#   bgv-disposition: [POST] http://localhost:7071/api/bgv-disposition
#   health: [GET] http://localhost:7071/api/health
```

### Step 5: Test with Sample PDF

Open new terminal:

```bash
# Test with sample PDF
curl -X POST http://localhost:7071/api/bgv-disposition \
  -F "pdf_report=@../Authbridge\ Sample\ Report.pdf" \
  -F "email=your-email@company.com"
```

Expected response:
```json
{
  "success": true,
  "request_id": "...",
  "disposition": "CLOSE",
  "email_sent": true,
  "status": "PENDING_APPROVAL"
}
```

✅ **Done!** Your local environment is ready.

---

## Common Tasks

### Running Tests

```bash
# Run all tests
python -m pytest tests/ -v

# Run specific test class
python -m pytest tests/test_bgv_automation.py::TestDecisionEngine -v

# Run with coverage
pip install pytest-cov
pytest tests/ --cov=. --cov-report=html
```

### Testing Decision Logic Manually

```python
# In Python REPL
from bgvDataModel import ParsedBGVReport, VerificationItem
from bgvDecisionEngine import evaluate_disposition

# Create a test report
report = ParsedBGVReport(
    request_id="TEST-001",
    candidate_name="Test",
    adjudication_status="Meets Company Standards",
    job_location="India",
    verifications=[
        VerificationItem(
            type="Global Criminal Search",
            status="Complete - Information Not Found"
        )
    ]
)

# Evaluate
disposition = evaluate_disposition(report)
print(f"Disposition: {disposition.disposition}")
print(f"Reason: {disposition.reason}")
print(f"Confidence: {disposition.confidence}")
```

### Deploying to Azure

```bash
# Quick deploy
./deploy.ps1  # Windows
# or
./deploy.sh   # macOS/Linux

# Manual deploy
func azure functionapp publish bgv-automation-func
```

### Monitoring

```bash
# Local logs
func logs

# Azure logs
az functionapp log tail --name bgv-automation-func --resource-group bgv-automation

# View specific request
# In Application Insights: Search for request_id
```

---

## Approval Workflow Example

### 1. System Sends Email

```
Subject: BGV Case Review Required - HA-121925-8S4TB - Candidate: John Doe

AUTOMATED RECOMMENDATION: CLOSE
Confidence: 98%

Summary: All verifications complete with no discrepancies.

VERIFICATION DETAILS:
✓ Global Criminal Search — Complete - Information Not Found
✓ Global Education — Complete - Data Verified
✓ Global Employment — Complete - Data Verified

Red Flags Detected: None

═ WHAT YOU NEED TO DO ═

Reply to this email with:
    APPROVE   — Mark case CLOSED
    REJECT    — Flag for manual review

Please reply with just: APPROVE or REJECT
```

### 2. Human Reviews & Replies

Human receives email, reviews details, replies:
```
APPROVE
```

### 3. System Processes Reply

```
Request ID: HA-121925-8S4TB
Auto Recommendation: CLOSE
Human Decision: APPROVE
Final Disposition: CLOSE
Status: APPROVED_FOR_CLOSURE
Audit ID: AUDIT-1-HA-121925-8S4TB
Timestamp: 2026-06-23T10:15:00Z
```

### 4. Confirmation Sent

```
Subject: BGV Case APPROVED_FOR_CLOSURE - HA-121925-8S4TB

Final Disposition: APPROVED_FOR_CLOSURE
Approved By: reviewer@company.com
Timestamp: 2026-06-23T10:15:30Z

Status: This decision has been logged in the audit trail.
```

---

## Troubleshooting

### "SMTP Authentication Failed"

```
Error: (535, b'5.7.139 Authentication unsuccessful...')
```

**Fix:**
1. Verify you're using **app password**, not regular password
2. For Office 365: Create app password at https://account.microsoft.com/account/manage-my-microsoft-account
3. For Gmail: Enable 2FA, create app password at https://myaccount.google.com/apppasswords

### "PDF Extraction Failed"

```
Error: "PDF text extraction failed"
```

**Fix:**
1. Verify PDF is not corrupted: `pdfinfo file.pdf`
2. Check file size (should be < 50MB)
3. Try with sample report: `../Authbridge\ Sample\ Report.pdf`
4. Enable DEBUG: `LOG_LEVEL=DEBUG` in .env

### "Function Timeout"

```
Error: Function execution timeout 5 minutes exceeded
```

**Fix:**
1. Increase timeout in `host.json`: `"functionTimeout": "00:10:00"`
2. Optimize PDF extraction
3. For large batches: Use async processing

### "No Email Received"

**Check:**
1. Email configuration in local.settings.json
2. Firewall blocking SMTP port 587
3. Function logs: `func logs`
4. Spam folder (Gmail, Outlook)

---

## Next Steps

1. **Integrate with your ATS/HRIS** — Modify API to accept integration-specific fields
2. **Setup Azure Dashboard** — Monitor function invocations, errors, latency
3. **Configure alerts** — Email/Slack on RED cases or function errors
4. **Customize rules** — Adjust employment gap threshold, add vendor-specific rules
5. **Bulk processing** — Add batch PDF upload support
6. **AI reasoning** — Integrate Azure OpenAI for edge cases

---

## Support

- **Logs:** `func logs` (local) or Azure Portal → Function App → Logs
- **Tests:** Run `pytest tests/` to verify functionality
- **Documentation:** See README.md for full API reference

---

**Version:** v1.0 | **Last Updated:** 2026-06-23
