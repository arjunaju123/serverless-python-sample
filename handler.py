import logging
import os
import boto3
import requests
from typing import Any, Dict
from requests import Response, RequestException

# Performance optimization: Module-level logger (singleton)
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

API_HOST = os.environ.get('API_HOST', 'https://jsonplaceholder.typicode.com')
TIMEOUT = 5  # seconds

# Core observability integration
try:
    import aws_xray_sdk.core as xray
    xray.patch_all()
except ImportError:
    pass  # AWS X-Ray not available locally

# Boto3 client example for latest patterns (used for custom metric emitting)
cloudwatch = boto3.client('cloudwatch')


def get_correlation_id(event: Dict[str, Any]) -> str:
    # Correlation ID from HTTP headers or context
    headers = event.get('headers', {}) if isinstance(event, dict) else {}
    correlation_id = (
        headers.get('X-Correlation-Id')
        or headers.get('x-correlation-id')
        or headers.get('X-Request-Id')
        or headers.get('x-request-id')
    )
    if not correlation_id:
        correlation_id = os.environ.get('AWS_REQUEST_ID', '') or 'N/A'
    return correlation_id


def emit_metric(function_name: str, success: bool) -> None:
    try:
        cloudwatch.put_metric_data(
            Namespace='LambdaApiRequests',
            MetricData=[{
                'MetricName': f'{function_name}Success' if success else f'{function_name}Failure',
                'Value': 1,
                'Unit': 'Count'
            }]
        )
    except Exception as e:
        logger.warning(f"Metric emission failed: {e!r}")


def validate_post_id(post_id: str) -> int:
    if not post_id.isdigit() or int(post_id) <= 0:
        raise ValueError("Post ID must be a positive integer")
    return int(post_id)


def lambda_handler_list_posts(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    correlation_id = get_correlation_id(event)
    url = f"{API_HOST}/posts"
    try:
        logger.info({
            "event": "Calling external API",
            "url": url,
            "correlation_id": correlation_id
        })
        with requests.Session() as session:
            res: Response = session.get(url, timeout=TIMEOUT)
            res.raise_for_status()
        emit_metric('ListPosts', True)
        return {
            "statusCode": res.status_code,
            "body": res.text,
            "headers": {
                "Content-Type": "application/json",
                "X-Correlation-Id": correlation_id
            }
        }
    except RequestException as req_ex:
        logger.error({
            "event": "RequestException",
            "error": str(req_ex),
            "correlation_id": correlation_id
        })
        emit_metric('ListPosts', False)
        return {
            "statusCode": 502,
            "body": '{"error": "Upstream API unavailable"}',
            "headers": {
                "Content-Type": "application/json",
                "X-Correlation-Id": correlation_id
            }
        }
    except Exception as ex:
        logger.error({
            "event": "UnexpectedError",
            "error": str(ex),
            "correlation_id": correlation_id
        })
        emit_metric('ListPosts', False)
        return {
            "statusCode": 500,
            "body": '{"error": "Internal server error"}',
            "headers": {
                "Content-Type": "application/json",
                "X-Correlation-Id": correlation_id
            }
        }


def lambda_handler_get_post(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    correlation_id = get_correlation_id(event)
    path_params = event.get('pathParameters', {}) if isinstance(event, dict) else {}
    post_id_value = path_params.get('id')
    try:
        if not post_id_value:
            raise ValueError("Missing post id in path parameters")
        post_id = validate_post_id(str(post_id_value))
        url = f"{API_HOST}/posts/{post_id}"
        logger.info({
            "event": "Calling external API",
            "url": url,
            "correlation_id": correlation_id
        })
        with requests.Session() as session:
            res: Response = session.get(url, timeout=TIMEOUT)
            res.raise_for_status()
        emit_metric('GetPost', True)
        return {
            "statusCode": res.status_code,
            "body": res.text,
            "headers": {
                "Content-Type": "application/json",
                "X-Correlation-Id": correlation_id
            }
        }
    except ValueError as ve:
        logger.warning({
            "event": "ValidationError",
            "error": str(ve),
            "correlation_id": correlation_id
        })
        emit_metric('GetPost', False)
        return {
            "statusCode": 400,
            "body": '{"error": "Invalid post id"}',
            "headers": {
                "Content-Type": "application/json",
                "X-Correlation-Id": correlation_id
            }
        }
    except RequestException as req_ex:
        logger.error({
            "event": "RequestException",
            "error": str(req_ex),
            "correlation_id": correlation_id
        })
        emit_metric('GetPost', False)
        return {
            "statusCode": 502,
            "body": '{"error": "Upstream API unavailable"}',
            "headers": {
                "Content-Type": "application/json",
                "X-Correlation-Id": correlation_id
            }
        }
    except Exception as ex:
        logger.error({
            "event": "UnexpectedError",
            "error": str(ex),
            "correlation_id": correlation_id
        })
        emit_metric('GetPost', False)
        return {
            "statusCode": 500,
            "body": '{"error": "Internal server error"}',
            "headers": {
                "Content-Type": "application/json",
                "X-Correlation-Id": correlation_id
            }
        }

# For Serverless Framework handler mapping:
list_posts = lambda_handler_list_posts
get_post = lambda_handler_get_post