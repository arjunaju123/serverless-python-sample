import logging
import os
import sys
import json
import uuid
import boto3
from botocore.exceptions import BotoCoreError, ClientError
from typing import Any, Dict, Optional
import requests
from requests.exceptions import RequestException, Timeout

# Set up logging early for cold start optimization
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)
handler = logging.StreamHandler(sys.stdout)
formatter = logging.Formatter(
    '{"time":"%(asctime)s", "level":"%(levelname)s", "correlation_id":"%(correlation_id)s", "message":"%(message)s"}'
)
handler.setFormatter(formatter)
logger.handlers = [handler]

API_HOST = os.environ.get('API_HOST', 'https://jsonplaceholder.typicode.com')

session = requests.Session()

def get_correlation_id(event: Optional[Dict[str, Any]] = None) -> str:
    # Try to extract correlation ID from headers, else generate one
    if event is not None:
        headers = event.get('headers', {})
        corr_id = headers.get('x-correlation-id') or headers.get('X-Correlation-Id')
        if corr_id:
            return corr_id
    return str(uuid.uuid4())

def log_info(message: str, correlation_id: str) -> None:
    extra = {'correlation_id': correlation_id}
    logger.info(message, extra=extra)

def log_error(message: str, correlation_id: str) -> None:
    extra = {'correlation_id': correlation_id}
    logger.error(message, extra=extra)

def validate_post_id(post_id: Any) -> Optional[int]:
    try:
        post_id_int = int(str(post_id).strip())
        if post_id_int > 0:
            return post_id_int
    except (ValueError, TypeError):
        pass
    return None

def send_metric(name: str, value: float, correlation_id: str) -> None:
    try:
        client = boto3.client('cloudwatch')
        client.put_metric_data(
            Namespace='ServerlessRefactorDemo',
            MetricData=[{
                'MetricName': name,
                'Value': value,
                'Unit': 'Count',
                'Dimensions': [{'Name': 'CorrelationId', 'Value': correlation_id}],
            }]
        )
    except (BotoCoreError, ClientError) as e:
        log_error(f'Failed to send metric {name}: {e}', correlation_id)

def response(
    status_code: int,
    body: Any,
    correlation_id: str,
    headers: Optional[Dict[str, str]] = None
) -> Dict[str, Any]:
    resp_headers = {
        'Content-Type': 'application/json',
        'x-correlation-id': correlation_id,
    }
    if headers:
        resp_headers.update(headers)
    return {
        "statusCode": status_code,
        "headers": resp_headers,
        "body": json.dumps(body),
        "isBase64Encoded": False,
    }

def list_posts(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    correlation_id = get_correlation_id(event)
    log_info('Received list_posts request', correlation_id)
    send_metric('ListPostsCalled', 1, correlation_id)
    url = f'{API_HOST}/posts'
    try:
        log_info(f'Calling {url}', correlation_id)
        res = session.get(url, timeout=3)
        res.raise_for_status()
        log_info('Successfully retrieved posts', correlation_id)
        send_metric('ListPostsSuccess', 1, correlation_id)
        return response(
            status_code=res.status_code,
            body=json.loads(res.text),
            correlation_id=correlation_id
        )
    except Timeout:
        log_error(f'Timeout when calling {url}', correlation_id)
        send_metric('ListPostsTimeout', 1, correlation_id)
        return response(
            status_code=504,
            body={"error": "Request timed out"},
            correlation_id=correlation_id
        )
    except RequestException as e:
        log_error(f'RequestException: {e}', correlation_id)
        send_metric('ListPostsError', 1, correlation_id)
        return response(
            status_code=502,
            body={"error": "Failed to retrieve posts"},
            correlation_id=correlation_id
        )
    except Exception as e:
        log_error(f'Unhandled exception: {e}', correlation_id)
        send_metric('ListPostsUnhandled', 1, correlation_id)
        return response(
            status_code=500,
            body={"error": "Internal server error"},
            correlation_id=correlation_id
        )

def get_post(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    correlation_id = get_correlation_id(event)
    log_info('Received get_post request', correlation_id)
    send_metric('GetPostCalled', 1, correlation_id)
    # Input validation/sanitization
    path_params = event.get('pathParameters') or {}
    post_id = validate_post_id(path_params.get('id'))
    if not post_id:
        log_error('Invalid post id', correlation_id)
        send_metric('GetPostBadRequest', 1, correlation_id)
        return response(
            status_code=400,
            body={"error": "Invalid post id"},
            correlation_id=correlation_id
        )
    url = f'{API_HOST}/posts/{post_id}'
    try:
        log_info(f'Calling {url}', correlation_id)
        res = session.get(url, timeout=3)
        res.raise_for_status()
        post_data = json.loads(res.text)
        # if not found, API returns {} or error; handle gracefully
        if not post_data or (isinstance(post_data, dict) and not post_data.get('id')):
            log_info('Post not found', correlation_id)
            send_metric('GetPostNotFound', 1, correlation_id)
            return response(
                status_code=404,
                body={"error": "Post not found"},
                correlation_id=correlation_id
            )
        log_info('Successfully retrieved post', correlation_id)
        send_metric('GetPostSuccess', 1, correlation_id)
        return response(
            status_code=res.status_code,
            body=post_data,
            correlation_id=correlation_id
        )
    except Timeout:
        log_error(f'Timeout when calling {url}', correlation_id)
        send_metric('GetPostTimeout', 1, correlation_id)
        return response(
            status_code=504,
            body={"error": "Request timed out"},
            correlation_id=correlation_id
        )
    except RequestException as e:
        log_error(f'RequestException: {e}', correlation_id)
        send_metric('GetPostError', 1, correlation_id)
        return response(
            status_code=502,
            body={"error": "Failed to retrieve post"},
            correlation_id=correlation_id
        )
    except Exception as e:
        log_error(f'Unhandled exception: {e}', correlation_id)
        send_metric('GetPostUnhandled', 1, correlation_id)
        return response(
            status_code=500,
            body={"error": "Internal server error"},
            correlation_id=correlation_id
        )