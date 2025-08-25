import logging
import os
from typing import Any, Dict, Optional
import json
import requests
import boto3
from botocore.exceptions import BotoCoreError, ClientError

# Configure logging
LOG_LEVEL = os.getenv('LOG_LEVEL', 'INFO')
logger = logging.getLogger(__name__)
logger.setLevel(LOG_LEVEL)

API_HOST = 'https://jsonplaceholder.typicode.com'

# Performance: global session for connection reuse
_requests_session = requests.Session()

# Metrics instrumentation
cloudwatch_client = boto3.client('cloudwatch')


def _get_correlation_id(event: Dict[str, Any]) -> str:
    # Try to get correlation ID from headers, else generate a new one
    headers = event.get('headers') or {}
    correlation_id = headers.get('X-Correlation-Id')
    if not correlation_id:
        import uuid
        correlation_id = str(uuid.uuid4())
    return correlation_id


def _put_metric(metric_name: str, value: float, correlation_id: Optional[str] = None) -> None:
    """Send a custom metric to CloudWatch."""
    try:
        cloudwatch_client.put_metric_data(
            Namespace='Lambda/Custom',
            MetricData=[
                {
                    'MetricName': metric_name,
                    'Timestamp': int(__import__('time').time()),
                    'Value': value,
                    'Unit': 'Count',
                    'Dimensions': [
                        {'Name': 'CorrelationId', 'Value': correlation_id or 'N/A'}
                    ]
                }
            ]
        )
    except (BotoCoreError, ClientError) as e:
        logger.warning(f"[{correlation_id}] Failed to publish metric {metric_name}: {e}")


def _validate_post_id(post_id: Any) -> Optional[int]:
    """Validate and sanitize post ID"""
    try:
        post_id_int = int(post_id)
        if 1 <= post_id_int <= 100:  # API has 100 sample posts
            return post_id_int
        else:
            return None
    except (ValueError, TypeError):
        return None


def _response(status_code: int, body: Any, correlation_id: str) -> Dict[str, Any]:
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "X-Correlation-Id": correlation_id
        },
        "body": json.dumps(body)
    }


def list_posts(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """AWS Lambda handler to retrieve list of posts."""
    correlation_id = _get_correlation_id(event)
    url = f"{API_HOST}/posts"

    logger.info(f"[{correlation_id}] Fetching posts from {url}")
    _put_metric("ListPostsInvocation", 1, correlation_id)

    try:
        res = _requests_session.get(url, timeout=2)
        res.raise_for_status()
        logger.debug(f"[{correlation_id}] Received response: {res.status_code}")
        _put_metric("ListPostsSuccess", 1, correlation_id)
        return _response(res.status_code, json.loads(res.text), correlation_id)
    except requests.Timeout:
        logger.error(f"[{correlation_id}] Timeout error calling {url}")
        _put_metric("ListPostsTimeout", 1, correlation_id)
        return _response(504, {"error": "Timeout contacting upstream API"}, correlation_id)
    except requests.RequestException as e:
        logger.error(f"[{correlation_id}] Error calling {url}: {e}")
        _put_metric("ListPostsError", 1, correlation_id)
        return _response(502, {"error": "Error contacting upstream API"}, correlation_id)
    except Exception as e:
        logger.exception(f"[{correlation_id}] Unexpected error: {e}")
        _put_metric("ListPostsFatal", 1, correlation_id)
        return _response(500, {"error": "Internal server error"}, correlation_id)


def get_post(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """AWS Lambda handler to retrieve a single post by ID."""
    correlation_id = _get_correlation_id(event)
    path_params = event.get('pathParameters') or {}

    post_id_raw = path_params.get('id')
    post_id = _validate_post_id(post_id_raw)
    if post_id is None:
        logger.warning(f"[{correlation_id}] Invalid post id: {post_id_raw}")
        _put_metric("GetPostInvalidId", 1, correlation_id)
        return _response(400, {"error": "Invalid post id"}, correlation_id)

    url = f"{API_HOST}/posts/{post_id}"

    logger.info(f"[{correlation_id}] Fetching post {post_id} from {url}")
    _put_metric("GetPostInvocation", 1, correlation_id)

    try:
        res = _requests_session.get(url, timeout=2)
        res.raise_for_status()
        logger.debug(f"[{correlation_id}] Received response: {res.status_code}")
        _put_metric("GetPostSuccess", 1, correlation_id)
        return _response(res.status_code, json.loads(res.text), correlation_id)
    except requests.Timeout:
        logger.error(f"[{correlation_id}] Timeout error calling {url}")
        _put_metric("GetPostTimeout", 1, correlation_id)
        return _response(504, {"error": "Timeout contacting upstream API"}, correlation_id)
    except requests.HTTPError as e:
        status = res.status_code if 'res' in locals() else 502
        # 404: not found, otherwise upstream error
        if status == 404:
            body = {"error": f"Post ID {post_id} not found"}
            logger.info(f"[{correlation_id}] Post not found: {post_id}")
        else:
            body = {"error": "Error contacting upstream API"}
            logger.error(f"[{correlation_id}] Upstream error: {e}")
        _put_metric("GetPostUpstreamError", 1, correlation_id)
        return _response(status, body, correlation_id)
    except requests.RequestException as e:
        logger.error(f"[{correlation_id}] Error calling {url}: {e}")
        _put_metric("GetPostError", 1, correlation_id)
        return _response(502, {"error": "Error contacting upstream API"}, correlation_id)
    except Exception as e:
        logger.exception(f"[{correlation_id}] Unexpected error: {e}")
        _put_metric("GetPostFatal", 1, correlation_id)
        return _response(500, {"error": "Internal server error"}, correlation_id)