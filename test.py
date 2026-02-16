import unittest
import json
import logging
import uuid
import os
from typing import Any, Dict, Optional
from handler import list_posts, get_post

try:
    import boto3
    from botocore.exceptions import BotoCoreError, ClientError
except ImportError:
    boto3 = None

# Configure logging
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
logger = logging.getLogger("TestHandler")
logger.setLevel(LOG_LEVEL)
handler_stream = logging.StreamHandler()
formatter = logging.Formatter(
    '[%(asctime)s] [%(correlation_id)s] %(levelname)s %(name)s: %(message)s'
)
handler_stream.setFormatter(formatter)
logger.handlers = [handler_stream]


def get_correlation_id() -> str:
    return str(uuid.uuid4())


def log_with_correlation_id(correlation_id: str, level: str, message: str, **kwargs: Any) -> None:
    extra = {"correlation_id": correlation_id}
    if level == "debug":
        logger.debug(message, extra=extra, **kwargs)
    elif level == "info":
        logger.info(message, extra=extra, **kwargs)
    elif level == "warning":
        logger.warning(message, extra=extra, **kwargs)
    elif level == "error":
        logger.error(message, extra=extra, **kwargs)
    elif level == "critical":
        logger.critical(message, extra=extra, **kwargs)
    else:
        logger.info(message, extra=extra, **kwargs)


# Metric and tracing stubs (extend as needed for your APM)
def emit_metric(name: str, value: int = 1) -> None:
    # Placeholder for CloudWatch/Datadog custom metrics integration
    pass


def trace_step(step: str, correlation_id: str) -> None:
    # Placeholder for distributed tracing integration
    log_with_correlation_id(correlation_id, "info", f"Trace step: {step}")


# Helper for boto3 resource/client instantiation
def get_boto3_client(service: str):
    if boto3 is None:
        raise ImportError("boto3 is required but not installed.")
    try:
        client = boto3.client(service)
        return client
    except (BotoCoreError, ClientError) as e:
        logger.error(f"Error initializing boto3 client for {service}: {str(e)}")
        raise


def validate_post_id(post_id: Any) -> int:
    if not isinstance(post_id, str):
        raise ValueError("Post ID must be a string.")
    if not post_id.isdigit():
        raise ValueError(f"Invalid post ID: {post_id}")
    val = int(post_id)
    if val < 1:
        raise ValueError("Post ID must be a positive integer.")
    return val


class TestHandler(unittest.TestCase):
    """Tests handler methods for Lambda functions."""

    @classmethod
    def setUpClass(cls):
        cls.correlation_id = get_correlation_id()

    def setUp(self):
        self.correlation_id = self.__class__.correlation_id

    def test_list_posts(self) -> None:
        """Tests list_posts handler."""
        try:
            trace_step("test_list_posts_start", self.correlation_id)
            emit_metric("TestListPostsInvocations")
            response = list_posts(None, None)
            self.assertIsInstance(response, dict, "Handler response should be a dict")
            self.assertIn('statusCode', response, "Response missing statusCode")
            self.assertIn('body', response, "Response missing body")
            self.assertEqual(200, response['statusCode'], "StatusCode should be 200")
            
            try:
                body = json.loads(response['body'])
            except Exception as e:
                log_with_correlation_id(
                    self.correlation_id, "error", f"Failed to parse body in list_posts: {str(e)}"
                )
                self.fail("Body is not valid JSON in list_posts response")

            self.assertTrue(isinstance(body, list), "Body should be a list")
            self.assertGreater(len(body), 0, "Body should not be empty")
            log_with_correlation_id(
                self.correlation_id, "info",
                f"test_list_posts passed, posts returned: {len(body)}"
            )
        except Exception as ex:
            log_with_correlation_id(
                self.correlation_id, "error",
                f"Unhandled exception in test_list_posts: {str(ex)}"
            )
            self.fail(f"Exception in test_list_posts: {str(ex)}")

    def test_get_post(self) -> None:
        """Tests get_post handler with input validation."""
        trace_step("test_get_post_start", self.correlation_id)
        emit_metric("TestGetPostInvocations")
        event: Dict[str, Any] = {
            'pathParameters': {'id': "1"}
        }
        try:
            post_id = event.get('pathParameters', {}).get('id')
            valid_post_id = validate_post_id(post_id)
        except Exception as ex:
            log_with_correlation_id(
                self.correlation_id, "error",
                f"Input validation failed in test_get_post: {str(ex)}"
            )
            self.fail(f"Input validation failed: {str(ex)}")
            return

        try:
            response = get_post(event, None)
            self.assertIsInstance(response, dict, "Handler response should be a dict")
            self.assertIn('statusCode', response)
            self.assertEqual(200, response['statusCode'], "StatusCode should be 200")
            try:
                post = json.loads(response['body'])
            except Exception as e:
                log_with_correlation_id(
                    self.correlation_id, "error",
                    f"Failed to parse JSON body in get_post: {str(e)}"
                )
                self.fail("Body is not valid JSON in get_post response")
                return

            self.assertEqual(valid_post_id, post['id'], f"Returned ID should be {valid_post_id}")
            self.assertIn('title', post, "Post should have a title")
            expected_title = "sunt aut facere repellat provident occaecati excepturi optio reprehenderit"
            self.assertEqual(expected_title, post['title'], "Post title mismatch")
            log_with_correlation_id(
                self.correlation_id, "info",
                f"test_get_post passed, got post ID {post['id']}"
            )
        except Exception as ex:
            log_with_correlation_id(
                self.correlation_id, "error",
                f"Unhandled exception in test_get_post: {str(ex)}"
            )
            self.fail(f"Exception in test_get_post: {str(ex)}")


if __name__ == '__main__':
    # Ensure logs will flush for CI environments
    try:
        unittest.main(verbosity=2)
    finally:
        for h in logger.handlers:
            h.flush()