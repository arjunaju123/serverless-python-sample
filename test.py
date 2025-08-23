import unittest
import json
import logging
import uuid
import os
from typing import Any, Dict, Optional
from handler import list_posts, get_post

# Configure logging
LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO").upper()
logging.basicConfig(
    level=LOG_LEVEL,
    format="%(asctime)s [%(levelname)s] [%(correlation_id)s] %(message)s"
)
logger = logging.getLogger(__name__)

def get_correlation_id(event: Optional[Dict[str, Any]]) -> str:
    """Extract or generate a correlation ID"""
    cid = None
    if event:
        # Try to get from headers (API GW), fallback to context if present, else generate
        headers = event.get('headers', {})
        cid = headers.get('X-Correlation-ID')
    if not cid:
        # Use Lambda context request id if accessible, else create UUID
        cid = str(uuid.uuid4())
    return cid

def validate_post_id(post_id: Any) -> int:
    """Sanitize and validate post id argument"""
    try:
        post_id_int = int(post_id)
        if post_id_int < 1:
            raise ValueError(f"Post ID must be positive: {post_id}")
        return post_id_int
    except (TypeError, ValueError):
        raise ValueError(f"Invalid post ID: {post_id}")

class TestHandler(unittest.TestCase):
    """Tests handler methods with improved best practices"""

    def setUp(self):
        # Add correlation id for tests
        self.correlation_id = str(uuid.uuid4())

    def test_list_posts(self):
        """Test list_posts Lambda handler"""
        event = {}
        try:
            logger.info(
                f"Testing list_posts handler",
                extra={"correlation_id": self.correlation_id}
            )
            res = list_posts(event, None)
            self.assertEqual(200, res['statusCode'], f"Unexpected status code: {res['statusCode']}")
            self.assertIsInstance(res.get('body'), str)
            self.assertTrue(len(res['body']) > 0, "Response body is empty")
        except Exception as ex:
            logger.error(
                f"Exception in test_list_posts: {str(ex)}",
                exc_info=True,
                extra={"correlation_id": self.correlation_id}
            )
            self.fail(f"Exception in test_list_posts: {str(ex)}")

    def test_get_post(self):
        """Test get_post Lambda handler"""
        raw_id = "1"
        try:
            logger.info(
                f"Testing get_post handler for id={raw_id}",
                extra={"correlation_id": self.correlation_id}
            )
            post_id = validate_post_id(raw_id)
            event: Dict[str, Any] = {
                "pathParameters": {"id": str(post_id)}
            }
            res = get_post(event, None)
            self.assertEqual(200, res['statusCode'], f"Unexpected status code: {res['statusCode']}")
            post = json.loads(res['body'])
            self.assertEqual(post_id, post.get('id'), "ID does not match")
            expected_title = "sunt aut facere repellat provident occaecati excepturi optio reprehenderit"
            self.assertEqual(expected_title, post.get('title'), "Title does not match")
        except ValueError as ve:
            logger.error(
                f"Validation error in test_get_post: {str(ve)}",
                exc_info=True,
                extra={"correlation_id": self.correlation_id}
            )
            self.fail(f"Validation error: {str(ve)}")
        except Exception as ex:
            logger.error(
                f"Exception in test_get_post: {str(ex)}",
                exc_info=True,
                extra={"correlation_id": self.correlation_id}
            )
            self.fail(f"Exception in test_get_post: {str(ex)}")

    def tearDown(self):
        # Add resource cleanup logic if any external resources used
        pass

if __name__ == '__main__':
    try:
        logger.info("Starting test suite", extra={"correlation_id": str(uuid.uuid4())})
        unittest.main()
    except Exception as top_ex:
        logger.critical(
            f"Fatal error running tests: {str(top_ex)}",
            exc_info=True,
            extra={"correlation_id": str(uuid.uuid4())}
        )
        raise