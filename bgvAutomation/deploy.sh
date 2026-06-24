#!/bin/bash
# BGV Automation Deployment Script for Azure
# Usage: ./deploy.sh <resource-group> <function-app-name> <location>

set -e

RESOURCE_GROUP=${1:-bgv-automation}
FUNCTION_APP=${2:-bgv-automation-func}
LOCATION=${3:-eastus}
STORAGE_ACCOUNT="${FUNCTION_APP}storage"

echo "═══════════════════════════════════════════════════════════"
echo "BGV Automation Deployment to Azure"
echo "═══════════════════════════════════════════════════════════"
echo ""
echo "Resource Group: $RESOURCE_GROUP"
echo "Function App: $FUNCTION_APP"
echo "Location: $LOCATION"
echo "Storage Account: $STORAGE_ACCOUNT"
echo ""
read -p "Proceed? (y/n) " -n 1 -r
echo
if [[ ! $REPLY =~ ^[Yy]$ ]]; then
    exit 1
fi

# 1. Create Resource Group
echo "Creating resource group..."
az group create --name "$RESOURCE_GROUP" --location "$LOCATION"

# 2. Create Storage Account
echo "Creating storage account..."
az storage account create \
  --name "$STORAGE_ACCOUNT" \
  --resource-group "$RESOURCE_GROUP" \
  --location "$LOCATION" \
  --sku Standard_LRS

# 3. Create Function App
echo "Creating function app..."
az functionapp create \
  --resource-group "$RESOURCE_GROUP" \
  --consumption-plan-location "$LOCATION" \
  --runtime python \
  --runtime-version 3.11 \
  --functions-version 4 \
  --name "$FUNCTION_APP" \
  --storage-account "$STORAGE_ACCOUNT"

# 4. Configure App Settings
echo "Configuring app settings..."
echo "⚠️  IMPORTANT: Update the following in Azure Portal or via CLI:"
echo ""
echo "   az functionapp config appsettings set \\"
echo "     --name $FUNCTION_APP \\"
echo "     --resource-group $RESOURCE_GROUP \\"
echo "     --settings \\"
echo "       SMTP_SERVER=smtp.office365.com \\"
echo "       SMTP_PORT=587 \\"
echo "       SENDER_EMAIL=your-email@company.com \\"
echo "       SENDER_PASSWORD=your-app-password"
echo ""

# 5. Deploy Code
echo "Deploying code..."
echo "Before deploying, ensure you have:"
echo "  1. Committed all changes to git"
echo "  2. Updated local.settings.json with your credentials"
echo ""
read -p "Ready to deploy? (y/n) " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    func azure functionapp publish "$FUNCTION_APP" --build remote
    echo "✅ Deployment complete!"
    echo ""
    echo "Function endpoint:"
    echo "  https://${FUNCTION_APP}.azurewebsites.net/api/bgv-disposition"
else
    echo "Deployment skipped."
fi

echo ""
echo "═══════════════════════════════════════════════════════════"
echo "Next steps:"
echo "1. Configure app settings in Azure Portal"
echo "2. Test endpoint with sample PDF"
echo "3. Monitor logs: az functionapp log tail --name $FUNCTION_APP --resource-group $RESOURCE_GROUP"
echo "═══════════════════════════════════════════════════════════"
