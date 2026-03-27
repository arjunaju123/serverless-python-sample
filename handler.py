import logging
import os
import json
import uuid
from typing import Any, Dict

import boto3
import requests
from requests import Response, RequestException

# Set up logging
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

API_HOST = 'https://jsonplaceholder.typicode.com'

# AWS SDK initialization outside the handler for cold-start optimization
dynamodb = boto3.resource('dynamodb')  # Example initialization (unused, but template for patterns)

def get_correlation_id(event: Dict[str, Any]) -> str:
    headers = event.get("headers", {})
    correlation_id = headers.get("X-Correlation-Id")
    if not correlation_id:
        correlation_id = str(uuid.uuid4())
    return correlation_id

def log_with_context(message: str, correlation_id: str, level: int = logging.INFO, **extra):
    log_data = {'correlation_id': correlation_id}
    log_data.update(extra)
    logger.log(level, f"{message} | context: {json.dumps(log_data)}")

def validate_post_id(post_id: Any) -> int:
    try:
        post_id_int = int(post_id)
        if post_id_int < 1:
            raise ValueError("Post ID must be positive.")
        return post_id_int
    except (ValueError, TypeError):
        raise ValueError("Invalid post ID.")

def list_posts(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    correlation_id = get_correlation_id(event)
    url = f"{API_HOST}/posts"

    log_with_context(f"Calling external API: {url}", correlation_id, logging.INFO)

    try:
        response: Response = requests.get(url, timeout=5)
        response.raise_for_status()
        status_code = response.status_code
        body = response.text
        log_with_context("Successfully retrieved posts list", correlation_id, logging.INFO, status_code=status_code)
    except RequestException as e:
        status_code = 502
        body = json.dumps({'error': 'Failed to retrieve posts', 'details': str(e)})
        log_with_context(f"Error retrieving posts list: {e}", correlation_id, logging.ERROR)
    except Exception as e:
        status_code = 500
        body = json.dumps({'error': 'Internal server error', 'details': str(e)})
        log_with_context(f"Unhandled exception: {e}", correlation_id, logging.CRITICAL)

    # Observability: Example custom metric, assumes CloudWatch Embedded Metric Format
    try:
        logger.info(json.dumps({
            "_aws": {
                "CloudWatchMetrics": [
                    {
                        "Namespace": "ServerlessDemo",
                        "Dimensions": [["FunctionName"]],
                        "Metrics": [{"Name": "ListPostsInvocationCount", "Unit": "Count"}]
                    }
                ],
                "Timestamp": int(context.get_remaining_time_in_millis()) if context else 0
            },
            "FunctionName": os.environ.get("AWS_LAMBDA_FUNCTION_NAME", "unknown"),
            "ListPostsInvocationCount": 1
        }))
    except Exception:
        pass

    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "X-Correlation-Id": correlation_id
        },
        "body": body
    }

def get_post(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    correlation_id = get_correlation_id(event)
    path_params = event.get('pathParameters', {})
    post_id = path_params.get('id')

    try:
        sanitized_post_id = validate_post_id(post_id)
    except ValueError as ve:
        log_with_context(f"Input validation failed: {ve}", correlation_id, logging.WARNING)
        return {
            "statusCode": 400,
            "headers": {
                "Content-Type": "application/json",
                "X-Correlation-Id": correlation_id
            },
            "body": json.dumps({'error': str(ve)})
        }

    url = f"{API_HOST}/posts/{sanitized_post_id}"

    log_with_context(f"Calling external API: {url}", correlation_id, logging.INFO, post_id=sanitized_post_id)

    try:
        response: Response = requests.get(url, timeout=5)
        response.raise_for_status()
        status_code = response.status_code
        body = response.text
        log_with_context("Successfully retrieved post", correlation_id, logging.INFO, status_code=status_code)
    except RequestException as e:
        status_code = 502
        body = json.dumps({'error': 'Failed to retrieve post', 'details': str(e)})
        log_with_context(f"Error retrieving post: {e}", correlation_id, logging.ERROR)
    except Exception as e:
        status_code = 500
        body = json.dumps({'error': 'Internal server error', 'details': str(e)})
        log_with_context(f"Unhandled exception: {e}", correlation_id, logging.CRITICAL)

    # Observability: Example custom metric
    try:
        logger.info(json.dumps({
            "_aws": {
                "CloudWatchMetrics": [
                    {
                        "Namespace": "ServerlessDemo",
                        "Dimensions": [["FunctionName"]],
                        "Metrics": [{"Name": "GetPostInvocationCount", "Unit": "Count"}]
                    }
                ],
                "Timestamp": int(context.get_remaining_time_in_millis()) if context else 0
            },
            "FunctionName": os.environ.get("AWS_LAMBDA_FUNCTION_NAME", "unknown"),
            "GetPostInvocationCount": 1
        }))
    except Exception:
        pass

    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "X-Correlation-Id": correlation_id
        },
        "body": body
    }