"""Real Bedrock reasoning; no canned fallback pretending to be an AI response."""
import json
import os

import boto3
from botocore.config import Config


class BedrockModel:
    def __init__(self, logger):
        self.logger = logger
        self.model_id = os.getenv("BEDROCK_MODEL_ID", "amazon.nova-micro-v1:0")
        self.client = boto3.client(
            "bedrock-runtime", region_name=os.getenv("AWS_REGION", "us-east-1"),
            config=Config(retries={"total_max_attempts": 4, "mode": "adaptive"},
                          connect_timeout=10, read_timeout=90),
        )

    def reason(self, role, system, evidence, max_tokens=900):
        prompt = json.dumps(evidence, default=str)
        self.logger.event("model_request", role=role, model_id=self.model_id,
                          system=system, prompt=prompt)
        response = self.client.converse(
            modelId=self.model_id, system=[{"text": system}],
            messages=[{"role": "user", "content": [{"text": prompt}]}],
            inferenceConfig={"maxTokens": max_tokens, "temperature": 0.1},
        )
        text = "".join(b.get("text", "") for b in response["output"]["message"]["content"])
        self.logger.event("model_response", role=role, text=text,
                          request_id=response["ResponseMetadata"]["RequestId"],
                          usage=response.get("usage"), stop_reason=response["stopReason"])
        if response["stopReason"] == "max_tokens":
            raise ValueError("Model response was truncated; no changes applied.")
        if not text.strip(): raise ValueError("Model returned no analysis")
        return text
