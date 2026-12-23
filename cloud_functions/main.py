"""
Serverless Cloud Function Entrypoints (AWS Lambda & Google Cloud Functions)
--------------------------------------------------------------------------
Supports:
  1. AWS Lambda Scheduled / HTTP Trigger (`lambda_handler`)
  2. AWS Lambda + API Gateway ASGI Adapter (`api_lambda_handler` via Mangum)
  3. Google Cloud Functions Gen2 HTTP Trigger (`gcf_automation_handler`)
"""

from __future__ import annotations

import json
import os
from typing import Any, Dict

from platform.app import app, execute_automation_pipeline

# ASGI adapter so the full FastAPI + Dashboard can run on AWS Lambda + API Gateway
try:
    from mangum import Mangum

    api_lambda_handler = Mangum(app, lifespan="auto")
except ImportError:  # pragma: no cover
    api_lambda_handler = None


def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    AWS Lambda entrypoint for scheduled EventBridge automation runs
    or direct Lambda invocations.
    """
    # If invoked via API Gateway HTTP event and Mangum is available, delegate to FastAPI
    if api_lambda_handler is not None and ("requestContext" in event or "httpMethod" in event):
        return api_lambda_handler(event, context)

    result = execute_automation_pipeline()
    return {
        "statusCode": 200,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(result.model_dump()),
    }


def gcf_automation_handler(request: Any) -> tuple[str, int, Dict[str, str]]:
    """
    Google Cloud Functions (Gen2 HTTP) entrypoint.
    Deploy with:
      gcloud functions deploy skillnexis-automation --gen2 --runtime=python312 \
        --entry-point=gcf_automation_handler --trigger-http --allow-unauthenticated
    """
    result = execute_automation_pipeline()
    return (
        json.dumps(result.model_dump()),
        200,
        {"Content-Type": "application/json"},
    )


if __name__ == "__main__":
    # Local smoke invocation
    print(json.dumps(lambda_handler({}, None), indent=2))
