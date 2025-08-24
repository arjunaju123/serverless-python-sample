import logging
import requests
import os
import json
import boto3
from botocore.exceptions import BotoCoreError, ClientError
from typing import Any, Dict
from uuid import uuid4

# Initialize logging once for cold start performance
logger = logging.getLogger()
logger.setLevel(logging.DEBUG)
if not any(isinstance(handler, logging.StreamHandler) for handler in logger.handlers):
    handler = logging.StreamHandler()
    formatter = logging.Formatter(
        '[%(asctime)s] [%(levelname)s] [%(correlation_id)s] %(message)s'
    )
    handler.setFormatter(formatter)
    logger.addHandler(handler)

API_HOST = os.environ.get("API_HOST", "https://jsonplaceholder.typicode.com")
TIMEOUT = 5  # seconds, to avoid waiting too long on external HTTP requests

# Metrics/observability example: Using CloudWatch via boto3
cloudwatch = boto3.client("cloudwatch")

def get_correlation_id(event: Dict[str, Any]) -> str:
    # Use request id, tracing header, or generate a new one
    headers = event.get("headers", {})
    x_correlation_id = headers.get("X-Correlation-Id") or headers.get("x-correlation-id")
    if x_correlation_id:
        return x_correlation_id
    return str(uuid4())


def _validate_post_id(post_id: Any) -> int:
    if not isinstance(post_id, (str, int)):
        raise ValueError("post id must be a string or integer")
    try:
        id_int = int(post_id)
        if id_int < 1:
            raise ValueError("id must be a positive integer")
        return id_int
    except Exception:
        raise ValueError("post id must be a valid integer")


def send_metric(name: str, value: float = 1.0, correlation_id: str = "") -> None:
    try:
        cloudwatch.put_metric_data(
            Namespace="MyLambdaFunction",
            MetricData=[
                {
                    "MetricName": name,
                    "Value": value,
                    "Unit": "Count",
                    "Dimensions": [
                        {"Name": "CorrelationId", "Value": correlation_id}
                    ],
                }
            ],
        )
    except (BotoCoreError, ClientError):
        logger.error("Failed to send metrics to CloudWatch", extra={"correlation_id": correlation_id})


def _safe_log(level: int, msg: str, correlation_id: str = "") -> None:
    logger.log(level, msg, extra={"correlation_id": correlation_id})


def _make_response(status_code: int, body: Any, correlation_id: str = "") -> Dict[str, Any]:
    return {
        "statusCode": status_code,
        "headers": {"Content-Type": "application/json", "X-Correlation-Id": correlation_id},
        "body": json.dumps(body) if not isinstance(body, str) else body,
    }


def list_posts(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    correlation_id = get_correlation_id(event)
    _safe_log(logging.DEBUG, f"List Posts called. CorrelationId: {correlation_id}", correlation_id)
    send_metric("ListPostsInvocation", correlation_id=correlation_id)

    url = f"{API_HOST}/posts"
    try:
        _safe_log(logging.DEBUG, f"Requesting {url}", correlation_id)
        with requests.Session() as session:
            res = session.get(url, timeout=TIMEOUT)

        send_metric("ListPostsSuccess", correlation_id=correlation_id)
        _safe_log(logging.INFO, f"List posts fetched, status: {res.status_code}", correlation_id)
        return _make_response(res.status_code, res.json(), correlation_id)

    except requests.RequestException as e:
        send_metric("ListPostsFailure", correlation_id=correlation_id)
        _safe_log(logging.ERROR, f"List posts request failed: {e}", correlation_id)
        return _make_response(502, {"error": "External service error"}, correlation_id)

    except Exception as e:
        send_metric("ListPostsUnhandledError", correlation_id=correlation_id)
        _safe_log(logging.ERROR, f"Unhandled error: {e}", correlation_id)
        return _make_response(500, {"error": "Internal server error"}, correlation_id)


def get_post(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    correlation_id = get_correlation_id(event)
    _safe_log(logging.DEBUG, f"Get Post called. CorrelationId: {correlation_id}", correlation_id)
    send_metric("GetPostInvocation", correlation_id=correlation_id)

    try:
        path_params = event.get("pathParameters") or {}
        post_id = path_params.get("id")
        id_int = _validate_post_id(post_id)
    except Exception as e:
        send_metric("GetPostInputValidationError", correlation_id=correlation_id)
        _safe_log(logging.WARNING, f"Invalid post id: {e}", correlation_id)
        return _make_response(400, {"error": "Invalid post id"}, correlation_id)

    url = f"{API_HOST}/posts/{id_int}"
    try:
        _safe_log(logging.DEBUG, f"Requesting {url}", correlation_id)
        with requests.Session() as session:
            res = session.get(url, timeout=TIMEOUT)

        if res.status_code == 404:
            send_metric("GetPostNotFound", correlation_id=correlation_id)
            return _make_response(404, {"error": "Post not found"}, correlation_id)

        send_metric("GetPostSuccess", correlation_id=correlation_id)
        _safe_log(logging.INFO, f"Post {id_int} fetched, status: {res.status_code}", correlation_id)
        return _make_response(res.status_code, res.json(), correlation_id)

    except requests.RequestException as e:
        send_metric("GetPostFailure", correlation_id=correlation_id)
        _safe_log(logging.ERROR, f"Get post request failed: {e}", correlation_id)
        return _make_response(502, {"error": "External service error"}, correlation_id)

    except Exception as e:
        send_metric("GetPostUnhandledError", correlation_id=correlation_id)
        _safe_log(logging.ERROR, f"Unhandled error: {e}", correlation_id)
        return _make_response(500, {"error": "Internal server error"}, correlation_id)