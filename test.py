import unittest
import json
import logging
import os
import uuid
from typing import Any, Dict, Optional
from handler import list_posts, get_post

try:
    import boto3
    from botocore.exceptions import BotoCoreError, ClientError
except ImportError:
    boto3 = None

# Configure structured logger
logger = logging.getLogger("TestHandler")
logging.basicConfig(
    format="%(asctime)s [%(levelname)s] %(correlation_id)s %(message)s",
    level=logging.INFO,
)
class CorrelationIdFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        if not hasattr(record, 'correlation_id'):
            record.correlation_id = getattr(record, 'correlation_id', 'N/A')
        return True

logger.addFilter(CorrelationIdFilter())

def get_correlation_id() -> str:
    return str(uuid.uuid4())

def sanitize_id(id_val: Any) -> Optional[int]:
    try:
        id_int = int(id_val)
        if id_int < 0:
            return None
        return id_int
    except (ValueError, TypeError):
        return None

# Metrics & Tracing stubs
def emit_metric(metric_name: str, value: int, correlation_id: str) -> None:
    logger.info(f"Metric: {metric_name} = {value}", extra={"correlation_id": correlation_id})

def start_trace(trace_name: str, correlation_id: str) -> None:
    logger.info(f"Start trace: {trace_name}", extra={"correlation_id": correlation_id})

def end_trace(trace_name: str, correlation_id: str) -> None:
    logger.info(f"End trace: {trace_name}", extra={"correlation_id": correlation_id})

class TestHandler(unittest.TestCase):
    """Tests handler methods with error handling, logging, metrics, and tracing."""

    def setUp(self) -> None:
        self.correlation_id = get_correlation_id()
        logger.info("Test setup", extra={"correlation_id": self.correlation_id})

    def tearDown(self) -> None:
        logger.info("Test teardown", extra={"correlation_id": self.correlation_id})

    def test_list_posts(self) -> None:
        """Tests list_posts with observability, error handling, validation, and logging."""
        start_trace("test_list_posts", self.correlation_id)
        try:
            emit_metric("TestListPostsInvoked", 1, self.correlation_id)
            res = list_posts(None, None)
            self.assertIsInstance(res, dict, "Handler response must be a dict.")
            self.assertIn('statusCode', res)
            self.assertEqual(200, res['statusCode'], f"Expected status code 200, got {res['statusCode']}")
            try:
                posts = json.loads(res['body'])
                self.assertTrue(isinstance(posts, list), "Posts body must be a list.")
                self.assertTrue(posts, "Posts list should not be empty.")
            except json.JSONDecodeError as decode_err:
                logger.error(
                    f"Body decode failed: {decode_err}",
                    extra={"correlation_id": self.correlation_id}
                )
                self.fail(f"Could not decode JSON body: {res['body']}")
        except Exception as exc:
            logger.error(
                f"Exception in test_list_posts: {type(exc).__name__}: {exc}",
                extra={"correlation_id": self.correlation_id}
            )
            self.fail(f"Unhandled exception: {exc}")
        finally:
            end_trace("test_list_posts", self.correlation_id)

    def test_get_post(self) -> None:
        """Tests get_post with input validation, error handling, logging, and tracing."""
        start_trace("test_get_post", self.correlation_id)
        try:
            emit_metric("TestGetPostInvoked", 1, self.correlation_id)

            post_id_raw = "1"
            post_id = sanitize_id(post_id_raw)
            self.assertIsNotNone(post_id, "Input validation failed for post ID.")

            event: Dict[str, Any] = {
                "pathParameters": {"id": str(post_id)}
            }

            res = get_post(event, None)
            self.assertIsInstance(res, dict, "Handler response must be a dict.")
            self.assertIn('statusCode', res)
            self.assertEqual(200, res["statusCode"], f"Expected status code 200, got {res['statusCode']}")

            try:
                post = json.loads(res["body"])
                self.assertEqual(post_id, post.get("id"), f"Post ID mismatch: got {post.get('id')} expected {post_id}")
                expected_title = "sunt aut facere repellat provident occaecati excepturi optio reprehenderit"
                self.assertEqual(
                    expected_title, post.get("title"),
                    f"Post title mismatch: got '{post.get('title')}' expected '{expected_title}'"
                )
            except json.JSONDecodeError as decode_err:
                logger.error(
                    f"Body decode failed: {decode_err}",
                    extra={"correlation_id": self.correlation_id}
                )
                self.fail(f"Could not decode JSON body: {res['body']}")
        except Exception as exc:
            logger.error(
                f"Exception in test_get_post: {type(exc).__name__}: {exc}",
                extra={"correlation_id": self.correlation_id}
            )
            self.fail(f"Unhandled exception: {exc}")
        finally:
            end_trace("test_get_post", self.correlation_id)

    def test_boto3_client_connection(self) -> None:
        """Test boto3 client instantiation and error handling (mock example)"""
        start_trace("test_boto3_client_connection", self.correlation_id)
        if not boto3:
            logger.warning("boto3 not available", extra={"correlation_id": self.correlation_id})
            return
        try:
            emit_metric("TestBoto3ClientInvoked", 1, self.correlation_id)
            s3 = boto3.client("s3")
            # Simulate a harmless call
            s3.list_buckets()
        except (BotoCoreError, ClientError) as aws_exc:
            logger.error(
                f"Boto3 error: {aws_exc}",
                extra={"correlation_id": self.correlation_id}
            )
        except Exception as exc:
            logger.error(
                f"Unexpected exception: {type(exc).__name__}: {exc}",
                extra={"correlation_id": self.correlation_id}
            )
            self.fail(f"Boto3 client unhandled exception: {exc}")
        finally:
            end_trace("test_boto3_client_connection", self.correlation_id)

if __name__ == '__main__':
    unittest.main()