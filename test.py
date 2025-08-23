import unittest
import json
import logging
import uuid
import boto3
from typing import Any, Dict, Optional
from botocore.exceptions import ClientError
from handler import list_posts, get_post

# Configure structured logging format
logging.basicConfig(
    format="%(asctime)s %(levelname)s %(correlation_id)s %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

class Metrics:
    """Simple metrics collection"""
    list_posts_calls = 0
    get_post_calls = 0

def generate_correlation_id() -> str:
    return str(uuid.uuid4())

def validate_post_id(post_id: Any) -> Optional[int]:
    try:
        post_id_int = int(post_id)
        if post_id_int < 0:
            raise ValueError("Post ID must be non-negative")
        return post_id_int
    except (ValueError, TypeError):
        logger.warning(f"Invalid post id provided: {post_id}", extra={"correlation_id": "input-validation"})
        return None

def safe_invoke_lambda(fn, *args, correlation_id: str = "") -> Dict[str, Any]:
    try:
        return fn(*args)
    except ClientError as e:
        logger.error(f"boto3 client error: {e}", extra={"correlation_id": correlation_id})
        return {
            "statusCode": 500,
            "body": json.dumps({"error": "AWS SDK error", "message": str(e)}),
        }
    except Exception as e:
        logger.error(f"Exception in handler: {e}", extra={"correlation_id": correlation_id})
        return {
            "statusCode": 500,
            "body": json.dumps({"error": "Internal server error", "message": str(e)}),
        }

class TestHandler(unittest.TestCase):
    """Tests handler methods with best practices"""

    def setUp(self):
        self.correlation_id = generate_correlation_id()

    def test_list_posts(self):
        """Tests list_posts with error handling and metrics"""
        Metrics.list_posts_calls += 1
        logger.info("Starting test_list_posts", extra={"correlation_id": self.correlation_id})
        res: Dict[str, Any] = safe_invoke_lambda(list_posts, None, None, correlation_id=self.correlation_id)

        self.assertEqual(200, res.get('statusCode'))
        # Defensive: Ensure body is JSON or string-list
        try:
            body = res.get('body', "")
            posts = json.loads(body) if isinstance(body, str) else body
        except json.JSONDecodeError:
            self.fail("Response body is not valid JSON")
        self.assertTrue(isinstance(posts, list) and len(posts) > 0)
        logger.info(f"Completed test_list_posts", extra={"correlation_id": self.correlation_id})

    def test_get_post(self):
        """Tests get_post with input validation, tracing, and error handling"""
        Metrics.get_post_calls += 1
        logger.info("Starting test_get_post", extra={"correlation_id": self.correlation_id})
        mock_event: Dict[str, Any] = {
            "pathParameters": {
                "id": "1"
            }
        }
        # Input validation
        post_id_raw = mock_event.get("pathParameters", {}).get("id")
        post_id = validate_post_id(post_id_raw)
        self.assertIsNotNone(post_id, "Post ID failed validation")

        res: Dict[str, Any] = safe_invoke_lambda(get_post, mock_event, None, correlation_id=self.correlation_id)
        self.assertEqual(200, res.get('statusCode'))

        body = res.get('body', "")
        try:
            post = json.loads(body) if isinstance(body, str) else body
        except json.JSONDecodeError:
            self.fail("Response body is not valid JSON in get_post")

        self.assertEqual(1, post.get('id'))
        self.assertEqual(
            "sunt aut facere repellat provident occaecati excepturi optio reprehenderit",
            post.get('title')
        )
        logger.info(f"Completed test_get_post", extra={"correlation_id": self.correlation_id})

    @classmethod
    def tearDownClass(cls):
        logger.info(
            f"Tests complete. list_posts_calls={Metrics.list_posts_calls} get_post_calls={Metrics.get_post_calls}",
            extra={"correlation_id": "summary"}
        )

if __name__ == '__main__':
    unittest.main()