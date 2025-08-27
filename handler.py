import logging
import os
import requests
from typing import Any, Dict, Optional
from uuid import uuid4
import boto3
from botocore.exceptions import BotoCoreError, ClientError

API_HOST = os.environ.get('API_HOST', 'https://jsonplaceholder.typicode.com')

# Setup logger for structured logging
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

try:
    # Initialize boto3 clients outside handler for cold start perf
    cloudwatch = boto3.client('cloudwatch')
except (BotoCoreError, ClientError) as e:
    logger.error(f'Error initializing AWS SDK: {str(e)}')
    cloudwatch = None

def get_correlation_id(event: Dict[str, Any]) -> str:
    """Utility to get or generate a correlation ID."""
    headers = event.get('headers') or {}
    corr_id = headers.get('X-Correlation-Id') or str(uuid4())
    return corr_id

def log_metric(name: str, value: float = 1.0) -> None:
    """Send custom metrics to CloudWatch."""
    if cloudwatch:
        try:
            cloudwatch.put_metric_data(
                Namespace='AppLambdaMetrics',
                MetricData=[{
                    'MetricName': name,
                    'Value': value,
                    'Unit': 'Count'
                }]
            )
        except Exception as e:
            logger.warning(f'CloudWatch metric failed: {e}')

def validate_post_id(post_id: Any) -> Optional[int]:
    """Validate that post_id is an integer and safe."""
    try:
        pid = int(post_id)
        if pid <= 0:
            raise ValueError("ID must be positive integer.")
        return pid
    except (ValueError, TypeError):
        return None

def list_posts(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    corr_id = get_correlation_id(event)
    logger.info(f'[{corr_id}] Handling list_posts')
    log_metric('ListPostsInvoked')

    url = f'{API_HOST}/posts'
    try:
        logger.debug(f'[{corr_id}] Calling external URL: {url}')
        with requests.Session() as session:
            res = session.get(url, timeout=5)
            res.raise_for_status()
            logger.info(f'[{corr_id}] Successfully retrieved posts. Status {res.status_code}')
            log_metric('ListPostsSuccess')
            return {
                "statusCode": res.status_code,
                "headers": {"X-Correlation-Id": corr_id},
                "body": res.text
            }
    except requests.RequestException as e:
        logger.error(f'[{corr_id}] Error fetching posts: {e}', exc_info=True)
        log_metric('ListPostsError')
        return {
            "statusCode": 502,
            "headers": {"X-Correlation-Id": corr_id},
            "body": '{"error": "Failed to retrieve posts."}'
        }

def get_post(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    corr_id = get_correlation_id(event)
    logger.info(f'[{corr_id}] Handling get_post')

    path_params = event.get('pathParameters') or {}
    raw_post_id = path_params.get('id')
    post_id = validate_post_id(raw_post_id)
    if post_id is None:
        logger.warning(f'[{corr_id}] Invalid post id: {raw_post_id}')
        log_metric('GetPostInvalidId')
        return {
            "statusCode": 400,
            "headers": {"X-Correlation-Id": corr_id},
            "body": '{"error": "Invalid post ID."}'
        }

    log_metric('GetPostInvoked')

    url = f'{API_HOST}/posts/{post_id}'
    try:
        logger.debug(f'[{corr_id}] Calling external URL: {url}')
        with requests.Session() as session:
            res = session.get(url, timeout=5)
            res.raise_for_status()
            logger.info(f'[{corr_id}] Successfully retrieved post {post_id}. Status {res.status_code}')
            log_metric('GetPostSuccess')
            return {
                "statusCode": res.status_code,
                "headers": {"X-Correlation-Id": corr_id},
                "body": res.text
            }
    except requests.RequestException as e:
        logger.error(f'[{corr_id}] Error fetching post {post_id}: {e}', exc_info=True)
        log_metric('GetPostError')
        return {
            "statusCode": 502,
            "headers": {"X-Correlation-Id": corr_id},
            "body": '{"error": "Failed to retrieve post."}'
        }