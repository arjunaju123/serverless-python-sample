import logging
import os
from typing import Any, Dict
import requests
import boto3
from botocore.exceptions import BotoCoreError, ClientError
import json
import re
import uuid
from aws_lambda_powertools import Logger, Metrics, Tracer

API_HOST = os.environ.get('API_HOST', 'https://jsonplaceholder.typicode.com')
HTTP_TIMEOUT = 5  # seconds

logger = Logger(service="PostsService")
metrics = Metrics(namespace="PostsService")
tracer = Tracer(service="PostsService")

def _get_correlation_id(event: Dict[str, Any]) -> str:
    return (
        event.get("headers", {}).get("X-Correlation-Id")
        or event.get("requestContext", {}).get("requestId")
        or str(uuid.uuid4())
    )

def _sanitize_post_id(post_id: Any) -> int:
    if not isinstance(post_id, (str, int)):
        raise ValueError("Post ID must be string or integer.")
    post_id_str = str(post_id)
    if not re.match(r"^\d+$", post_id_str):
        raise ValueError(f"Invalid post id: {post_id}")
    return int(post_id_str)

def _make_http_request(url: str, correlation_id: str) -> requests.Response:
    headers = {"X-Correlation-Id": correlation_id}
    try:
        response = requests.get(url, headers=headers, timeout=HTTP_TIMEOUT)
        response.raise_for_status()
        return response
    except requests.RequestException as err:
        logger.error(
            f"HTTP request failed for {url}",
            extra={
                "correlation_id": correlation_id,
                "error": str(err),
            },
        )
        raise

@tracer.capture_method
def list_posts(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    correlation_id = _get_correlation_id(event)
    logger.append_keys(correlation_id=correlation_id)
    metrics.add_metric(name="ListPostsInvoked", unit="Count", value=1)

    url = f"{API_HOST}/posts"
    logger.debug(f"Calling {url}")

    try:
        response = _make_http_request(url, correlation_id)
        return {
            "statusCode": response.status_code,
            "headers": {"Content-Type": "application/json", "X-Correlation-Id": correlation_id},
            "body": response.text,
        }
    except Exception as e:
        logger.exception("Failed to list posts", extra={"correlation_id": correlation_id})
        return {
            "statusCode": 500,
            "headers": {"Content-Type": "application/json", "X-Correlation-Id": correlation_id},
            "body": json.dumps({"error": "Internal Server Error"}),
        }

@tracer.capture_method
def get_post(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    correlation_id = _get_correlation_id(event)
    logger.append_keys(correlation_id=correlation_id)
    metrics.add_metric(name="GetPostInvoked", unit="Count", value=1)

    try:
        path_params = event.get("pathParameters") or {}
        post_id = _sanitize_post_id(path_params.get("id"))
        url = f"{API_HOST}/posts/{post_id}"
        logger.debug(f"Calling {url}")

        response = _make_http_request(url, correlation_id)
        return {
            "statusCode": response.status_code,
            "headers": {"Content-Type": "application/json", "X-Correlation-Id": correlation_id},
            "body": response.text,
        }
    except ValueError as ve:
        logger.warning("Input validation error", extra={"correlation_id": correlation_id, "error": str(ve)})
        return {
            "statusCode": 400,
            "headers": {"Content-Type": "application/json", "X-Correlation-Id": correlation_id},
            "body": json.dumps({"error": "Invalid ID format"}),
        }
    except Exception as e:
        logger.exception("Failed to get post", extra={"correlation_id": correlation_id})
        return {
            "statusCode": 500,
            "headers": {"Content-Type": "application/json", "X-Correlation-Id": correlation_id},
            "body": json.dumps({"error": "Internal Server Error"}),
        }