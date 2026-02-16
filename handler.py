import logging
import os
import re
from typing import Any, Dict

import boto3
import requests

from aws_lambda_powertools import Logger, Tracer, Metrics
from aws_lambda_powertools.metrics import MetricUnit
from aws_lambda_powertools.logging import correlation_paths

API_HOST: str = os.environ.get('API_HOST', 'https://jsonplaceholder.typicode.com')
POST_ID_PATTERN = re.compile(r'^\d+$')

logger = Logger()
tracer = Tracer()
metrics = Metrics()

session = requests.Session()

def _extract_correlation_id(event: Dict[str, Any]) -> str:
    return (
        event.get('headers', {}).get('X-Correlation-Id') or
        event.get('requestContext', {}).get('requestId', 'unknown-correlation-id')
    )

def _sanitize_post_id(post_id: Any) -> str:
    post_id_str = str(post_id)
    if not POST_ID_PATTERN.match(post_id_str):
        raise ValueError("Invalid post_id")
    return post_id_str

@tracer.capture_lambda_handler
@metrics.log_metrics
@logger.inject_lambda_context(correlation_id_path=correlation_paths.API_GATEWAY_REST)
def list_posts(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    correlation_id = _extract_correlation_id(event)
    url = f"{API_HOST}/posts"
    logger.append_keys(endpoint=url, correlation_id=correlation_id)
    try:
        logger.debug(f"Calling {url} [correlation_id={correlation_id}]")
        response = session.get(url, timeout=3)
        response.raise_for_status()
        metrics.add_metric(name="ListPostsSuccess", unit=MetricUnit.Count, value=1)
        return {
            "statusCode": response.status_code,
            "headers": {
                "Content-Type": response.headers.get("Content-Type", "application/json"),
                "X-Correlation-Id": correlation_id
            },
            "body": response.text
        }
    except requests.exceptions.RequestException as exc:
        logger.error(f"Error fetching posts: {exc}", exc_info=True)
        metrics.add_metric(name="ListPostsError", unit=MetricUnit.Count, value=1)
        return {
            "statusCode": 502,
            "headers": {"X-Correlation-Id": correlation_id},
            "body": '{"error": "Failed to retrieve posts"}'
        }

@tracer.capture_lambda_handler
@metrics.log_metrics
@logger.inject_lambda_context(correlation_id_path=correlation_paths.API_GATEWAY_REST)
def get_post(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    correlation_id = _extract_correlation_id(event)
    post_id = None
    try:
        path_params = event.get("pathParameters") or {}
        post_id = _sanitize_post_id(path_params.get("id"))
    except Exception as exc:
        logger.error(f"Input validation failed: {exc}", exc_info=True)
        metrics.add_metric(name="GetPostInputError", unit=MetricUnit.Count, value=1)
        return {
            "statusCode": 400,
            "headers": {"X-Correlation-Id": correlation_id},
            "body": '{"error": "Invalid post id provided"}'
        }
    url = f"{API_HOST}/posts/{post_id}"
    logger.append_keys(endpoint=url, correlation_id=correlation_id, post_id=post_id)
    try:
        logger.debug(f"Calling {url} [correlation_id={correlation_id}, post_id={post_id}]")
        response = session.get(url, timeout=3)
        response.raise_for_status()
        metrics.add_metric(name="GetPostSuccess", unit=MetricUnit.Count, value=1)
        return {
            "statusCode": response.status_code,
            "headers": {
                "Content-Type": response.headers.get("Content-Type", "application/json"),
                "X-Correlation-Id": correlation_id
            },
            "body": response.text
        }
    except requests.exceptions.HTTPError as exc:
        logger.error(f"HTTP error fetching post ID {post_id}: {exc}", exc_info=True)
        metrics.add_metric(name="GetPostHttpError", unit=MetricUnit.Count, value=1)
        code = getattr(exc.response, "status_code", 502)
        error_body = exc.response.text if hasattr(exc, "response") else '{"error": "Failed to retrieve post"}'
        return {
            "statusCode": code,
            "headers": {"X-Correlation-Id": correlation_id},
            "body": error_body
        }
    except requests.exceptions.RequestException as exc:
        logger.error(f"Error fetching post: {exc}", exc_info=True)
        metrics.add_metric(name="GetPostError", unit=MetricUnit.Count, value=1)
        return {
            "statusCode": 502,
            "headers": {"X-Correlation-Id": correlation_id},
            "body": '{"error": "Failed to retrieve post"}'
        }