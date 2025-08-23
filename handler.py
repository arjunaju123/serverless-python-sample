import logging
import os
from typing import Any, Dict
import requests
from requests.exceptions import RequestException, Timeout
import boto3
from botocore.exceptions import BotoCoreError, ClientError
import json
import uuid

# Performance: module-level logging config
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

API_HOST = os.getenv('API_HOST', 'https://jsonplaceholder.typicode.com')
REQUEST_TIMEOUT = 5  # seconds


def get_correlation_id(event: Dict[str, Any]) -> str:
    # Try extracting X-Correlation-Id from headers; if missing, generate a UUID
    headers = event.get('headers', {})
    correlation_id = headers.get('X-Correlation-Id')
    if correlation_id:
        return correlation_id
    return str(uuid.uuid4())


def log_event(message: str, correlation_id: str, extra: Dict[str, Any] = None, level=logging.INFO):
    extra_fields = {'correlation_id': correlation_id}
    if extra:
        extra_fields.update(extra)
    logger.log(level, message, extra=extra_fields)


def validate_id_path_param(event: Dict[str, Any]) -> int:
    try:
        id_str = str(event.get('pathParameters', {}).get('id', '')).strip()
        if not id_str.isdigit():
            raise ValueError('id must be integer')
        post_id = int(id_str)
        if not (1 <= post_id <= 100):
            raise ValueError('id out of range')
        return post_id
    except Exception:
        raise ValueError('Invalid path parameter: id')


def metrics_put(metric_name: str, value: float, correlation_id: str):
    try:
        cloudwatch = boto3.client('cloudwatch')
        cloudwatch.put_metric_data(
            Namespace='LambdaDemo',
            MetricData=[{
                'MetricName': metric_name,
                'Value': value,
                'Unit': 'Count',
                'Dimensions': [{'Name': 'CorrelationId', 'Value': correlation_id}]
            }]
        )
    except (BotoCoreError, ClientError) as e:
        logger.warning(f"Failed to put metric: {metric_name} ({e})", extra={'correlation_id': correlation_id})


def lambda_handler_list_posts(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    correlation_id = get_correlation_id(event)
    url = f"{API_HOST}/posts"
    log_event(f"Calling {url}", correlation_id, level=logging.INFO)

    try:
        response = requests.get(url, timeout=REQUEST_TIMEOUT)
        response.raise_for_status()
        metrics_put('ListPostsSuccess', 1, correlation_id)
        return {
            "statusCode": response.status_code,
            "body": response.text,
            "headers": {"X-Correlation-Id": correlation_id}
        }
    except Timeout:
        log_event(f"Timeout calling {url}", correlation_id, level=logging.ERROR)
        metrics_put('ListPostsTimeout', 1, correlation_id)
        return {
            "statusCode": 504,
            "body": json.dumps({"error": "Upstream request timeout"}),
            "headers": {"X-Correlation-Id": correlation_id}
        }
    except RequestException as e:
        log_event(f"HTTP error calling {url}: {e}", correlation_id, level=logging.ERROR)
        metrics_put('ListPostsError', 1, correlation_id)
        return {
            "statusCode": 502,
            "body": json.dumps({"error": "Upstream error"}),
            "headers": {"X-Correlation-Id": correlation_id}
        }
    except Exception as e:
        log_event(f"Unhandled error: {e}", correlation_id, level=logging.CRITICAL)
        metrics_put('ListPostsUnhandledError', 1, correlation_id)
        return {
            "statusCode": 500,
            "body": json.dumps({"error": "Internal server error"}),
            "headers": {"X-Correlation-Id": correlation_id}
        }


def lambda_handler_get_post(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    correlation_id = get_correlation_id(event)
    try:
        post_id = validate_id_path_param(event)
    except ValueError as e:
        log_event(f"Input validation failed: {e}", correlation_id, level=logging.WARNING)
        metrics_put('GetPostValidationError', 1, correlation_id)
        return {
            "statusCode": 400,
            "body": json.dumps({"error": str(e)}),
            "headers": {"X-Correlation-Id": correlation_id}
        }

    url = f"{API_HOST}/posts/{post_id}"
    log_event(f"Calling {url}", correlation_id, extra={'post_id': post_id}, level=logging.INFO)

    try:
        response = requests.get(url, timeout=REQUEST_TIMEOUT)
        response.raise_for_status()
        metrics_put('GetPostSuccess', 1, correlation_id)
        return {
            "statusCode": response.status_code,
            "body": response.text,
            "headers": {"X-Correlation-Id": correlation_id}
        }
    except Timeout:
        log_event(f"Timeout calling {url}", correlation_id, extra={'post_id': post_id}, level=logging.ERROR)
        metrics_put('GetPostTimeout', 1, correlation_id)
        return {
            "statusCode": 504,
            "body": json.dumps({"error": "Upstream request timeout"}),
            "headers": {"X-Correlation-Id": correlation_id}
        }
    except RequestException as e:
        log_event(f"HTTP error calling {url}: {e}", correlation_id, extra={'post_id': post_id}, level=logging.ERROR)
        metrics_put('GetPostError', 1, correlation_id)
        return {
            "statusCode": 502,
            "body": json.dumps({"error": "Upstream error"}),
            "headers": {"X-Correlation-Id": correlation_id}
        }
    except Exception as e:
        log_event(f"Unhandled error: {e}", correlation_id, extra={'post_id': post_id}, level=logging.CRITICAL)
        metrics_put('GetPostUnhandledError', 1, correlation_id)
        return {
            "statusCode": 500,
            "body": json.dumps({"error": "Internal server error"}),
            "headers": {"X-Correlation-Id": correlation_id}
        }

# For serverless.yml, use these Lambda handler names:
# handler.lambda_handler_list_posts
# handler.lambda_handler_get_post