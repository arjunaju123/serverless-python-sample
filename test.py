import unittest
import json
import logging
import os
import uuid
from typing import Any, Dict, Optional
from handler import list_posts, get_post

try:
    import boto3
    from botocore.exceptions import ClientError, BotoCoreError
except ImportError:
    boto3 = None  # In case boto3 is not used/imported in tests

# Configure logging for structured, correlated output
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s %(levelname)s %(correlation_id)s %(message)s',
)
logger = logging.getLogger(__name__)


def get_correlation_id(event: Optional[Dict[str, Any]]) -> str:
    """Extract or generate a correlation ID from the Lambda event."""
    if event and 'headers' in event and 'X-Correlation-Id' in event['headers']:
        return event['headers']['X-Correlation-Id']
    return str(uuid.uuid4())


def safe_invoke_lambda(func, *args, **kwargs) -> Dict[str, Any]:
    """Invoke a Lambda handler safely, with error handling, input validation, metrics, and tracing."""
    correlation_id = get_correlation_id(args[0] if args else None)
    logging_context = {'correlation_id': correlation_id}
    try:
        # Simple input validation: check that first arg is dict or None
        event = args[0] if args else None
        if event is not None and not isinstance(event, dict):
            logger.error(
                f"Invalid event type: expected dict but got {type(event)}",
                extra=logging_context
            )
            return {
                'statusCode': 400,
                'body': json.dumps({"error": "Invalid input"}),
            }
        logger.info(f"Invoking {func.__name__}", extra=logging_context)
        # START Observability: Basic metric
        logger.info("metric:list_posts_invocation:1", extra=logging_context)
        res = func(*args, **kwargs)
        # Simulate tracing output
        logger.debug(
            f"Trace:{func.__name__}:{correlation_id}",
            extra=logging_context
        )
        return res
    except (ClientError, BotoCoreError) as aws_err:
        logger.error(
            f"AWS SDK Error: {aws_err}", extra=logging_context
        )
        return {
            'statusCode': 502,
            'body': json.dumps({"error": "Upstream AWS error"}),
        }
    except Exception as exc:
        logger.error(
            f"Unhandled exception in {func.__name__}: {exc}",
            exc_info=True,
            extra=logging_context
        )
        return {
            'statusCode': 500,
            'body': json.dumps({"error": "Internal server error"}),
        }


class TestHandler(unittest.TestCase):
    """Tests handler methods with structured logging, error handling, and best practices"""

    def test_list_posts(self) -> None:
        """Tests list_posts handler with error handling and logging"""
        event: Dict[str, Any] = {
            "headers": {
                "X-Correlation-Id": str(uuid.uuid4())
            }
        }
        res: Dict[str, Any] = safe_invoke_lambda(list_posts, event, None)
        self.assertEqual(res.get('statusCode'), 200, f"Expected 200, got {res.get('statusCode')}. Response: {res}")
        # Ensure body is valid JSON and not empty
        try:
            posts = json.loads(res['body'])
            self.assertTrue(
                isinstance(posts, list) and len(posts) > 0,
                "Expected non-empty list of posts"
            )
        except Exception as exc:
            self.fail(f"Response body not valid JSON list: {exc}")

    def test_get_post(self) -> None:
        """Tests get_post handler with input validation and logging"""
        post_id = "1"
        event: Dict[str, Any] = {
            "pathParameters": {"id": post_id},
            "headers": {
                "X-Correlation-Id": str(uuid.uuid4())
            }
        }
        # Input validation: ensure id is numeric and reasonable length
        if not post_id.isdigit() or not (1 <= len(post_id) <= 10):
            self.fail("Post ID format invalid for test.")

        res: Dict[str, Any] = safe_invoke_lambda(get_post, event, None)
        self.assertEqual(res.get('statusCode'), 200, f"Expected 200, got {res.get('statusCode')}. Response: {res}")
        # Validate fields
        try:
            post = json.loads(res['body'])
            self.assertEqual(post.get('id'), int(post_id), f"Expected id={post_id}, got {post.get('id')}")
            self.assertEqual(
                post.get('title'),
                "sunt aut facere repellat provident occaecati excepturi optio reprehenderit",
                "Post title does not match expected."
            )
        except Exception as exc:
            self.fail(f"Response body not valid JSON dict: {exc}")

    # Clean up and resource management if testing created resources
    @classmethod
    def tearDownClass(cls) -> None:
        # Example: if using boto3 resources in test setup, close them here
        if boto3:
            # Example: session = boto3.Session(), session.close() if needed
            pass


if __name__ == '__main__':
    unittest.main()