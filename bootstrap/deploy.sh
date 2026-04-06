#!/bin/bash
set -euo pipefail

# ============================================================================
# Deploy the bootstrap Lambda + Function URL
# Run once from a machine with AWS admin access.
# ============================================================================

FUNCTION_NAME="server-bootstrap"
REGION="${AWS_DEFAULT_REGION:-us-east-1}"
ROLE_NAME="lambda-bootstrap-role"

echo "=== Deploying Bootstrap Lambda ==="

# Step 1: Create IAM role if it doesn't exist
echo "[1/5] Creating IAM role..."
ROLE_ARN=$(aws iam get-role --role-name "$ROLE_NAME" --query Role.Arn --output text 2>/dev/null || echo "")

if [ -z "$ROLE_ARN" ]; then
    ROLE_ARN=$(aws iam create-role \
        --role-name "$ROLE_NAME" \
        --assume-role-policy-document '{
            "Version": "2012-10-17",
            "Statement": [{
                "Effect": "Allow",
                "Principal": {"Service": "lambda.amazonaws.com"},
                "Action": "sts:AssumeRole"
            }]
        }' \
        --query Role.Arn --output text)

    # Attach basic Lambda execution + SSM read
    aws iam attach-role-policy --role-name "$ROLE_NAME" \
        --policy-arn arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole

    aws iam put-role-policy --role-name "$ROLE_NAME" \
        --policy-name ssm-read \
        --policy-document '{
            "Version": "2012-10-17",
            "Statement": [{
                "Effect": "Allow",
                "Action": ["ssm:GetParameter"],
                "Resource": "arn:aws:ssm:*:*:parameter/bootstrap/*"
            }]
        }'

    echo "  Waiting for role propagation..."
    sleep 10
fi
echo "  Role: $ROLE_ARN"

# Step 2: Create bootstrap token if not exists
echo "[2/5] Setting bootstrap token..."
if ! aws ssm get-parameter --name /bootstrap/TOKEN --region "$REGION" &>/dev/null; then
    TOKEN=$(openssl rand -hex 32)
    aws ssm put-parameter --name /bootstrap/TOKEN --value "$TOKEN" --type SecureString --region "$REGION"
    echo "  Token created: $TOKEN"
    echo "  SAVE THIS TOKEN — you need it to run the bootstrap"
else
    TOKEN=$(aws ssm get-parameter --name /bootstrap/TOKEN --with-decryption --query Parameter.Value --output text --region "$REGION")
    echo "  Token already exists"
fi

# Step 3: Package Lambda
echo "[3/5] Packaging..."
cd "$(dirname "$0")"
zip -j /tmp/bootstrap.zip lambda_function.py bootstrap.sh

# Step 4: Create or update Lambda
echo "[4/5] Deploying Lambda..."
if aws lambda get-function --function-name "$FUNCTION_NAME" --region "$REGION" &>/dev/null; then
    aws lambda update-function-code \
        --function-name "$FUNCTION_NAME" \
        --zip-file fileb:///tmp/bootstrap.zip \
        --region "$REGION" \
        --query FunctionArn --output text
    echo "  Updated existing function"
else
    aws lambda create-function \
        --function-name "$FUNCTION_NAME" \
        --runtime python3.12 \
        --handler lambda_function.handler \
        --zip-file fileb:///tmp/bootstrap.zip \
        --role "$ROLE_ARN" \
        --timeout 10 \
        --region "$REGION" \
        --query FunctionArn --output text
    echo "  Created new function"
fi

# Step 5: Create Function URL
echo "[5/5] Creating Function URL..."
URL=$(aws lambda get-function-url-config --function-name "$FUNCTION_NAME" --region "$REGION" --query FunctionUrl --output text 2>/dev/null || echo "")

if [ -z "$URL" ] || [ "$URL" = "None" ]; then
    URL=$(aws lambda create-function-url-config \
        --function-name "$FUNCTION_NAME" \
        --auth-type NONE \
        --region "$REGION" \
        --query FunctionUrl --output text)

    # Allow public invoke (auth is handled by our token check)
    aws lambda add-permission \
        --function-name "$FUNCTION_NAME" \
        --statement-id function-url-public \
        --action lambda:InvokeFunctionUrl \
        --principal "*" \
        --function-url-auth-type NONE \
        --region "$REGION" 2>/dev/null || true
fi

echo ""
echo "=========================================="
echo "  Bootstrap deployed!"
echo "=========================================="
echo ""
echo "  URL: ${URL}bootstrap?token=${TOKEN}"
echo ""
echo "  On a new server run:"
echo "    curl -sL '${URL}bootstrap?token=${TOKEN}' | bash"
echo ""

rm /tmp/bootstrap.zip
