import logging
import os
import uuid
import json
from typing import Any, Dict
import boto3
import requests
from requests.exceptions import RequestException, Timeout
from aws_lambda_powertools import Metrics, Tracer
from aws_lambda_powertools.logging import Logger

API_HOST = os.environ.get('API_HOST', 'https://jsonplaceholder.typicode.com')
REQUEST_TIMEOUT = float(os.environ.get('REQUEST_TIMEOUT', '3.0'))

metrics = Metrics()
tracer = Tracer()
logger = Logger()

session = requests.Session()

def _get_correlation_id(event: Dict[str, Any]) -> str:
    # Try AWS X-Ray ID or else generate UUID
    return (
        event.get('headers', {}).get('X-Correlation-Id')
        or event.get('requestContext', {}).get('requestId')
        or str(uuid.uuid4())
    )

def _sanitize_post_id(post_id: Any) -> int:
    if isinstance(post_id, int):
        return post_id
    if isinstance(post_id, str) and post_id.isdigit():
        return int(post_id)
    raise ValueError("Post ID must be a positive integer")

def _response(status_code: int, body: Any, correlation_id: str = None) -> Dict[str, Any]:
    resp = {
        "statusCode": status_code,
        "body": json.dumps(body),
        "headers": {"Content-Type": "application/json"}
    }
    if correlation_id:
        resp["headers"]["X-Correlation-Id"] = correlation_id
    return resp

@tracer.capture_lambda_handler
@metrics.log_metrics
def list_posts(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    correlation_id = _get_correlation_id(event)
    logger.append_keys(correlation_id=correlation_id)
    url = f"{API_HOST}/posts"
    logger.info(f"Calling {url}")
    metrics.add_metric(name="ListPostsInvoked", unit="Count", value=1)

    try:
        res = session.get(url, timeout=REQUEST_TIMEOUT)
        res.raise_for_status()
        logger.info("Successfully retrieved posts", extra={"status_code": res.status_code})
        metrics.add_metric(name="ListPostsSuccess", unit="Count", value=1)
        return _response(res.status_code, json.loads(res.text), correlation_id)
    except RequestException as e:
        logger.error("Failed retrieving posts", extra={"error": str(e)})
        metrics.add_metric(name="ListPostsError", unit="Count", value=1)
        return _response(502, {"error": "Failed retrieving posts"}, correlation_id)
    except Exception as exc:
        logger.exception("Unhandled error during list_posts")
        metrics.add_metric(name="ListPostsError", unit="Count", value=1)
        return _response(500, {"error": "Internal server error"}, correlation_id)

@tracer.capture_lambda_handler
@metrics.log_metrics
def get_post(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    correlation_id = _get_correlation_id(event)
    logger.append_keys(correlation_id=correlation_id)

    path_params = event.get('pathParameters') or {}
    post_id_raw = path_params.get('id')

    try:
        post_id = _sanitize_post_id(post_id_raw)
    except ValueError as ve:
        logger.warning(f"Invalid post id: {post_id_raw}", extra={"error": str(ve)})
        metrics.add_metric(name="GetPostInvalidInput", unit="Count", value=1)
        return _response(400, {"error": "Invalid post id"}, correlation_id)

    url = f"{API_HOST}/posts/{post_id}"
    logger.info(f"Calling {url}")
    metrics.add_metric(name="GetPostInvoked", unit="Count", value=1)

    try:
        res = session.get(url, timeout=REQUEST_TIMEOUT)
        res.raise_for_status()
        logger.info("Successfully retrieved post", extra={"status_code": res.status_code, "post_id": post_id})
        metrics.add_metric(name="GetPostSuccess", unit="Count", value=1)
        return _response(res.status_code, json.loads(res.text), correlation_id)
    except requests.HTTPError as http_err:
        status = res.status_code if 'res' in locals() and hasattr(res, 'status_code') else 502
        logger.error("HTTP error retrieving post", extra={"error": str(http_err), "status_code": status})
        metrics.add_metric(name="GetPostError", unit="Count", value=1)
        error_body = {"error": f"Post not found ({status})"} if status == 404 else {"error": "Failed retrieving post"}
        return _response(status, error_body, correlation_id)
    except Timeout:
        logger.error("Timeout retrieving post", extra={"post_id": post_id})
        metrics.add_metric(name="GetPostTimeout", unit="Count", value=1)
        return _response(504, {"error": "Timeout retrieving post"}, correlation_id)
    except RequestException as e:
        logger.error("Failed retrieving post", extra={"error": str(e)})
        metrics.add_metric(name="GetPostError", unit="Count", value=1)
        return _response(502, {"error": "Failed retrieving post"}, correlation_id)
    except Exception as exc:
        logger.exception("Unhandled error during get_post")
        metrics.add_metric(name="GetPostError", unit="Count", value=1)
        return _response(500, {"error": "Internal server error"}, correlation_id)