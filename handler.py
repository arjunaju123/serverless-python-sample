import logging
import os
import sys
from typing import Any, Dict

import requests
from requests import Response
import boto3
from botocore.exceptions import BotoCoreError, ClientError

# Set up module-level logger for structured logging.
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)
handler = logging.StreamHandler(sys.stdout)
formatter = logging.Formatter(
    '{"level": "%(levelname)s", "time": "%(asctime)s", "module": "%(module)s", "correlation_id": "%(correlation_id)s", "message": "%(message)s"}'
)
handler.setFormatter(formatter)
logger.addHandler(handler)

API_HOST = 'https://jsonplaceholder.typicode.com'
SESSION = requests.Session()

def get_correlation_id(event: Dict[str, Any]) -> str:
    return (
        event.get('headers', {}).get('x-correlation-id')
        or event.get('requestContext', {}).get('requestId')
        or os.environ.get('AWS_REQUEST_ID', 'unknown')
    )

def sanitize_post_id(post_id: Any) -> int:
    try:
        post_id_int = int(post_id)
        if post_id_int < 1:
            raise ValueError("Post ID must be positive.")
        return post_id_int
    except (ValueError, TypeError):
        raise ValueError("Invalid post id. Must be a positive integer.")

def lambda_response(
    status_code: int, body: Any, correlation_id: str, error: str = ''
) -> Dict[str, Any]:
    headers = {
        "Content-Type": "application/json",
        "x-correlation-id": correlation_id,
    }
    resp = {
        "statusCode": status_code,
        "headers": headers,
        "body": body if isinstance(body, str) else str(body),
    }
    if error:
        resp["errorMessage"] = error
    return resp

def emit_metric(metric_name: str, value: int) -> None:
    try:
        cloudwatch = boto3.client('cloudwatch')
        cloudwatch.put_metric_data(
            Namespace='CustomLambdaMetrics',
            MetricData=[{
                'MetricName': metric_name,
                'Value': value,
                'Unit': 'Count'
            }]
        )
    except (BotoCoreError, ClientError) as e:
        logger.error(f'CloudWatch metric emission failed: {e}', extra={"correlation_id": "n/a"})

def list_posts(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    correlation_id = get_correlation_id(event)
    extra = {"correlation_id": correlation_id}
    url = f"{API_HOST}/posts"

    emit_metric("ListPostsInvoked", 1)
    logger.info(f"Calling {url}", extra=extra)

    try:
        res: Response = SESSION.get(url, timeout=5)
        res.raise_for_status()
        logger.info(f"API responded: {res.status_code}", extra=extra)
        emit_metric("ListPostsSuccess", 1)
        return lambda_response(
            status_code=res.status_code,
            body=res.text,
            correlation_id=correlation_id,
        )
    except requests.HTTPError as http_err:
        logger.error(f"HTTP error: {http_err}", extra=extra)
        emit_metric("ListPostsHttpError", 1)
        return lambda_response(
            status_code=502,
            body='{"error": "Upstream HTTP error"}',
            correlation_id=correlation_id,
            error=str(http_err),
        )
    except requests.RequestException as err:
        logger.error(f"Request error: {err}", extra=extra)
        emit_metric("ListPostsRequestError", 1)
        return lambda_response(
            status_code=502,
            body='{"error": "Upstream request error"}',
            correlation_id=correlation_id,
            error=str(err),
        )
    except Exception as exc:
        logger.error(f"Unhandled exception: {exc}", extra=extra)
        emit_metric("ListPostsUnhandledException", 1)
        return lambda_response(
            status_code=500,
            body='{"error": "Internal server error"}',
            correlation_id=correlation_id,
            error=str(exc),
        )

def get_post(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    correlation_id = get_correlation_id(event)
    extra = {"correlation_id": correlation_id}

    post_id = event.get('pathParameters', {}).get('id')
    try:
        sanitized_id = sanitize_post_id(post_id)
    except ValueError as ve:
        logger.warning(f"Invalid post_id: {post_id}", extra=extra)
        emit_metric("GetPostValidationError", 1)
        return lambda_response(
            status_code=400,
            body='{"error": "Invalid post id"}',
            correlation_id=correlation_id,
            error=str(ve),
        )

    url = f"{API_HOST}/posts/{sanitized_id}"

    emit_metric("GetPostInvoked", 1)
    logger.info(f"Calling {url}", extra=extra)

    try:
        res: Response = SESSION.get(url, timeout=5)
        res.raise_for_status()
        logger.info(f"API responded: {res.status_code}", extra=extra)
        emit_metric("GetPostSuccess", 1)
        return lambda_response(
            status_code=res.status_code,
            body=res.text,
            correlation_id=correlation_id,
        )
    except requests.HTTPError as http_err:
        logger.error(f"HTTP error: {http_err}", extra=extra)
        emit_metric("GetPostHttpError", 1)
        return lambda_response(
            status_code=502,
            body='{"error": "Upstream HTTP error"}',
            correlation_id=correlation_id,
            error=str(http_err),
        )
    except requests.RequestException as err:
        logger.error(f"Request error: {err}", extra=extra)
        emit_metric("GetPostRequestError", 1)
        return lambda_response(
            status_code=502,
            body='{"error": "Upstream request error"}',
            correlation_id=correlation_id,
            error=str(err),
        )
    except Exception as exc:
        logger.error(f"Unhandled exception: {exc}", extra=extra)
        emit_metric("GetPostUnhandledException", 1)
        return lambda_response(
            status_code=500,
            body='{"error": "Internal server error"}',
            correlation_id=correlation_id,
            error=str(exc),
        )

def cleanup():
    try:
        SESSION.close()
    except Exception as exc:
        logger.warning(f"Error during session cleanup: {exc}", extra={"correlation_id": "n/a"})

# Optionally: add Lambda lifecycle hooks if used outside AWS Lambda console
import atexit
atexit.register(cleanup)