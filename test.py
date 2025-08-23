import unittest
import json
import logging
import uuid
import time
from typing import Any, Dict, Optional
from handler import list_posts, get_post

logger = logging.getLogger("TestHandler")
logger.setLevel(logging.INFO)
if not logger.hasHandlers():
    handler = logging.StreamHandler()
    formatter = logging.Formatter(
        '{"timestamp": "%(asctime)s", "level": "%(levelname)s", "correlation_id": "%(correlation_id)s", "message": "%(message)s"}'
    )
    handler.setFormatter(formatter)
    logger.addHandler(handler)

def generate_correlation_id() -> str:
    return str(uuid.uuid4())

def log_metric(name: str, value: Any, correlation_id: str) -> None:
    logger.info(f'METRIC {name}={value}', extra={"correlation_id": correlation_id})

def validate_post_id(post_id: str) -> bool:
    return post_id.isdigit() and 1 <= int(post_id) <= 10000  # Adjust upper bound as needed

class TestHandler(unittest.TestCase):
    """Tests handler methods with modern Serverless patterns and best practices"""

    correlation_id: str

    def setUp(self) -> None:
        self.correlation_id = generate_correlation_id()

    def test_list_posts(self) -> None:
        """Tests list_posts with error handling, observability, and logging"""
        start_time = time.time()
        try:
            logger.info("Testing list_posts start", extra={"correlation_id": self.correlation_id})
            res = list_posts(None, None)
            self.assertIn('statusCode', res)
            self.assertEqual(200, res['statusCode'])

            body = res.get('body', '')
            self.assertTrue(len(body) > 0)
            log_metric("list_posts.success", 1, self.correlation_id)
        except Exception as exc:
            logger.error(f"Error in test_list_posts: {exc}", extra={"correlation_id": self.correlation_id})
            log_metric("list_posts.error", 1, self.correlation_id)
            self.fail(f"Exception in test_list_posts: {exc}")
        finally:
            duration = time.time() - start_time
            log_metric("list_posts.duration_ms", int(duration*1000), self.correlation_id)

    def test_get_post(self) -> None:
        """Tests get_post with validation, logging, and error handling"""
        start_time = time.time()
        post_id = "1"
        if not validate_post_id(post_id):
            logger.error(f"Invalid post_id '{post_id}'", extra={"correlation_id": self.correlation_id})
            self.fail("post_id failed validation")
        event: Dict[str, Any] = {"pathParameters": {"id": post_id}}
        try:
            logger.info(f"Testing get_post with post_id={post_id}", extra={"correlation_id": self.correlation_id})
            res = get_post(event, None)
            self.assertIn('statusCode', res)
            self.assertEqual(200, res['statusCode'])

            body = res.get('body', '')
            post = json.loads(body)
            self.assertEqual(int(post_id), post.get('id'))
            expected_title = (
                "sunt aut facere repellat provident occaecati excepturi optio reprehenderit"
            )
            self.assertEqual(expected_title, post.get('title'))
            log_metric("get_post.success", 1, self.correlation_id)
        except (json.JSONDecodeError, TypeError) as exc:
            logger.error(f"JSON decode/type error in test_get_post: {exc}", extra={"correlation_id": self.correlation_id})
            log_metric("get_post.error.json_decode", 1, self.correlation_id)
            self.fail(f"JSON decode/type error in test_get_post: {exc}")
        except Exception as exc:
            logger.error(f"Error in test_get_post: {exc}", extra={"correlation_id": self.correlation_id})
            log_metric("get_post.error", 1, self.correlation_id)
            self.fail(f"Exception in test_get_post: {exc}")
        finally:
            duration = time.time() - start_time
            log_metric("get_post.duration_ms", int(duration*1000), self.correlation_id)

    def tearDown(self) -> None:
        logger.info("Test finished", extra={"correlation_id": self.correlation_id})

if __name__ == '__main__':
    unittest.main()