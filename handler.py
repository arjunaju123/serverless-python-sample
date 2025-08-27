import logging
import os
import uuid
import json
import re
import time
from typing import Any, Dict

import boto3
import requests
from requests.exceptions import RequestException, Timeout

# Configure global logger for structured logs
logging.basicConfig(
    format="%(asctime)s %(levelname)s %(correlation_id)s %(message)s",
    level=logging.INFO
)
log = logging.getLogger(__name__)

API_HOST = "https://jsonplaceholder.typicode.com"
POST_ID_REGEX = re.compile(r"^\d+$")

session = requests.Session()  # Reuse sessions for performance

cloudwatch_client = boto3.client("cloudwatch", region_name=os.getenv("AWS_REGION", "us-east-1"))

def get_correlation_id(event: Dict[str, Any]) -> str:
    req_id = (
        event.get("headers", {}).get("X-Correlation-ID")
        or event.get("requestContext", {}).get("requestId")
        or str(uuid.uuid4())
    )
    return req_id

def sanitize_post_id(path_params: Dict[str, Any]) -> str:
    post_id = path_params.get("id", "")
    if not POST_ID_REGEX.match(str(post_id)):
        raise ValueError("Invalid post id format")
    return str(post_id)

def observe_metric(metric_name: str, value: float = 1.0) -> None:
    try:
        cloudwatch_client.put_metric_data(
            Namespace="Custom/Lambda/Posts",
            MetricData=[{
                "MetricName": metric_name,
                "Timestamp": time.time(),
                "Value": value,
                "Unit": "Count"
            }]
        )
    except Exception as e:
        log.warning(f"Failed to put metric {metric_name}: {e}", extra={"correlation_id": ""})

def lambda_response(
    status_code: int,
    body: Any,
    correlation_id: str,
) -> Dict[str, Any]:
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "X-Correlation-ID": correlation_id
        },
        "body": json.dumps(body)
    }

def list_posts(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    correlation_id = get_correlation_id(event)
    logger_extra = {"correlation_id": correlation_id}
    start_time = time.time()
    try:
        url = f"{API_HOST}/posts"
        log.info(f"Calling {url}", extra=logger_extra)
        observe_metric("ListPostsInvoked")
        res = session.get(url, timeout=3)
        res.raise_for_status()
        body = res.json()
        observe_metric("ListPostsSuccess")
        log.info("Successfully retrieved posts", extra=logger_extra)
        return lambda_response(200, body, correlation_id)
    except Timeout:
        log.error("Request timed out", extra=logger_extra)
        observe_metric("ListPostsTimeout")
        return lambda_response(504, {"error": "Request timed out"}, correlation_id)
    except RequestException as ex:
        log.error(f"Upstream request failed: {ex}", extra=logger_extra)
        observe_metric("ListPostsUpstreamError")
        return lambda_response(502, {"error": "Upstream service error"}, correlation_id)
    except Exception as ex:
        log.exception(f"Unhandled exception: {ex}", extra=logger_extra)
        observe_metric("ListPostsUnhandledError")
        return lambda_response(500, {"error": "Internal server error"}, correlation_id)
    finally:
        duration = time.time() - start_time
        observe_metric("ListPostsDurationMs", value=int(duration * 1000))

def get_post(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    correlation_id = get_correlation_id(event)
    logger_extra = {"correlation_id": correlation_id}
    start_time = time.time()
    try:
        path_params = event.get("pathParameters", {})
        post_id = sanitize_post_id(path_params)
        url = f"{API_HOST}/posts/{post_id}"
        log.info(f"Calling {url}", extra=logger_extra)
        observe_metric("GetPostInvoked")
        res = session.get(url, timeout=3)
        res.raise_for_status()
        body = res.json()
        observe_metric("GetPostSuccess")
        log.info(f"Successfully retrieved post id={post_id}", extra=logger_extra)
        return lambda_response(200, body, correlation_id)
    except ValueError as ve:
        log.warning(f"Validation failed: {ve}", extra=logger_extra)
        observe_metric("GetPostValidationError")
        return lambda_response(400, {"error": str(ve)}, correlation_id)
    except Timeout:
        log.error("Request timed out", extra=logger_extra)
        observe_metric("GetPostTimeout")
        return lambda_response(504, {"error": "Request timed out"}, correlation_id)
    except RequestException as ex:
        log.error(f"Upstream request failed: {ex}", extra=logger_extra)
        observe_metric("GetPostUpstreamError")
        return lambda_response(502, {"error": "Upstream service error"}, correlation_id)
    except Exception as ex:
        log.exception(f"Unhandled exception: {ex}", extra=logger_extra)
        observe_metric("GetPostUnhandledError")
        return lambda_response(500, {"error": "Internal server error"}, correlation_id)
    finally:
        duration = time.time() - start_time
        observe_metric("GetPostDurationMs", value=int(duration * 1000))