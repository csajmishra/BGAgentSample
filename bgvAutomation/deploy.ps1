# BGV Automation Deployment Script for Azure (PowerShell)
# Usage: .\deploy.ps1 -ResourceGroup bgv-automation -FunctionApp bgv-automation-func -Location eastus

param(
    [string]$ResourceGroup = "bgv-automation",
    [string]$FunctionApp = "bgv-automation-func",
    [string]$Location = "eastus"
)

$StorageAccount = "$($FunctionApp)storage"

Write-Host "═══════════════════════════════════════════════════════════" -ForegroundColor Cyan
Write-Host "BGV Automation Deployment to Azure" -ForegroundColor Cyan
Write-Host "═══════════════════════════════════════════════════════════" -ForegroundColor Cyan
Write-Host ""
Write-Host "Resource Group: $ResourceGroup"
Write-Host "Function App: $FunctionApp"
Write-Host "Location: $Location"
Write-Host "Storage Account: $StorageAccount"
Write-Host ""

$proceed = Read-Host "Proceed with deployment? (y/n)"
if ($proceed -ne "y" -and $proceed -ne "Y") {
    Write-Host "Deployment cancelled."
    exit 1
}

# 1. Create Resource Group
Write-Host "Creating resource group..." -ForegroundColor Yellow
az group create --name $ResourceGroup --location $Location

if ($LASTEXITCODE -ne 0) {
    Write-Host "Failed to create resource group." -ForegroundColor Red
    exit 1
}

# 2. Create Storage Account
Write-Host "Creating storage account..." -ForegroundColor Yellow
az storage account create `
    --name $StorageAccount `
    --resource-group $ResourceGroup `
    --location $Location `
    --sku Standard_LRS

if ($LASTEXITCODE -ne 0) {
    Write-Host "Failed to create storage account." -ForegroundColor Red
    exit 1
}

# 3. Create Function App
Write-Host "Creating function app..." -ForegroundColor Yellow
az functionapp create `
    --resource-group $ResourceGroup `
    --consumption-plan-location $Location `
    --runtime python `
    --runtime-version 3.11 `
    --functions-version 4 `
    --name $FunctionApp `
    --storage-account $StorageAccount

if ($LASTEXITCODE -ne 0) {
    Write-Host "Failed to create function app." -ForegroundColor Red
    exit 1
}

# 4. Configure App Settings
Write-Host ""
Write-Host "⚠️  IMPORTANT: Update app settings in Azure Portal" -ForegroundColor Yellow
Write-Host ""
Write-Host "Run this command to set app settings:"
Write-Host ""
Write-Host "az functionapp config appsettings set \" -ForegroundColor Green
Write-Host "  --name $FunctionApp \" -ForegroundColor Green
Write-Host "  --resource-group $ResourceGroup \" -ForegroundColor Green
Write-Host "  --settings \" -ForegroundColor Green
Write-Host "    SMTP_SERVER=smtp.office365.com \" -ForegroundColor Green
Write-Host "    SMTP_PORT=587 \" -ForegroundColor Green
Write-Host "    SENDER_EMAIL=your-email@company.com \" -ForegroundColor Green
Write-Host "    SENDER_PASSWORD=your-app-password" -ForegroundColor Green
Write-Host ""

# 5. Deploy Code
Write-Host "Ready to deploy code..." -ForegroundColor Yellow
Write-Host ""
Write-Host "Before deploying, ensure:" -ForegroundColor Yellow
Write-Host "  1. local.settings.json is updated with your credentials"
Write-Host "  2. All changes are committed"
Write-Host ""

$deploy = Read-Host "Deploy now? (y/n)"
if ($deploy -eq "y" -or $deploy -eq "Y") {
    Write-Host "Publishing function app..." -ForegroundColor Yellow
    func azure functionapp publish $FunctionApp --build remote
    
    if ($LASTEXITCODE -eq 0) {
        Write-Host ""
        Write-Host "✅ Deployment complete!" -ForegroundColor Green
        Write-Host ""
        Write-Host "Function endpoint:" -ForegroundColor Cyan
        Write-Host "  https://$FunctionApp.azurewebsites.net/api/bgv-disposition"
    } else {
        Write-Host "Deployment failed." -ForegroundColor Red
        exit 1
    }
} else {
    Write-Host "Deployment skipped."
}

Write-Host ""
Write-Host "═══════════════════════════════════════════════════════════" -ForegroundColor Cyan
Write-Host "Next steps:" -ForegroundColor Cyan
Write-Host "1. Configure app settings in Azure Portal or via CLI"
Write-Host "2. Test endpoint with sample PDF"
Write-Host "3. Monitor logs: az functionapp log tail --name $FunctionApp --resource-group $ResourceGroup"
Write-Host "═══════════════════════════════════════════════════════════" -ForegroundColor Cyan
