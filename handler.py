import logging
import os
from typing import Any, Dict
import requests
from requests.exceptions import RequestException, Timeout
import boto3
from botocore.exceptions import BotoCoreError, ClientError
import json
import uuid

API_HOST = os.environ.get("API_HOST", "https://jsonplaceholder.typicode.com")

# Performance: single session reused
session = requests.Session()

logger = logging.getLogger("lambda_handler")
logger.setLevel(logging.INFO)

# AWS metrics client
cloudwatch = boto3.client("cloudwatch")

def _get_correlation_id(event: Dict[str, Any]) -> str:
    # Try to extract correlation id from headers, else generate one
    headers = event.get("headers", {}) if isinstance(event, dict) else {}
    correlation_id = headers.get("X-Correlation-Id") or str(uuid.uuid4())
    return correlation_id

def _send_metric(metric_name: str, value: float, correlation_id: str) -> None:
    try:
        cloudwatch.put_metric_data(
            Namespace="LambdaJsonPlaceholder",
            MetricData=[
                {
                    "MetricName": metric_name,
                    "Dimensions": [{"Name": "CorrelationId", "Value": correlation_id}],
                    "Value": value,
                    "Unit": "Count",
                }
            ],
        )
    except (BotoCoreError, ClientError) as e:
        logger.warning(f"Failed to send metric {metric_name}: {e}")

def _validate_post_id(post_id: Any) -> int:
    try:
        val = int(post_id)
        if val < 1 or val > 100:  # Limit to expected valid range for jsonplaceholder
            raise ValueError("id out of range")
        return val
    except Exception:
        raise ValueError("Invalid 'id' parameter")

def list_posts(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    correlation_id = _get_correlation_id(event)
    logger.info(
        f"[{correlation_id}] list_posts request started",
        extra={"correlation_id": correlation_id, "function": "list_posts"},
    )
    url = f"{API_HOST}/posts"

    try:
        logger.debug(f"[{correlation_id}] Calling {url}", extra={"correlation_id": correlation_id})
        res = session.get(url, timeout=5)
        res.raise_for_status()
        body = res.json()
        _send_metric("ListPostsSuccess", 1, correlation_id)
        return {
            "statusCode": 200,
            "body": json.dumps(body),
            "headers": {"Content-Type": "application/json", "X-Correlation-Id": correlation_id},
        }
    except Timeout:
        logger.error(f"[{correlation_id}] Timeout when calling {url}", extra={"correlation_id": correlation_id})
        _send_metric("ListPostsTimeout", 1, correlation_id)
        return {
            "statusCode": 504,
            "body": json.dumps({"error": "Timeout fetching posts"}),
            "headers": {"Content-Type": "application/json", "X-Correlation-Id": correlation_id},
        }
    except RequestException as e:
        logger.error(f"[{correlation_id}] Error fetching posts: {e}", extra={"correlation_id": correlation_id})
        _send_metric("ListPostsError", 1, correlation_id)
        return {
            "statusCode": 502,
            "body": json.dumps({"error": str(e)}),
            "headers": {"Content-Type": "application/json", "X-Correlation-Id": correlation_id},
        }
    except Exception as e:
        logger.exception(f"[{correlation_id}] Unexpected error in list_posts", extra={"correlation_id": correlation_id})
        _send_metric("ListPostsException", 1, correlation_id)
        return {
            "statusCode": 500,
            "body": json.dumps({"error": "Internal server error"}),
            "headers": {"Content-Type": "application/json", "X-Correlation-Id": correlation_id},
        }

def get_post(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    correlation_id = _get_correlation_id(event)
    logger.info(
        f"[{correlation_id}] get_post request started",
        extra={"correlation_id": correlation_id, "function": "get_post"},
    )
    try:
        path_params = event.get("pathParameters", {}) if isinstance(event, dict) else {}
        if "id" not in path_params:
            raise ValueError("'id' path parameter missing")
        post_id = _validate_post_id(path_params["id"])
    except ValueError as e:
        logger.warning(f"[{correlation_id}] Input validation failed: {e}", extra={"correlation_id": correlation_id})
        _send_metric("GetPostInvalidId", 1, correlation_id)
        return {
            "statusCode": 400,
            "body": json.dumps({"error": str(e)}),
            "headers": {"Content-Type": "application/json", "X-Correlation-Id": correlation_id},
        }

    url = f"{API_HOST}/posts/{post_id}"

    try:
        logger.debug(f"[{correlation_id}] Calling {url}", extra={"correlation_id": correlation_id})
        res = session.get(url, timeout=5)
        res.raise_for_status()
        body = res.json()
        _send_metric("GetPostSuccess", 1, correlation_id)
        return {
            "statusCode": 200,
            "body": json.dumps(body),
            "headers": {"Content-Type": "application/json", "X-Correlation-Id": correlation_id},
        }
    except Timeout:
        logger.error(f"[{correlation_id}] Timeout when calling {url}", extra={"correlation_id": correlation_id})
        _send_metric("GetPostTimeout", 1, correlation_id)
        return {
            "statusCode": 504,
            "body": json.dumps({"error": "Timeout fetching post"}),
            "headers": {"Content-Type": "application/json", "X-Correlation-Id": correlation_id},
        }
    except RequestException as e:
        logger.error(f"[{correlation_id}] Error fetching post: {e}", extra={"correlation_id": correlation_id})
        _send_metric("GetPostError", 1, correlation_id)
        return {
            "statusCode": 502,
            "body": json.dumps({"error": str(e)}),
            "headers": {"Content-Type": "application/json", "X-Correlation-Id": correlation_id},
        }
    except Exception as e:
        logger.exception(f"[{correlation_id}] Unexpected error in get_post", extra={"correlation_id": correlation_id})
        _send_metric("GetPostException", 1, correlation_id)
        return {
            "statusCode": 500,
            "body": json.dumps({"error": "Internal server error"}),
            "headers": {"Content-Type": "application/json", "X-Correlation-Id": correlation_id},
        }