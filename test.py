import unittest
import json
import logging
import os
import uuid
from typing import Any, Dict, Optional
from handler import list_posts, get_post

# Configure structured logging
logging.basicConfig(
    level=os.environ.get('LOG_LEVEL', 'INFO'),
    format='%(asctime)s %(levelname)s [%(correlation_id)s] %(message)s',
)
logger = logging.getLogger(__name__)

def get_correlation_id() -> str:
    return str(uuid.uuid4())

def safe_get_path_param(event: Optional[Dict[str, Any]], key: str) -> Optional[str]:
    if not isinstance(event, dict):
        return None
    path_params = event.get('pathParameters', {})
    return str(path_params.get(key)) if path_params and key in path_params else None

def validate_post_id(post_id: str) -> Optional[int]:
    try:
        post_id_int = int(post_id)
        if post_id_int < 1:
            return None
        return post_id_int
    except (ValueError, TypeError):
        return None

class TestHandler(unittest.TestCase):
    """Tests handler methods with structured logging, error handling, and validations."""

    def setUp(self) -> None:
        self.correlation_id = get_correlation_id()

    def log(self, msg: str, level: int = logging.INFO, **fields) -> None:
        logger.log(level, msg, extra={'correlation_id': self.correlation_id, **fields})

    def test_list_posts(self) -> None:
        """Tests list_posts Lambda API."""
        self.log("Testing list_posts handler")
        try:
            res = list_posts({'requestContext': {'requestId': self.correlation_id}}, None)
            self.assertEqual(200, res.get('statusCode'))
            self.assertTrue('body' in res and len(res['body']) > 0)
            self.log("list_posts success", level=logging.DEBUG)
        except Exception as e:
            self.log(f"Exception occurred in test_list_posts: {e}", level=logging.ERROR)
            self.fail(f"list_posts raised Exception: {e}")

    def test_get_post(self) -> None:
        """Tests get_post Lambda API with valid inputs and error handling."""
        self.log("Testing get_post handler")
        post_id = "1"
        validated_post_id = validate_post_id(post_id)
        if validated_post_id is None:
            self.fail(f"Invalid post id provided: {post_id}")

        event = {
            "pathParameters": {"id": post_id},
            'requestContext': {'requestId': self.correlation_id}
        }

        try:
            res = get_post(event, None)
            self.assertEqual(200, res.get('statusCode'))

            try:
                post = json.loads(res['body'])
            except (json.JSONDecodeError, KeyError) as e:
                self.log(f"Failed to decode JSON or missing body key: {e}", level=logging.ERROR)
                self.fail("Response body is not valid JSON or missing.")

            self.assertEqual(validated_post_id, post.get('id'))
            self.assertEqual(
                "sunt aut facere repellat provident occaecati excepturi optio reprehenderit",
                post.get('title')
            )
            self.log(f"get_post success for id {post_id}", level=logging.DEBUG)
        except Exception as e:
            self.log(f"Exception occurred in test_get_post: {e}", level=logging.ERROR)
            self.fail(f"get_post raised Exception: {e}")

    def tearDown(self) -> None:
        if hasattr(self, 'correlation_id'):
            self.log("Test finished", level=logging.DEBUG)

if __name__ == '__main__':
    unittest.main()