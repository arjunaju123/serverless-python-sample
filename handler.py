import logging
import os
import sys
import json
import uuid
from typing import Any, Dict
import requests
import boto3
from botocore.exceptions import BotoCoreError, ClientError

# Logging setup
LOG_LEVEL = os.getenv('LOG_LEVEL', 'INFO')
logger = logging.getLogger(__name__)
logger.setLevel(LOG_LEVEL)
handler = logging.StreamHandler(sys.stdout)
formatter = logging.Formatter(
    '{"timestamp":"%(asctime)s", "level":"%(levelname)s", '
    '"correlation_id":"%(correlation_id)s", '
    '"function":"%(funcName)s", "message":"%(message)s"}'
)
handler.setFormatter(formatter)
logger.addHandler(handler)

# Constants
API_HOST = 'https://jsonplaceholder.typicode.com'

# Metrics/Tracing helpers
def emit_metric(name: str, value: float, correlation_id: str) -> None:
    # Placeholder: cloudwatch metric, external tracing integration, etc.
    logger.info(f'METRIC {name}: {value}', extra={'correlation_id': correlation_id})

def get_correlation_id(event: Dict[str, Any]) -> str:
    headers = event.get('headers') or {}
    return headers.get('X-Correlation-Id') or str(uuid.uuid4())

def sanitize_post_id(post_id: Any) -> int:
    try:
        value = int(post_id)
        if value < 1 or value > 10000:
            raise ValueError('post_id out of range')
        return value
    except (ValueError, TypeError):
        raise ValueError('Invalid post_id provided')

def lambda_response(status_code: int, body: Any, correlation_id: str) -> Dict[str, Any]:
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "X-Correlation-Id": correlation_id
        },
        "body": json.dumps(body)
    }

def list_posts(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    correlation_id = get_correlation_id(event)
    extra = {'correlation_id': correlation_id}
    url = f"{API_HOST}/posts"

    try:
        logger.debug(f'Calling {url}', extra=extra)
        emit_metric('ListPostsInvocation', 1, correlation_id)

        with requests.Session() as session:
            res = session.get(url, timeout=5)
            res.raise_for_status()
            emit_metric('ListPostsSuccess', 1, correlation_id)
            logger.info(f'Fetched posts, count: {len(res.json())}', extra=extra)
            return lambda_response(200, res.json(), correlation_id)

    except requests.exceptions.RequestException as e:
        logger.error(f'Error fetching posts: {e}', extra=extra)
        emit_metric('ListPostsError', 1, correlation_id)
        return lambda_response(
            502,
            {'error': 'Unable to fetch posts.'},
            correlation_id
        )
    except Exception as e:
        logger.exception(f'Unhandled error: {e}', extra=extra)
        emit_metric('ListPostsFatal', 1, correlation_id)
        return lambda_response(
            500,
            {'error': 'Internal server error.'},
            correlation_id
        )

def get_post(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    correlation_id = get_correlation_id(event)
    extra = {'correlation_id': correlation_id}

    try:
        path_params = event.get('pathParameters') or {}
        post_id = sanitize_post_id(path_params.get('id'))
        url = f"{API_HOST}/posts/{post_id}"

        logger.debug(f'Calling {url}', extra=extra)
        emit_metric('GetPostInvocation', 1, correlation_id)

        with requests.Session() as session:
            res = session.get(url, timeout=5)
            res.raise_for_status()
            data = res.json()
            emit_metric('GetPostSuccess', 1, correlation_id)
            logger.info(f'Retrieved post with id: {post_id}', extra=extra)
            return lambda_response(200, data, correlation_id)

    except ValueError as ve:
        logger.warning(f'Input validation failed: {ve}', extra=extra)
        emit_metric('GetPostValidationError', 1, correlation_id)
        return lambda_response(
            400,
            {'error': str(ve)},
            correlation_id
        )
    except requests.exceptions.RequestException as e:
        logger.error(f'Error fetching post: {e}', extra=extra)
        emit_metric('GetPostError', 1, correlation_id)
        return lambda_response(
            502,
            {'error': 'Unable to fetch post.'},
            correlation_id
        )
    except Exception as e:
        logger.exception(f'Unhandled error: {e}', extra=extra)
        emit_metric('GetPostFatal', 1, correlation_id)
        return lambda_response(
            500,
            {'error': 'Internal server error.'},
            correlation_id
        )

# Example pattern for AWS SDK usage & error handling
def example_boto3_usage(correlation_id: str) -> None:
    extra = {'correlation_id': correlation_id}
    try:
        s3 = boto3.client('s3')
        resp = s3.list_buckets()
        logger.info(f'AWS S3 buckets listed: {resp}', extra=extra)
    except (BotoCoreError, ClientError) as e:
        logger.error(f'Boto3 error: {e}', extra=extra)

# Remove example_boto3_usage calls in actual handler unless needed