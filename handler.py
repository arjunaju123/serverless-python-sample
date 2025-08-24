import logging
import os
import re
import uuid
from typing import Any, Dict

import boto3
import requests
from requests.exceptions import RequestException, Timeout

API_HOST = os.environ.get("API_HOST", "https://jsonplaceholder.typicode.com")
DEFAULT_TIMEOUT = 5  # seconds

# Configure structured logging for AWS Lambda
log = logging.getLogger("lambda.handler")
log.setLevel(logging.INFO)
if not log.handlers:
    handler = logging.StreamHandler()
    formatter = logging.Formatter(
        '{"time":"%(asctime)s","level":"%(levelname)s","correlation_id":"%(correlation_id)s","message":"%(message)s"}'
    )
    handler.setFormatter(formatter)
    log.addHandler(handler)

# Pre-create boto3 clients for cold start performance
try:
    ssm_client = boto3.client("ssm")
except Exception:
    ssm_client = None  # avoid failing before handler execution

class LambdaLoggerAdapter(logging.LoggerAdapter):
    def process(self, msg, kwargs):
        correlation_id = kwargs.pop("correlation_id", self.extra.get("correlation_id", "N/A"))
        return msg, {"extra": {"correlation_id": correlation_id}}

def get_correlation_id(event: Dict[str, Any]) -> str:
    # Try to extract from headers or generate a new one
    headers = event.get("headers", {}) if isinstance(event, dict) else {}
    return (
        headers.get("X-Correlation-Id")
        or headers.get("x-correlation-id")
        or str(uuid.uuid4())
    )

def validate_post_id(post_id: Any) -> int:
    # Only allow positive integers as valid post IDs
    if isinstance(post_id, str) and post_id.isdigit():
        num = int(post_id)
        if num > 0:
            return num
    elif isinstance(post_id, int) and post_id > 0:
        return post_id
    raise ValueError("Invalid post ID")

def send_metrics(metric_name: str, value: int = 1, correlation_id: str = ""):
    # Placeholder for metrics implementation (e.g., CloudWatch, Datadog, etc.)
    pass

def trace_api_call(correlation_id: str, operation: str, status: int, url: str):
    # Placeholder for tracing integration (AWS X-Ray, etc.)
    pass

def list_posts(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    correlation_id = get_correlation_id(event)
    logger = LambdaLoggerAdapter(log, {"correlation_id": correlation_id})

    url = f"{API_HOST}/posts"
    try:
        logger.info(f"Calling external API: {url}", correlation_id=correlation_id)
        response = requests.get(url, timeout=DEFAULT_TIMEOUT)
        trace_api_call(correlation_id, "list_posts", response.status_code, url)
        send_metrics("ListPostsInvoked", correlation_id=correlation_id)
        return {
            "statusCode": response.status_code,
            "headers": {"Content-Type": "application/json", "X-Correlation-Id": correlation_id},
            "body": response.text,
        }
    except Timeout as te:
        logger.error(f"Timeout occurred calling {url}: {str(te)}", correlation_id=correlation_id)
        send_metrics("ListPostsTimeout", correlation_id=correlation_id)
        return {
            "statusCode": 504,
            "headers": {"Content-Type": "application/json", "X-Correlation-Id": correlation_id},
            "body": '{"error": "Gateway Timeout contacting external API"}',
        }
    except RequestException as re:
        logger.error(f"Request error calling {url}: {str(re)}", correlation_id=correlation_id)
        send_metrics("ListPostsRequestError", correlation_id=correlation_id)
        return {
            "statusCode": 502,
            "headers": {"Content-Type": "application/json", "X-Correlation-Id": correlation_id},
            "body": '{"error": "Bad Gateway contacting external API"}',
        }
    except Exception as ex:
        logger.error(f"Unexpected error: {str(ex)}", correlation_id=correlation_id)
        send_metrics("ListPostsUnexpectedError", correlation_id=correlation_id)
        return {
            "statusCode": 500,
            "headers": {"Content-Type": "application/json", "X-Correlation-Id": correlation_id},
            "body": '{"error": "Internal server error"}',
        }

def get_post(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    correlation_id = get_correlation_id(event)
    logger = LambdaLoggerAdapter(log, {"correlation_id": correlation_id})

    post_id = None
    try:
        path_params = event.get("pathParameters", {})
        post_id_raw = path_params.get("id")
        post_id = validate_post_id(post_id_raw)
        url = f"{API_HOST}/posts/{post_id}"

        logger.info(f"Calling external API: {url}", correlation_id=correlation_id)
        response = requests.get(url, timeout=DEFAULT_TIMEOUT)
        trace_api_call(correlation_id, "get_post", response.status_code, url)
        send_metrics("GetPostInvoked", correlation_id=correlation_id)
        return {
            "statusCode": response.status_code,
            "headers": {"Content-Type": "application/json", "X-Correlation-Id": correlation_id},
            "body": response.text,
        }
    except ValueError as ve:
        logger.error(f"Invalid post ID: {ve}", correlation_id=correlation_id)
        send_metrics("GetPostValidationError", correlation_id=correlation_id)
        return {
            "statusCode": 400,
            "headers": {"Content-Type": "application/json", "X-Correlation-Id": correlation_id},
            "body": '{"error": "Invalid post ID"}',
        }
    except Timeout as te:
        logger.error(f"Timeout occurred calling posts/{post_id}: {str(te)}", correlation_id=correlation_id)
        send_metrics("GetPostTimeout", correlation_id=correlation_id)
        return {
            "statusCode": 504,
            "headers": {"Content-Type": "application/json", "X-Correlation-Id": correlation_id},
            "body": '{"error": "Gateway Timeout contacting external API"}',
        }
    except RequestException as re:
        logger.error(f"Request error calling posts/{post_id}: {str(re)}", correlation_id=correlation_id)
        send_metrics("GetPostRequestError", correlation_id=correlation_id)
        return {
            "statusCode": 502,
            "headers": {"Content-Type": "application/json", "X-Correlation-Id": correlation_id},
            "body": '{"error": "Bad Gateway contacting external API"}',
        }
    except Exception as ex:
        logger.error(f"Unexpected error: {str(ex)}", correlation_id=correlation_id)
        send_metrics("GetPostUnexpectedError", correlation_id=correlation_id)
        return {
            "statusCode": 500,
            "headers": {"Content-Type": "application/json", "X-Correlation-Id": correlation_id},
            "body": '{"error": "Internal server error"}',
        }