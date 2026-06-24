# BGV Automation: Human-in-the-Loop Disposition System

Automated background verification (BGV) case disposition with **human-in-the-loop approval** workflow. Extracts PDFs, evaluates against 6 red-flag rules, sends approval emails, and logs all decisions to audit trail.

## Architecture

```
PDF Upload (HTTP POST)
    ↓
[Extract & Parse] → Structured data
    ↓
[Decision Engine] → 6-rule evaluation
    ↓
[Disposition] → CLOSE / RED / REVIEW_NEEDED
    ↓
[Send Approval Email] → "Reply with APPROVE or REJECT"
    ↓
[Human Reviews] → Approves/Rejects
    ↓
[Log Decision] → Audit trail with human approval
    ↓
[Return Result] → Final disposition
```

## Features

✅ **PDF Extraction** — Parses BGV reports from HireRight, Authbridge, etc.
✅ **6-Rule Decision Engine** — Automatic red-flag detection
✅ **Human-in-the-Loop** — No auto-updates; human review required
✅ **Email-Based Approval** — Simple reply with APPROVE/REJECT
✅ **Audit Trail** — Complete logging of automated + human decisions
✅ **Azure-Native** — Functions, Table Storage, Application Insights
✅ **Scalable** — Serverless, pay-per-use

## Decision Rules

A case is marked **RED** if ANY of these fire:

1. **Discrepancy Found** — Status contains "Discrepancy"
2. **Verification Blocked** — Status is "Closed - Not Verified per Guidelines"
3. **Criminal/Sanctions Alert** — Criminal or sanctions data found
4. **Employment Date Gaps** — Gap > 90 days between employments
5. **Education Failure** — Education not "Complete - Data Verified"
6. **Flagged Keywords** — Comments contain red-flag keywords (discrepancy, alert, unacceptable, etc.)

Otherwise → **CLOSE** ✓

**Exception:** If overall status says "Meets Standards" BUT rules 1–3 fire → **REVIEW_NEEDED**

## Project Structure

```
bgvAutomation/
├── bgvDataModel.py                  # Data classes
├── bgvDecisionEngine.py             # 6-rule evaluation
├── bgvExtractor.py                  # PDF extraction
├── emailNotifier.py                 # Email templates & SMTP
├── bgvApprovalHandler.py            # Approval workflow & audit logging
├── bgvDispositionFunction/
│   ├── __init__.py                  # Azure Function entry point
│   └── function_app.py              # Function app config
├── tests/
│   └── test_bgv_automation.py       # Unit & integration tests
├── config/
│   └── (optional: config files)
├── requirements.txt                 # Python dependencies
├── host.json                        # Azure Functions config
├── .env.example                     # Environment variables template
├── local.settings.json              # Local dev settings
└── README.md                        # This file
```

## Quick Start (Local Development)

### 1. Prerequisites

- Python 3.9+
- Azure Functions Core Tools: `npm install -g azure-functions-core-tools@4`
- pip

### 2. Setup

```bash
# Clone/navigate to project
cd bgvAutomation

# Create virtual environment
python -m venv venv

# Activate (Windows)
venv\Scripts\activate
# Or (macOS/Linux)
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Copy .env template and configure
cp .env.example .env
# Edit .env with your credentials
```

### 3. Configure Local Settings

Create `local.settings.json`:

```json
{
  "IsEncrypted": false,
  "Values": {
    "AzureWebJobsStorage": "UseDevelopmentStorage=true",
    "FUNCTIONS_WORKER_RUNTIME": "python",
    "SMTP_SERVER": "smtp.office365.com",
    "SMTP_PORT": "587",
    "SENDER_EMAIL": "bgv-automation@yourcompany.com",
    "SENDER_PASSWORD": "your-app-password"
  }
}
```

### 4. Run Tests

```bash
python -m pytest tests/ -v
# Or
python -m unittest tests.test_bgv_automation -v
```

### 5. Run Locally

