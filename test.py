import unittest
import json
import logging
import os
import uuid
from typing import Any, Dict, Optional
from handler import list_posts, get_post

# Configure structured logger
LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO")
logger = logging.getLogger("TestHandler")
logger.setLevel(LOG_LEVEL)
handler_stream = logging.StreamHandler()
formatter = logging.Formatter(
    '[%(asctime)s] [%(levelname)s] [%(correlation_id)s] %(message)s'
)
handler_stream.setFormatter(formatter)
logger.handlers.clear()
logger.addHandler(handler_stream)

def get_correlation_id() -> str:
    return str(uuid.uuid4())

def add_correlation_id(record):
    record.correlation_id = getattr(record, 'correlation_id', get_correlation_id())
    return True

logging.Logger.addFilter(logger, add_correlation_id)

def sanitize_id(id_val: Any) -> Optional[int]:
    """Sanitize and validate 'id' input"""
    try:
        int_id = int(id_val)
        if int_id > 0:
            return int_id
    except (ValueError, TypeError):
        pass
    return None

class TestHandler(unittest.TestCase):
    """Tests handler methods with error handling, security, observability, logging."""

    def setUp(self) -> None:
        self.correlation_id = get_correlation_id()
        logger.info("Setting up test case", extra={'correlation_id': self.correlation_id})

    def tearDown(self) -> None:
        logger.info("Tearing down test case", extra={'correlation_id': self.correlation_id})

    def _log_metric(self, metric_name: str, value: Any) -> None:
        # Placeholder: integrate with real metrics service (e.g., CloudWatch, X-Ray) if needed
        logger.info(f"Metric: {metric_name} = {value}", extra={'correlation_id': self.correlation_id})

    def test_list_posts(self) -> None:
        """Tests list_posts with observability, error handling, and structured logging."""
        try:
            self._log_metric("ListPostsTest.Run", 1)
            res: Dict[str, Any] = list_posts(None, None)
            status_code = res.get('statusCode')
            body = res.get('body', '')

            logger.info(
                f"list_posts returned statusCode={status_code}",
                extra={'correlation_id': self.correlation_id}
            )
            self.assertEqual(200, status_code, f"Expected 200 but got {status_code}")

            # Validate body is non-empty JSON array or object
            try:
                posts = json.loads(body)
                self.assertTrue(isinstance(posts, (list, dict)), "Body is not a valid JSON list/dict")
                self.assertTrue(len(posts) > 0, "No posts found in body")
            except json.JSONDecodeError as e:
                logger.error(f"JSON decode failed: {e}", extra={'correlation_id': self.correlation_id})
                self.fail("Body is not valid JSON")

            self._log_metric("ListPostsTest.Success", 1)
        except Exception as exc:
            logger.error(f"Exception in test_list_posts: {exc}", extra={'correlation_id': self.correlation_id})
            self._log_metric("ListPostsTest.Failure", 1)
            raise

    def test_get_post(self) -> None:
        """Tests get_post with input validation, error handling, and observability."""
        try:
            self._log_metric("GetPostTest.Run", 1)

            raw_id = "1"
            sanitized_id = sanitize_id(raw_id)
            if sanitized_id is None:
                logger.error(f"Invalid post id: {raw_id}", extra={'correlation_id': self.correlation_id})
                self.fail(f"Invalid post id: {raw_id}")

            event: Dict[str, Any] = {
                'pathParameters': {
                    'id': str(sanitized_id)
                },
                'correlation_id': self.correlation_id
            }
            res: Dict[str, Any] = get_post(event, None)

            status_code = res.get('statusCode')
            body = res.get('body', '')
            logger.info(
                f"get_post(id={sanitized_id}) returned statusCode={status_code}",
                extra={'correlation_id': self.correlation_id}
            )
            self.assertEqual(200, status_code, f"Expected 200 but got {status_code}")

            try:
                post = json.loads(body)
                self.assertIsInstance(post, dict, "Returned post is not a dict")
            except json.JSONDecodeError as e:
                logger.error(f"JSON decode failed for get_post(id={sanitized_id}): {e}", extra={'correlation_id': self.correlation_id})
                self.fail("Body is not valid JSON")

            self.assertEqual(sanitized_id, post.get('id'), f"Expected post id {sanitized_id} but got {post.get('id')}")
            expected_title = "sunt aut facere repellat provident occaecati excepturi optio reprehenderit"
            self.assertEqual(expected_title, post.get('title'), "Post title does not match expected")

            self._log_metric("GetPostTest.Success", 1)
        except Exception as exc:
            logger.error(f"Exception in test_get_post: {exc}", extra={'correlation_id': self.correlation_id})
            self._log_metric("GetPostTest.Failure", 1)
            raise

if __name__ == '__main__':
    unittest.main()