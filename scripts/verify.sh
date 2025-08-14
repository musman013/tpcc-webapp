# for region in us-west-2 us-east-1; do
#     echo "Region: $region"
#     aws ecs describe-services --cluster tpcc-cluster --services tpcc-service --region $region
#     echo ""
# done

for region in us-west-2 us-east-1; do
    echo "Region: $region"
    task_arn=$(aws ecs list-tasks --cluster tpcc-cluster --region $region --query "taskArns[0]" --output text)
    eni_id=$(aws ecs describe-tasks --cluster tpcc-cluster --tasks $task_arn --region $region --query "tasks[0].attachments[0].details[?name=='networkInterfaceId'].value" --output text)
    public_ip=$(aws ec2 describe-network-interfaces --network-interface-ids $eni_id --region $region --query "NetworkInterfaces[0].Association.PublicIp" --output text)
    echo "Access your app at: http://$public_ip:3000"
done