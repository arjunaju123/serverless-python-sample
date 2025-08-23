import logging
import os
import requests
from requests.exceptions import RequestException
from typing import Any, Dict
import boto3
from botocore.exceptions import BotoCoreError, ClientError
import json
import uuid

# Global logger config (cold start optimization)
logger = logging.getLogger("lambda_handler")
logger.setLevel(logging.INFO)
if not logger.handlers:
    handler = logging.StreamHandler()
    formatter = logging.Formatter(
        '%(asctime)s %(levelname)s %(correlation_id)s %(message)s'
    )
    handler.setFormatter(formatter)
    logger.addHandler(handler)

API_HOST = os.environ.get('API_HOST', 'https://jsonplaceholder.typicode.com')
TIMEOUT = 3  # seconds

# Metrics reporting (ex: CloudWatch)
cloudwatch = boto3.client('cloudwatch')


def log_with_correlation(level: str, message: str, correlation_id: str):
    extra = {'correlation_id': correlation_id}
    getattr(logger, level)(message, extra=extra)


def extract_correlation_id(event: Dict[str, Any]) -> str:
    headers = event.get("headers") or {}
    corr_id = headers.get("X-Correlation-Id")
    if not corr_id:
        corr_id = str(uuid.uuid4())
    return corr_id


def validate_post_id(post_id: Any) -> int:
    try:
        post_id_int = int(post_id)
    except (TypeError, ValueError):
        raise ValueError('Post ID must be an integer')
    if not (1 <= post_id_int <= 100):
        raise ValueError('Post ID must be between 1 and 100')
    return post_id_int


def send_metric(correlation_id: str, endpoint: str, success: bool):
    try:
        cloudwatch.put_metric_data(
            Namespace='Lambda/PostService',
            MetricData=[
                {
                    'MetricName': f'{endpoint}Success',
                    'Dimensions': [
                        {'Name': 'CorrelationId', 'Value': correlation_id}
                    ],
                    'Value': 1 if success else 0,
                    'Unit': 'Count'
                }
            ]
        )
    except (BotoCoreError, ClientError) as e:
        logger.warning(f'Failed to send metrics: {e}', extra={'correlation_id': correlation_id})


def make_request(url: str, correlation_id: str) -> requests.Response:
    try:
        response = requests.get(url, timeout=TIMEOUT)
        response.raise_for_status()
        log_with_correlation('info', f"GET {url} {response.status_code}", correlation_id)
        return response
    except RequestException as exc:
        log_with_correlation('error', f"HTTP request failed: {exc}", correlation_id)
        raise


def lambda_handler_list_posts(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """Lambda handler to retrieve posts list."""
    correlation_id = extract_correlation_id(event)
    url = f"{API_HOST}/posts"
    try:
        response = make_request(url, correlation_id)
        send_metric(correlation_id, 'ListPosts', True)
        return {
            "statusCode": response.status_code,
            "headers": {"Content-Type": "application/json", "X-Correlation-Id": correlation_id},
            "body": response.text
        }
    except Exception as exc:
        send_metric(correlation_id, 'ListPosts', False)
        log_with_correlation('error', f"Unhandled exception: {exc}", correlation_id)
        return {
            "statusCode": 500,
            "headers": {"Content-Type": "application/json", "X-Correlation-Id": correlation_id},
            "body": json.dumps({"error": str(exc), "correlation_id": correlation_id})
        }


def lambda_handler_get_post(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """Lambda handler to retrieve post by id."""
    correlation_id = extract_correlation_id(event)
    path_params = event.get('pathParameters') or {}

    post_id = path_params.get('id')
    try:
        valid_post_id = validate_post_id(post_id)
        url = f"{API_HOST}/posts/{valid_post_id}"
        response = make_request(url, correlation_id)
        send_metric(correlation_id, 'GetPost', True)
        return {
            "statusCode": response.status_code,
            "headers": {"Content-Type": "application/json", "X-Correlation-Id": correlation_id},
            "body": response.text
        }
    except ValueError as ve:
        send_metric(correlation_id, 'GetPost', False)
        log_with_correlation('warning', f"Validation error: {ve}", correlation_id)
        return {
            "statusCode": 400,
            "headers": {"Content-Type": "application/json", "X-Correlation-Id": correlation_id},
            "body": json.dumps({"error": str(ve), "correlation_id": correlation_id})
        }
    except Exception as exc:
        send_metric(correlation_id, 'GetPost', False)
        log_with_correlation('error', f"Unhandled exception: {exc}", correlation_id)
        return {
            "statusCode": 500,
            "headers": {"Content-Type": "application/json", "X-Correlation-Id": correlation_id},
            "body": json.dumps({"error": str(exc), "correlation_id": correlation_id})
        }

# Aliases for Serverless Framework v3 compatibility
list_posts = lambda_handler_list_posts
get_post = lambda_handler_get_post