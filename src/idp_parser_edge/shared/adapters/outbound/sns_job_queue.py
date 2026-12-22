import asyncio
import json

import boto3


class SnsJobQueue:
    def __init__(self, *, topic_arn: str, region: str, profile: str | None) -> None:
        self._topic_arn = topic_arn
        self._sns = boto3.Session(profile_name=profile, region_name=region).client("sns")

    async def enqueue(self, job_id: str) -> None:
        await asyncio.to_thread(
            self._sns.publish,
            TopicArn=self._topic_arn,
            Message=json.dumps({"job_id": job_id}),
        )