```bash
# Start Azure Functions runtime
func start

# Function will be available at: http://localhost:7071/api/bgv-disposition
```

### 6. Test the Endpoint

```bash
# Create a test POST request
curl -X POST http://localhost:7071/api/bgv-disposition \
  -F "pdf_report=@sample.pdf" \
  -F "email=your-email@company.com"
```

Expected response:

```json
{
  "success": true,
  "request_id": "HA-121925-8S4TB",
  "candidate_name": "John Doe",
  "disposition": "CLOSE",
  "reason": "All verifications complete with no discrepancies.",
  "confidence": 0.98,
  "flagged_items": 0,
  "email_sent": true,
  "audit_id": "AUDIT-1-HA-121925-8S4TB",
  "status": "PENDING_APPROVAL",
  "message": "Disposition recommendation (CLOSE) sent to your-email@company.com. Awaiting human approval."
}
```

## Approval Workflow

### Step 1: System Sends Email

Human receives email with:
- Full report details
- Flagged items (if any)
- Automated recommendation (CLOSE/RED/REVIEW_NEEDED)
- Instructions: "Reply with APPROVE or REJECT"

### Step 2: Human Reviews & Replies

Human reviews email and replies with one word:
- **APPROVE** → Accept recommendation, case marked final
- **REJECT** → Escalate for manual investigation

### Step 3: System Logs Decision

System parses reply, logs:
- Automated recommendation
- Human's decision + email + timestamp
- Final disposition

### Step 4: Confirmation Sent

Confirmation email sent to requester showing decision is recorded.

## Deployment to Azure

### 1. Create Azure Resources

```bash
# Resource Group
az group create --name bgv-automation --location eastus

# Storage Account (for audit logs)
az storage account create \
  --name bgvautomationstorage \
  --resource-group bgv-automation \
  --location eastus

# Function App
az functionapp create \
  --resource-group bgv-automation \
  --consumption-plan-location eastus \
  --runtime python \
  --runtime-version 3.11 \
  --functions-version 4 \
  --name bgv-automation-func \
  --storage-account bgvautomationstorage
```

### 2. Configure Application Settings

```bash
az functionapp config appsettings set \
  --name bgv-automation-func \
  --resource-group bgv-automation \
  --settings \
    SMTP_SERVER=smtp.office365.com \
    SENDER_EMAIL=bgv-automation@yourcompany.com \
    SENDER_PASSWORD=your-app-password
```

### 3. Deploy Code

```bash
# Create deployment package
func azure functionapp publish bgv-automation-func

# Or use deployment slot for staging
func azure functionapp publish bgv-automation-func --slot staging
```

### 4. Monitor

```bash
# View logs
az functionapp log tail --name bgv-automation-func --resource-group bgv-automation

# Check Application Insights
az monitor app-insights show \
  --resource-group bgv-automation \
  --query "instrumentationKey"
```

## API Reference

### Endpoint: POST /api/bgv-disposition

#### Request

**Headers:**
```
Content-Type: multipart/form-data
```

**Body:**
```
- pdf_report (file, required): BGV PDF file
- email (string, required): Recipient email address
```

**Example:**
```bash
curl -X POST http://localhost:7071/api/bgv-disposition \
  -F "pdf_report=@report.pdf" \
  -F "email=reviewer@company.com"
```

#### Response

**Success (200):**
```json
{
  "success": true,
  "request_id": "HA-121925-8S4TB",
  "candidate_name": "John Doe",
  "disposition": "CLOSE|RED|REVIEW_NEEDED",
  "reason": "...",
  "confidence": 0.98,
  "flagged_items": 0,
  "email_sent": true,
  "audit_id": "AUDIT-1-HA-121925-8S4TB",
  "status": "PENDING_APPROVAL"
}
```

**Error (400/500):**
```json
{
  "error": "Missing 'pdf_report' file",
  "code": "VALIDATION_ERROR"
}
```

