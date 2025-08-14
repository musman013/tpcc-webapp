#!/bin/bash
set -e

# Configuration
PRIMARY_REGION="us-west-2"
SECONDARY_REGION="us-east-1"
ACCOUNT_ID="928193943044"
APP_NAME="tpcc-webapp"

# Create ECR repositories (if they don't exist)
for region in $PRIMARY_REGION $SECONDARY_REGION; do
    aws ecr describe-repositories --repository-names $APP_NAME --region $region || \
    aws ecr create-repository --repository-name $APP_NAME --region $region
done

# Create ECS clusters (if they don't exist)
for region in $PRIMARY_REGION $SECONDARY_REGION; do
    aws ecs describe-clusters --cluster-name $APP_NAME-cluster --region $region || \
    aws ecs create-cluster --cluster-name $APP_NAME-cluster --region $region
done

# Create security groups (proper AWS CLI syntax)
for region in $PRIMARY_REGION $SECONDARY_REGION; do
    # Get default VPC ID
    vpc_id=$(aws ec2 describe-vpcs --region $region --filters "Name=isDefault,Values=true" --query "Vpcs[0].VpcId" --output text)
    
    # Create security group
    sg_id=$(aws ec2 create-security-group \
        --region $region \
        --group-name "$APP_NAME-ecs-sg" \
        --description "Security group for $APP_NAME ECS service" \
        --vpc-id $vpc_id \
        --output text --query "GroupId")
    
    # Authorize ingress (correct syntax)
    aws ec2 authorize-security-group-ingress \
        --region $region \
        --group-id $sg_id \
        --protocol tcp \
        --port 3000 \
        --cidr 0.0.0.0/0
    
    echo "Created security group $sg_id in $region"
done