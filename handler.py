import logging
import os
import uuid
from typing import Any, Dict

import boto3
import requests
from requests.exceptions import RequestException

from aws_lambda_powertools import Logger, Metrics, Tracer
from aws_lambda_powertools.metrics import MetricUnit

# Structured logging, metrics, tracing
logger = Logger(service="posts_service")
metrics = Metrics(namespace="PostsService")
tracer = Tracer(service="posts_service")

API_HOST = os.getenv("API_HOST", "https://jsonplaceholder.typicode.com")
session = requests.Session()  # Reuse for performance (cold start)

# Boto3 client for future use, pattern shown for completeness
try:
    ssm = boto3.client("ssm")
except Exception as e:
    logger.error(f"Failed to initialize boto3 SSM client: {e}")
    ssm = None


def _get_correlation_id(event: Dict[str, Any]) -> str:
    return event.get("headers", {}).get("X-Correlation-Id") or str(uuid.uuid4())


def _validate_post_id(post_id: Any) -> int:
    try:
        # Allow only positive integer IDs
        post_id_int = int(post_id)
        if post_id_int < 1:
            raise ValueError("Post ID must be positive integer")
        return post_id_int
    except Exception:
        raise ValueError(f"Invalid post id: {post_id}")


@tracer.capture_lambda_handler
@logger.inject_lambda_context
@metrics.log_metrics
def list_posts(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    correlation_id = _get_correlation_id(event)
    url = f"{API_HOST}/posts"
    logger.append_keys(correlation_id=correlation_id)
    metrics.add_metric(name="ListPostsInvocations", unit=MetricUnit.Count, value=1)

    try:
        tracer.put_annotation("ListPostsURL", url)
        logger.info(f"Calling {url}")

        response = session.get(url, timeout=5)
        response.raise_for_status()

        metrics.add_metric(name="ListPostsSuccess", unit=MetricUnit.Count, value=1)

        return {
            "statusCode": response.status_code,
            "body": response.text,
            "headers": {
                "Content-Type": "application/json",
                "X-Correlation-Id": correlation_id,
            }
        }
    except RequestException as exc:
        logger.error(f"RequestException calling {url}: {exc}", exc_info=True)
        metrics.add_metric(name="ListPostsFailure", unit=MetricUnit.Count, value=1)
        return {
            "statusCode": 502,
            "body": '{"error": "Upstream error fetching posts"}',
            "headers": {
                "Content-Type": "application/json",
                "X-Correlation-Id": correlation_id,
            }
        }
    except Exception as exc:
        logger.error(f"Unhandled error in list_posts: {exc}", exc_info=True)
        metrics.add_metric(name="ListPostsFailure", unit=MetricUnit.Count, value=1)
        return {
            "statusCode": 500,
            "body": '{"error": "Internal server error"}',
            "headers": {
                "Content-Type": "application/json",
                "X-Correlation-Id": correlation_id,
            }
        }


@tracer.capture_lambda_handler
@logger.inject_lambda_context
@metrics.log_metrics
def get_post(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    correlation_id = _get_correlation_id(event)
    path_parameters = event.get("pathParameters", {})
    post_id = path_parameters.get("id")
    logger.append_keys(correlation_id=correlation_id)

    try:
        validated_post_id = _validate_post_id(post_id)
        url = f"{API_HOST}/posts/{validated_post_id}"
        tracer.put_metadata("PostID", validated_post_id)
        tracer.put_annotation("GetPostURL", url)
        metrics.add_metric(name="GetPostInvocations", unit=MetricUnit.Count, value=1)

        logger.info(f"Calling {url}")

        response = session.get(url, timeout=5)
        response.raise_for_status()

        metrics.add_metric(name="GetPostSuccess", unit=MetricUnit.Count, value=1)

        return {
            "statusCode": response.status_code,
            "body": response.text,
            "headers": {
                "Content-Type": "application/json",
                "X-Correlation-Id": correlation_id,
            }
        }
    except ValueError as exc:
        logger.warning(f"Input validation error: {exc}", exc_info=False)
        metrics.add_metric(name="GetPostValidationError", unit=MetricUnit.Count, value=1)
        return {
            "statusCode": 400,
            "body": '{"error": "Invalid post id"}',
            "headers": {
                "Content-Type": "application/json",
                "X-Correlation-Id": correlation_id,
            }
        }
    except RequestException as exc:
        logger.error(f"RequestException calling get_post: {exc}", exc_info=True)
        metrics.add_metric(name="GetPostFailure", unit=MetricUnit.Count, value=1)
        return {
            "statusCode": 502,
            "body": '{"error": "Upstream error fetching post"}',
            "headers": {
                "Content-Type": "application/json",
                "X-Correlation-Id": correlation_id,
            }
        }
    except Exception as exc:
        logger.error(f"Unhandled error in get_post: {exc}", exc_info=True)
        metrics.add_metric(name="GetPostFailure", unit=MetricUnit.Count, value=1)
        return {
            "statusCode": 500,
            "body": '{"error": "Internal server error"}',
            "headers": {
                "Content-Type": "application/json",
                "X-Correlation-Id": correlation_id,
            }
        }