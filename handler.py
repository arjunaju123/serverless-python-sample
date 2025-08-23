import logging
import os
import json
from typing import Any, Dict
import requests
from requests.exceptions import RequestException, Timeout
import boto3
from botocore.exceptions import BotoCoreError, ClientError

# Environment Constants
API_HOST = os.environ.get("API_HOST", "https://jsonplaceholder.typicode.com")

# Configure logging
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

# Boto3 Session (optimized for cold starts)
boto3_session = boto3.session.Session()
cloudwatch = boto3_session.client("cloudwatch")


def _get_correlation_id(event: Dict[str, Any]) -> str:
    """Retrieve or generate a correlation ID."""
    return (
        event.get("headers", {}).get("X-Correlation-Id")
        or event.get("requestContext", {}).get("requestId")
        or os.environ.get("AWS_LAMBDA_LOG_STREAM_NAME")
        or "unknown"
    )


def _emit_metric(name: str, value: float = 1.0, unit: str = "Count") -> None:
    """Emit CloudWatch custom metric for observability."""
    try:
        cloudwatch.put_metric_data(
            Namespace="ServerlessDemo",
            MetricData=[
                {
                    "MetricName": name,
                    "Value": value,
                    "Unit": unit,
                }
            ],
        )
    except (BotoCoreError, ClientError) as ex:
        logger.error(f"[METRICS] Failed to put metric: {ex}", exc_info=True)


def _sanitize_id(id_value: Any) -> int:
    """Validate and sanitize the incoming post ID."""
    try:
        post_id = int(id_value)
        if post_id < 1 or post_id > 100:
            raise ValueError("Post ID out of allowed range")
        return post_id
    except (ValueError, TypeError):
        raise ValueError("Invalid post ID")


def _response(status_code: int, body: Any, correlation_id: str) -> Dict[str, Any]:
    """Format Lambda proxy response with headers."""
    return {
        "statusCode": status_code,
        "body": json.dumps(body),
        "headers": {"Content-Type": "application/json", "X-Correlation-Id": correlation_id},
    }


def list_posts(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """Retrieve posts list."""
    correlation_id = _get_correlation_id(event)
    url = f"{API_HOST}/posts"
    logger.info(f"[{correlation_id}] Calling {url}")
    try:
        with requests.Session() as session:
            res = session.get(url, timeout=5)
            res.raise_for_status()
            _emit_metric("ListPostsSuccess")
            logger.debug(f"[{correlation_id}] Response: {res.text}")
            return _response(res.status_code, json.loads(res.text), correlation_id)
    except Timeout:
        logger.error(f"[{correlation_id}] Timeout when calling {url}", exc_info=True)
        _emit_metric("ListPostsTimeout")
        return _response(
            504, {"message": "Upstream timeout reaching posts API."}, correlation_id
        )
    except RequestException as ex:
        logger.error(f"[{correlation_id}] Request exception: {ex}", exc_info=True)
        _emit_metric("ListPostsError")
        return _response(
            502, {"message": f"Error reaching posts API: {str(ex)}"}, correlation_id
        )
    except Exception as ex:
        logger.error(f"[{correlation_id}] Unexpected exception: {ex}", exc_info=True)
        _emit_metric("ListPostsUnhandledException")
        return _response(
            500, {"message": "Internal server error."}, correlation_id
        )


def get_post(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """Retrieve post by ID."""
    correlation_id = _get_correlation_id(event)
    path_params = event.get("pathParameters", {})
    raw_id = path_params.get("id")
    try:
        post_id = _sanitize_id(raw_id)
        url = f"{API_HOST}/posts/{post_id}"
        logger.info(f"[{correlation_id}] Calling {url}")
        with requests.Session() as session:
            res = session.get(url, timeout=5)
            res.raise_for_status()
            _emit_metric("GetPostSuccess")
            logger.debug(f"[{correlation_id}] Response: {res.text}")
            return _response(res.status_code, json.loads(res.text), correlation_id)
    except ValueError as ex:
        logger.warning(f"[{correlation_id}] Input validation failed: {ex}")
        _emit_metric("GetPostInputValidationError")
        return _response(400, {"message": str(ex)}, correlation_id)
    except Timeout:
        logger.error(f"[{correlation_id}] Timeout when calling posts API", exc_info=True)
        _emit_metric("GetPostTimeout")
        return _response(
            504, {"message": "Upstream timeout reaching posts API."}, correlation_id
        )
    except RequestException as ex:
        logger.error(f"[{correlation_id}] Request exception: {ex}", exc_info=True)
        _emit_metric("GetPostError")
        return _response(
            502, {"message": f"Error reaching posts API: {str(ex)}"}, correlation_id
        )
    except Exception as ex:
        logger.error(f"[{correlation_id}] Unexpected exception: {ex}", exc_info=True)
        _emit_metric("GetPostUnhandledException")
        return _response(
            500, {"message": "Internal server error."}, correlation_id
        )