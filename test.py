import unittest
import json
import logging
import uuid
import os
from typing import Any, Dict, Optional
from handler import list_posts, get_post

# Configure logging for structured output and correlation IDs
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
logging.basicConfig(
    level=LOG_LEVEL,
    format='%(asctime)s %(levelname)s %(correlation_id)s %(message)s'
)

def get_correlation_id(event: Optional[Dict[str, Any]]) -> str:
    if event and "headers" in event and "X-Correlation-Id" in event["headers"]:
        return event["headers"]["X-Correlation-Id"]
    return str(uuid.uuid4())

def log_info(message: str, correlation_id: str = '') -> None:
    logging.info(message, extra={'correlation_id': correlation_id})

def log_error(message: str, correlation_id: str = '') -> None:
    logging.error(message, extra={'correlation_id': correlation_id})

def sanitize_id(post_id: Any) -> Optional[int]:
    try:
        post_id_int = int(post_id)
        if post_id_int < 1:
            return None
        return post_id_int
    except (ValueError, TypeError):
        return None

class TestHandler(unittest.TestCase):
    """Tests handler methods with improved patterns"""

    def setUp(self) -> None:
        self.correlation_id = str(uuid.uuid4())

    def test_list_posts(self) -> None:
        """Tests list_posts handler with robust logging and error handling"""
        try:
            log_info("Invoking list_posts test", self.correlation_id)
            res = list_posts(None, None)
            status_code = res.get('statusCode', 500)
            body = res.get('body', '[]')

            self.assertEqual(200, status_code, f"Expected status 200, got {status_code}")
            self.assertTrue(len(body) > 0, "Response body should not be empty")
            log_info("list_posts test passed", self.correlation_id)
        except Exception as ex:
            log_error(f"Exception in test_list_posts: {ex}", self.correlation_id)
            self.fail(f"test_list_posts failed with exception: {ex}")

    def test_get_post(self) -> None:
        """Tests get_post handler with input validation, logging, and error handling"""
        try:
            post_id_str = "1"
            post_id = sanitize_id(post_id_str)
            self.assertIsNotNone(post_id, "Post ID is invalid")

            event: Dict[str, Any] = {
                "pathParameters": {
                    "id": str(post_id)
                },
                "headers": {
                    "X-Correlation-Id": self.correlation_id
                }
            }
            log_info(f"Invoking get_post for post_id={post_id}", self.correlation_id)

            res = get_post(event, None)
            status_code = res.get('statusCode', 500)
            body = res.get('body', '{}')

            self.assertEqual(200, status_code, f"Expected status 200, got {status_code}")
            post = json.loads(body)

            self.assertEqual(post_id, post.get('id'), "Post ID mismatch")
            expected_title = "sunt aut facere repellat provident occaecati excepturi optio reprehenderit"
            self.assertEqual(expected_title, post.get('title'), "Post title mismatch")
            log_info("get_post test passed", self.correlation_id)
        except Exception as ex:
            log_error(f"Exception in test_get_post: {ex}", self.correlation_id)
            self.fail(f"test_get_post failed with exception: {ex}")

if __name__ == '__main__':
    unittest.main()