## Configuration

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `SMTP_SERVER` | SMTP server | smtp.office365.com |
| `SMTP_PORT` | SMTP port | 587 |
| `SENDER_EMAIL` | Email sender | bgv-automation@company.com |
| `SENDER_PASSWORD` | SMTP password | (required) |
| `EMPLOYMENT_GAP_THRESHOLD_DAYS` | Gap threshold | 90 |
| `LOG_LEVEL` | Log verbosity | INFO |

Set in Azure Function App settings or local `.env` file.

## Testing

### Run Unit Tests

```bash
python -m pytest tests/test_bgv_automation.py -v
```

### Run Integration Test with Sample

```bash
python -m pytest tests/test_bgv_automation.py::TestEndToEnd -v
```

### Manual Test with Sample Reports

```bash
# Download sample reports to tests/ folder
# Run with actual PDFs
curl -X POST http://localhost:7071/api/bgv-disposition \
  -F "pdf_report=@tests/hireright_sample.pdf" \
  -F "email=test@company.com"
```

## Troubleshooting

### Email Not Sending

1. Check SMTP credentials in `.env`
2. Verify app password (not regular password for Office 365)
3. Check firewall/network access to SMTP port 587
4. Enable "Less secure app access" if using Gmail

### PDF Extraction Issues

1. Verify PDF is valid: `pdfinfo file.pdf`
2. Check report format matches HireRight structure
3. Increase extraction timeout if PDF is large
4. Enable DEBUG logging: `LOG_LEVEL=DEBUG`

### Function Timeout

- Increase timeout in `host.json` (default 5 min)
- Optimize PDF extraction for large files
- Consider async processing for bulk jobs

### Audit Log Issues

- Verify Azure Storage connection string
- Check Table Storage permissions
- Ensure table exists: `bgv_disposition_audit`

## Examples

### Example 1: CLOSE Case (No Flags)

**Input:** HireRight report, all checks "Complete - Data Verified", no discrepancies

**Workflow:**
1. System extracts report
2. Evaluates all 6 rules → No flags
3. Disposition: `CLOSE` (confidence 0.98)
4. Sends email: "Reply with APPROVE"
5. Human replies: "APPROVE"
6. System logs and confirms

**Audit:**
```json
{
  "request_id": "HA-121925-8S4TB",
  "auto_recommendation": "CLOSE",
  "human_decision": "APPROVE",
  "final_disposition": "CLOSE",
  "final_action": "APPROVED_FOR_CLOSURE"
}
```

### Example 2: RED Case (Discrepancy)

**Input:** Report with employment discrepancy, status "Complete - Discrepancy"

**Workflow:**
1. Extracts report
2. Rule 1 triggers: Discrepancy found
3. Disposition: `RED` (confidence 0.95)
4. Sends email: "Review recommended, reply APPROVE to accept or REJECT"
5. Human replies: "REJECT"
6. System logs as escalated

**Audit:**
```json
{
  "request_id": "HA-121926-TEST",
  "auto_recommendation": "RED",
  "human_decision": "REJECT",
  "final_disposition": "ESCALATED",
  "final_action": "REJECTED_BY_HUMAN"
}
```

## Roadmap

- [ ] Azure Document Intelligence integration (replace regex extraction)
- [ ] Scheduled email reminder for pending approvals
- [ ] Dashboard for viewing pending/approved cases
- [ ] Multi-vendor support (Authbridge, GCheck, etc.)
- [ ] Bulk PDF upload (batch processing)
- [ ] AI reasoning for edge cases (Azure OpenAI)
- [ ] Export disposition history (CSV/Excel)
- [ ] Custom decision rules (configurable thresholds)

## Support

For issues or questions:
1. Check logs: `func logs` (local) or Azure Portal (cloud)
2. Review test suite for usage examples
3. See Troubleshooting section above

## License

Internal use only. Proprietary.

## Version

**v1.0** — Initial release with human-in-the-loop approval workflow.
