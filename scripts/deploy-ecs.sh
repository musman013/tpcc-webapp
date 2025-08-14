#!/bin/bash
set -e

# Configuration
PRIMARY_REGION="us-west-2"
SECONDARY_REGION="us-east-1"
APP_NAME="tpcc-webapp"
CLUSTER_NAME="${APP_NAME}-cluster"
ACCOUNT_ID="928193943044"
TASK_DEFINITION="task-definition.json"

# Function to create or update service
deploy_service() {
    local region=$1
    local subnet1=$2
    local subnet2=$3
    local sg_id=$4

    echo "Deploying to $region"

    # Check if service exists
    if aws ecs describe-services \
        --cluster "$CLUSTER_NAME" \
        --services "${APP_NAME}-service" \
        --region "$region" \
        --query "services[?status=='ACTIVE'].status" \
        --output text | grep -q "ACTIVE"; then
        
        echo "Updating existing service in $region"
        aws ecs update-service \
            --cluster "$CLUSTER_NAME" \
            --service "${APP_NAME}-service" \
            --task-definition "$APP_NAME" \
            --region "$region"
    else
        echo "Creating new service in $region"
        aws ecs create-service \
            --cluster "$CLUSTER_NAME" \
            --service-name "${APP_NAME}-service" \
            --task-definition "$APP_NAME" \
            --desired-count 1 \
            --launch-type "FARGATE" \
            --network-configuration "awsvpcConfiguration={subnets=[${subnet1},${subnet2}],securityGroups=[${sg_id}],assignPublicIp=ENABLED}" \
            --region "$region"
    fi
}

# Main deployment flow
for region in "$PRIMARY_REGION" "$SECONDARY_REGION"; do
    # Get network configuration
    vpc_id=$(aws ec2 describe-vpcs \
        --region "$region" \
        --filters "Name=isDefault,Values=true" \
        --query "Vpcs[0].VpcId" \
        --output text)
    
    subnets=($(aws ec2 describe-subnets \
        --region "$region" \
        --filters "Name=vpc-id,Values=$vpc_id" \
        --query "Subnets[0:2].SubnetId" \
        --output text))
    
    sg_id=$(aws ec2 describe-security-groups \
        --region "$region" \
        --filters "Name=group-name,Values=${APP_NAME}-sg" \
        --query "SecurityGroups[0].GroupId" \
        --output text)

    # Create temp task definition
    temp_task_def="task-definition-${region}.json"
    cp "$TASK_DEFINITION" "$temp_task_def"
    
    # Update placeholders (macOS/Linux compatible)
    if [[ "$(uname)" == "Darwin" ]]; then
        sed -i "" "s|ACCOUNT_ID_PLACEHOLDER|$ACCOUNT_ID|g" "$temp_task_def"
        sed -i "" "s|REGION_PLACEHOLDER|$region|g" "$temp_task_def"
    else
        sed -i "s|ACCOUNT_ID_PLACEHOLDER|$ACCOUNT_ID|g" "$temp_task_def"
        sed -i "s|REGION_PLACEHOLDER|$region|g" "$temp_task_def"
    fi

    # Register task definition
    aws ecs register-task-definition \
        --cli-input-json "file://$temp_task_def" \
        --region "$region"

    # Deploy service
    deploy_service "$region" "${subnets[0]}" "${subnets[1]}" "$sg_id"

    # Cleanup
    rm "$temp_task_def"
done

echo "Deployment completed successfully!"