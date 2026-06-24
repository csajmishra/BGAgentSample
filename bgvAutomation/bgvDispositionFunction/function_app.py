"""
Azure Functions Python worker - function app configuration.
This file defines the Azure Functions app for local development and deployment.
"""

import azure.functions as func
from bgvDispositionFunction import main as bgv_disposition_main

app = func.FunctionApp()


@app.route(route="bgv-disposition", methods=["POST"])
async def bgv_disposition(req: func.HttpRequest) -> func.HttpResponse:
    """BGV disposition endpoint."""
    return await bgv_disposition_main(req)


@app.route(route="health", methods=["GET"])
async def health_check(req: func.HttpRequest) -> func.HttpResponse:
    """Health check endpoint."""
    return func.HttpResponse("BGV Automation service is running", status_code=200)
