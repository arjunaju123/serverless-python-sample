import unittest
import json
import logging
import uuid
import os
from typing import Any, Dict, Optional
from handler import list_posts, get_post

# Configure logging for structured output and correlation ID support
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
logging.basicConfig(
    level=LOG_LEVEL,
    format="%(asctime)s %(levelname)s %(message)s [correlation_id=%(correlation_id)s]"
)
logger = logging.getLogger(__name__)

def get_correlation_id(event: Optional[Dict[str, Any]] = None) -> str:
    """Obtain or generate correlation ID from event headers."""
    try:
        correlation_id = None
        if event:
            headers = event.get('headers', {})
            correlation_id = headers.get('X-Correlation-Id') or headers.get('x-correlation-id')
        return correlation_id or str(uuid.uuid4())
    except Exception:
        return str(uuid.uuid4())

def safe_int(value: Any) -> Optional[int]:
    try:
        value_int = int(value)
        if value_int < 0:
            return None
        return value_int
    except (TypeError, ValueError):
        return None

class TestHandler(unittest.TestCase):
    """Tests Lambda handler methods with error handling, logging, and input validation"""

    def setUp(self):
        self.correlation_id = str(uuid.uuid4())
        self.logger_adapter = logging.LoggerAdapter(logger, {"correlation_id": self.correlation_id})

    def test_list_posts(self):
        """Tests list_posts handler"""
        event = {"headers": {"X-Correlation-Id": self.correlation_id}}
        try:
            self.logger_adapter.info("Testing list_posts", extra={"correlation_id": self.correlation_id})
            res = list_posts(event, None)
            self.assertIsInstance(res, dict, "Response should be a dictionary")
            self.assertEqual(200, res.get('statusCode'))
            # For Lambda, the body is typically a JSON string
            self.assertIsInstance(res.get('body'), str)
            posts = json.loads(res['body'])
            self.assertTrue(isinstance(posts, list) and len(posts) > 0, "Body should contain a list of posts")
            # Observability: Log metric for successful test
            self.logger_adapter.info("list_posts test passed", extra={"metric": "test_list_posts_passed"})
        except Exception as e:
            self.logger_adapter.error(f"Exception in test_list_posts: {e}", exc_info=True)
            raise

    def test_get_post(self):
        """Tests get_post handler with input validation, logging, and error handling"""
        valid_id = "1"
        event = {
            "headers": {"X-Correlation-Id": self.correlation_id},
            "pathParameters": {"id": valid_id}
        }
        try:
            # Input sanitization: ensure id is a positive integer
            post_id = event.get('pathParameters', {}).get('id')
            sanitized_id = safe_int(post_id)
            self.assertIsNotNone(sanitized_id, f"Post ID must be a positive integer (got '{post_id}')")
            event['pathParameters']['id'] = str(sanitized_id)
            self.logger_adapter.info(f"Testing get_post with id={sanitized_id}", extra={"correlation_id": self.correlation_id})

            res = get_post(event, None)
            self.assertIsInstance(res, dict, "Response should be a dictionary")
            self.assertEqual(200, res.get('statusCode'))
            self.assertIsInstance(res.get('body'), str)

            post = json.loads(res['body'])
            self.assertEqual(sanitized_id, post.get('id'))
            self.assertEqual(
                "sunt aut facere repellat provident occaecati excepturi optio reprehenderit",
                post.get('title')
            )
            # Observability: Log metric for successful test
            self.logger_adapter.info("get_post test passed", extra={"metric": "test_get_post_passed"})
        except Exception as e:
            self.logger_adapter.error(f"Exception in test_get_post: {e}", exc_info=True)
            raise

    def tearDown(self):
        # Resource cleanup if needed (Lambda: often unnecessary, but included for completeness)
        pass

if __name__ == '__main__':
    unittest.main()