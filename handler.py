import logging
import os
from typing import Any, Dict
import json
import re
import requests
import boto3
from botocore.exceptions import BotoCoreError, ClientError
from aws_lambda_powertools import Logger, Metrics, Tracer
from aws_lambda_powertools.metrics import MetricUnit

API_HOST = 'https://jsonplaceholder.typicode.com'
POST_ID_PATTERN = re.compile(r'^\d+$')

# Powertools for structured logging, metrics, and tracing
logger = Logger(service="postsService")
metrics = Metrics(namespace="PostsService")
tracer = Tracer(service="postsService")

session = requests.Session()  # Optimize cold start performance

def _get_correlation_id(event: Dict[str, Any]) -> str:
    headers = event.get('headers') or {}
    return headers.get('X-Correlation-Id', headers.get('x-correlation-id')) or os.getenv('AWS_REQUEST_ID', 'N/A')

def _sanitize_post_id(post_id: Any) -> int:
    if isinstance(post_id, int) and post_id >= 0:
        return post_id
    elif isinstance(post_id, str) and POST_ID_PATTERN.match(post_id):
        return int(post_id)
    else:
        raise ValueError("Invalid post id format.")

def _make_response(status_code: int, body: Any) -> Dict[str, Any]:
    return {
        'statusCode': status_code,
        'body': json.dumps(body),
        'headers': {'Content-Type': 'application/json'}
    }

@tracer.capture_lambda_handler
@metrics.log_metrics
@logger.inject_lambda_context
def list_posts(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    correlation_id = _get_correlation_id(event)
    url = f"{API_HOST}/posts"
    logger.append_keys(correlation_id=correlation_id, function_name="list_posts")
    metrics.add_metric(name="ListPostsInvocations", unit=MetricUnit.Count, value=1)

    try:
        logger.debug(f"Calling {url}", extra={"correlation_id": correlation_id})
        response = session.get(url, timeout=5)
        response.raise_for_status()
        metrics.add_metric(name="ListPostsSuccess", unit=MetricUnit.Count, value=1)
        return _make_response(response.status_code, response.json())
    except requests.Timeout:
        logger.error(f"Timeout occurred calling {url}", extra={"correlation_id": correlation_id})
        metrics.add_metric(name="ListPostsTimeout", unit=MetricUnit.Count, value=1)
        return _make_response(504, {"error": "Upstream API timeout."})
    except requests.RequestException as exc:
        logger.exception(f"Error calling {url}: {str(exc)}", extra={"correlation_id": correlation_id})
        metrics.add_metric(name="ListPostsError", unit=MetricUnit.Count, value=1)
        return _make_response(502, {"error": "Failed to fetch posts."})
    except Exception as exc:
        logger.exception(f"Unexpected error: {str(exc)}", extra={"correlation_id": correlation_id})
        metrics.add_metric(name="ListPostsException", unit=MetricUnit.Count, value=1)
        return _make_response(500, {"error": "Internal server error."})

@tracer.capture_lambda_handler
@metrics.log_metrics
@logger.inject_lambda_context
def get_post(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    correlation_id = _get_correlation_id(event)
    logger.append_keys(correlation_id=correlation_id, function_name="get_post")
    metrics.add_metric(name="GetPostInvocations", unit=MetricUnit.Count, value=1)

    try:
        path_params = event.get('pathParameters') or {}
        post_id_raw = path_params.get('id')
        post_id = _sanitize_post_id(post_id_raw)
        url = f"{API_HOST}/posts/{post_id}"
        logger.debug(f"Calling {url}", extra={"correlation_id": correlation_id})

        response = session.get(url, timeout=5)
        response.raise_for_status()
        metrics.add_metric(name="GetPostSuccess", unit=MetricUnit.Count, value=1)

        return _make_response(response.status_code, response.json())
    except ValueError as exc:
        logger.warning(f"Input validation failed: {str(exc)}", extra={"correlation_id": correlation_id})
        metrics.add_metric(name="GetPostValidationError", unit=MetricUnit.Count, value=1)
        return _make_response(400, {"error": "Invalid post id."})
    except requests.Timeout:
        logger.error(f"Timeout occurred calling post API", extra={"correlation_id": correlation_id})
        metrics.add_metric(name="GetPostTimeout", unit=MetricUnit.Count, value=1)
        return _make_response(504, {"error": "Upstream API timeout."})
    except requests.RequestException as exc:
        logger.exception(f"Error fetching post: {str(exc)}", extra={"correlation_id": correlation_id})
        metrics.add_metric(name="GetPostError", unit=MetricUnit.Count, value=1)
        return _make_response(502, {"error": "Failed to fetch post."})
    except Exception as exc:
        logger.exception(f"Unexpected error: {str(exc)}", extra={"correlation_id": correlation_id})
        metrics.add_metric(name="GetPostException", unit=MetricUnit.Count, value=1)
        return _make_response(500, {"error": "Internal server error."})

# Demo: Using boto3 to show AWS SDK error handling and lambda best practice (optional - can be referenced as utility)
def get_ssm_parameter(name: str) -> str:
    client = boto3.client('ssm')
    try:
        response = client.get_parameter(Name=name, WithDecryption=True)
        return response['Parameter']['Value']
    except ClientError as exc:
        logger.error(f"SSM ClientError for: {name} - {exc}")
        raise
    except BotoCoreError as exc:
        logger.error(f"SSM BotoCoreError for: {name} - {exc}")
        raise