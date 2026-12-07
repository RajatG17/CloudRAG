import json
import os
import boto3
from dotenv import load_dotenv

load_dotenv()

session = boto3.Session(
    profile_name=os.getenv("AWS_PROFILE") or None,
    region_name=os.getenv("AWS_REGION", "ap-south-1"),
)

sqs = session.client("sqs")

queue_url = sqs.get_queue_url(
    QueueName="cloudrag-ingestion-dev"
)["QueueUrl"]

dlq_url = sqs.get_queue_url(
    QueueName="cloudrag-ingestion-dlq-dev"
)["QueueUrl"]

dlq_arn = sqs.get_queue_attributes(
    QueueUrl=dlq_url,
    AttributeNames=["QueueArn"],
)["Attributes"]["QueueArn"]

sqs.set_queue_attributes(
    QueueUrl=queue_url,
    Attributes={
        "RedrivePolicy": json.dumps({
            "deadLetterTargetArn": dlq_arn,
            "maxReceiveCount": 5,
        }),
        "VisibilityTimeout": "1000",
    },
)

print("SQS redrive policy configured")