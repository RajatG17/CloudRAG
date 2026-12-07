import time
import uuid

from botocore.exceptions import ClientError


class JobBusy(Exception):
    pass

class IngestionClaims:

    def __init__(self, table):
        self.table = table

    def acquire(self, job_id:str) -> str | None:
        now = int(time.time())

        owner = uuid.uuid4().hex

        try: 
            self.table.update_item(
                Key={"job_id": job_id},
                UpdateExpression=(
                    "SET #s = :processing, "
                    "$o = :owner, "
                    "lease_until = :lease, "
                    "updated_at = :now"
                ),
                ConditionExpression=(
                    "attribute_not_exists(job_id) "
                    "OR #s = :failed "
                    "OR (#s= :processing "
                    "AND lease_until < :now)"
                ),
                ExpressionAttributeNames={
                    "#s": "status",
                    "#o": "lease_owner",
                },
                ExpressionAttributeValues={
                    ":processing": "PROCESSING",
                    ":failed": "FAILED",
                    ":owner": owner,
                    ":lease": now + 240,
                    ":now": now,
                },
            )

            return owner

        except ClientError as exc:
            if exc.response["Error"]["Code"] != (
                "ConditionalCheckFailedException"
            ): 
                raise

        item = self.table.get_item(
            Key={"job_id": job_id},
            ConsistentRead=True,
        ).get("Item", {})

        if item.get("status") == "COMPLETED":
            return None

        raise JobBusy(
            "Another worker owns this processing job"
        )

    def complete(
            self,
            job_id: str,
            owner: str,
            document_id: str,
            chunk_count: int,
    ):

        now = int(time.time())

        self.table.update_item(
            Key={"job_id": job_id},
            UpdateExpression=(
                "SET #s = :completed, "
                "completed_at = :now, "
                "updated_at = :now, "
                "document_id = :document, "
                "chunk_count = :chunks "
                "REMOVE lease_until, #o"
            ),
            ConditionExpression=(
                "#s = :processing AND #o = :owner"
            ),
            ExpressionAttributeNames={
                "#s": "status",
                "#o": "lease_owner",
            },
            ExpressionAttributeValues={
                ":completed": "COMPLETED",
                ":processing": "PROCESSING",
                ":owner": owner,
                ":now": now,
                ":document": document_id,
                ":chunks": chunk_count,
            },
        )

    def fail(
            self,
            job_id: str,
            owner: str,
            error_type: str,
    ):

        now = int(time.time())

        self.table.update_item(
            Key={"job_id": job_id},
            UpdateExpression=(
                "SET #s = :failed, "
                "updated_at = :now, "
                "error_type = :error "
                "REMOVE lease_until, #o"
            ),
            ConditionExpression=(
                "#s = :processing AND #o = :owner"
            ),
            ExpressionAttributeNames={
                "#s": "status",
                "#o": "lease_owner",
            },
            ExpressionAttributeValues={
                ":failed": "FAILED",
                ":processing": "PROCESSING",
                ":owner": owner,
                ":now": now,
                ":error": error_type[:100],
            },
        )