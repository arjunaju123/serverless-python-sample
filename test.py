import unittest
import json
import logging
import os
import uuid
import time
from typing import Any, Dict, Optional

from handler import list_posts, get_post

# Structured logger setup
LOG_LEVEL = os.environ.get('LOG_LEVEL', 'INFO')
logger = logging.getLogger()
logger.setLevel(LOG_LEVEL)
handler = logging.StreamHandler()
formatter = logging.Formatter(
    '{"timestamp": "%(asctime)s", "level": "%(levelname)s", "correlation_id": "%(correlation_id)s", "message": %(message)s}'
)
handler.setFormatter(formatter)
if not logger.handlers:
    logger.addHandler(handler)
else:
    logger.handlers[0] = handler

def get_correlation_id() -> str:
    return str(uuid.uuid4())

def log_with_correlation(message: str, correlation_id: str, level: str = 'info', **kwargs):
    extra = {'correlation_id': correlation_id}
    if level == 'error':
        logger.error(json.dumps({'msg': message, **kwargs}), extra=extra)
    elif level == 'warning':
        logger.warning(json.dumps({'msg': message, **kwargs}), extra=extra)
    else:
        logger.info(json.dumps({'msg': message, **kwargs}), extra=extra)

class TestHandler(unittest.TestCase):
    """Tests handler methods with added error handling, logging, and input validation"""

    def setUp(self) -> None:
        self.correlation_id = get_correlation_id()

    def test_list_posts(self):
        """Tests list_posts with error handling and metrics"""
        start = time.perf_counter()
        try:
            log_with_correlation("Invoking list_posts Lambda function", self.correlation_id)
            res: Dict[str, Any] = list_posts({'correlation_id': self.correlation_id}, None)
            self.assertEqual(200, res.get('statusCode'))
            # Defensive: check body is JSON serializable
            body = res.get('body', '')
            if isinstance(body, (str, bytes)):
                data = json.loads(body)
            else:
                data = body
            self.assertTrue(isinstance(data, list) and len(data) > 0)
            log_with_correlation(
                "list_posts completed successfully", self.correlation_id,
                level='info',
                duration_ms=int((time.perf_counter() - start)*1000)
            )
        except json.JSONDecodeError as ex:
            log_with_correlation("JSON decode error", self.correlation_id, level='error', error=str(ex))
            self.fail(f"JSON decoding failed: {ex}")
        except Exception as e:
            log_with_correlation("Unhandled exception in test_list_posts", self.correlation_id, level='error', error=str(e))
            self.fail(f"Exception in list_posts: {e}")

    def test_get_post(self):
        """Tests get_post with error handling, input validation, and metrics"""
        start = time.perf_counter()
        # Input validation: Ensure id is numeric and positive
        post_id = "1"
        self.assertTrue(post_id.isdigit() and int(post_id) > 0, "Post ID must be a positive integer string.")
        event: Dict[str, Any] = {
            'correlation_id': self.correlation_id,
            'pathParameters': {'id': post_id}
        }

        try:
            log_with_correlation(f"Invoking get_post Lambda function with id {post_id}", self.correlation_id)
            res: Dict[str, Any] = get_post(event, None)
            self.assertEqual(200, res.get('statusCode'))
            body = res.get('body', '')
            post: Optional[Dict[str, Any]] = json.loads(body) if isinstance(body, (str, bytes)) else body

            # Security & validation: confirm expected keys and types
            self.assertTrue(isinstance(post, dict), "Response is not a dictionary.")
            self.assertIn('id', post)
            self.assertIn('title', post)
            self.assertEqual(int(post_id), post['id'])
            self.assertEqual(
                "sunt aut facere repellat provident occaecati excepturi optio reprehenderit",
                post['title']
            )
            log_with_correlation(
                "get_post completed successfully", self.correlation_id,
                level='info',
                duration_ms=int((time.perf_counter() - start)*1000)
            )
        except (json.JSONDecodeError, ValueError, KeyError) as ex:
            log_with_correlation("Validation or decoding error in test_get_post", self.correlation_id, level='error', error=str(ex))
            self.fail(f"Validation error: {ex}")
        except Exception as e:
            log_with_correlation("Unhandled exception in test_get_post", self.correlation_id, level='error', error=str(e))
            self.fail(f"Exception in get_post: {e}")

    @classmethod
    def tearDownClass(cls):
        # Resource cleanup if needed (files, connections, etc.)
        log_with_correlation("All tests completed. Cleaning up resources if any.", get_correlation_id())

if __name__ == '__main__':
    unittest.main()