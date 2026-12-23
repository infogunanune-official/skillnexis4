#!/usr/bin/env bash
set -euo pipefail

# ==============================================================================
# Cloud Deployment Script: AWS Lambda (SAM) & Google Cloud Functions (Gen2)
# ==============================================================================

TARGET="${1:-gcf}"
REGION="${CLOUD_REGION:-us-central1}"

case "$TARGET" in
  gcf)
    echo "Deploying to Google Cloud Functions (Gen2) in region $REGION..."
    gcloud functions deploy skillnexis-ai-automation \
      --gen2 \
      --runtime=python312 \
      --region="$REGION" \
      --source=. \
      --entry-point=gcf_automation_handler \
      --trigger-http \
      --allow-unauthenticated \
      --set-env-vars="DEMO_MODE=true,DATABASE_PATH=/tmp/automation_platform.db"
    ;;
  aws)
    echo "Building & deploying to AWS Lambda via AWS SAM..."
    sam build -t cloud_functions/template.yaml
    sam deploy --guided --template-file .aws-sam/build/template.yaml
    ;;
  cloudrun)
    echo "Deploying containerized platform to Google Cloud Run..."
    gcloud run deploy skillnexis-ai-platform \
      --source=. \
      --region="$REGION" \
      --allow-unauthenticated \
      --set-env-vars="DEMO_MODE=true"
    ;;
  *)
    echo "Usage: ./cloud_functions/deploy.sh [gcf|aws|cloudrun]"
    exit 1
    ;;
esac
