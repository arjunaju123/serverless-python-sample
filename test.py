import unittest
import json
import logging
import uuid
from typing import Any, Dict, Optional
from handler import list_posts, get_post

# Setup structured logging
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)
handler_stream = logging.StreamHandler()
formatter = logging.Formatter('[%(levelname)s] [%(correlation_id)s] %(message)s')
handler_stream.setFormatter(formatter)
logger.handlers.clear()
logger.addHandler(handler_stream)

def log_info(message: str, correlation_id: Optional[str] = None) -> None:
    logger.info(message, extra={'correlation_id': correlation_id or 'none'})

def log_error(message: str, correlation_id: Optional[str] = None) -> None:
    logger.error(message, extra={'correlation_id': correlation_id or 'none'})


def generate_correlation_id() -> str:
    return str(uuid.uuid4())

def is_int(value: Any) -> bool:
    try:
        int(value)
        return True
    except (ValueError, TypeError):
        return False

class TestHandler(unittest.TestCase):
    """Tests handler methods with enhanced logging, error handling, and input validation."""

    def test_list_posts(self) -> None:
        """Tests list_posts Lambda handler."""
        correlation_id = generate_correlation_id()
        event: Optional[Dict[str, Any]] = None
        context: Optional[Any] = None
        try:
            log_info("Invoking list_posts", correlation_id)
            res = list_posts(event, context)
            self.assertEqual(200, res['statusCode'])
            # Body might be JSON string or list, handle both cases
            body = res['body']
            if isinstance(body, str):
                posts = json.loads(body)
            else:
                posts = body
            self.assertTrue(isinstance(posts, list) and len(posts) > 0)
            log_info(f"list_posts returned {len(posts)} posts", correlation_id)
        except Exception as e:
            log_error(f"Exception in test_list_posts: {e}", correlation_id)
            self.fail(f"Exception occurred: {e}")

    def test_get_post(self) -> None:
        """Tests get_post Lambda handler with input validation."""
        correlation_id = generate_correlation_id()
        event: Dict[str, Any] = {'pathParameters': {'id': "1"}}
        context: Optional[Any] = None

        # Validate input
        post_id = event.get('pathParameters', {}).get('id')
        if not (post_id and is_int(post_id)):
            self.fail("Invalid input for post ID.")

        try:
            log_info(f"Invoking get_post with id={post_id}", correlation_id)
            res = get_post(event, context)
            self.assertEqual(200, res['statusCode'])

            body = res.get('body', '{}')
            post = json.loads(body)
            self.assertEqual(int(post_id), post.get('id'))
            self.assertEqual(
                "sunt aut facere repellat provident occaecati excepturi optio reprehenderit",
                post.get('title')
            )
            log_info(f"get_post returned post: {post}", correlation_id)
        except Exception as e:
            log_error(f"Exception in test_get_post: {e}", correlation_id)
            self.fail(f"Exception occurred: {e}")

if __name__ == '__main__':
    unittest.main()