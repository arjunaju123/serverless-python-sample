import unittest
import json
import logging
import uuid
from typing import Any, Dict
from handler import list_posts, get_post

try:
    import boto3
    from botocore.exceptions import BotoCoreError, ClientError
except ImportError:
    boto3 = None

# Configure structured logger
logger = logging.getLogger("TestHandler")
logging.basicConfig(
    format="%(asctime)s %(levelname)s %(name)s %(correlation_id)s %(message)s",
    level=logging.INFO,
)

def set_correlation_id() -> str:
    correlation_id = str(uuid.uuid4())
    for handler in logging.getLogger().handlers:
        handler.addFilter(lambda record: setattr(record, 'correlation_id', correlation_id) or True)
    return correlation_id

class TestHandler(unittest.TestCase):
    """Tests handler methods with best practices."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.correlation_id = set_correlation_id()
        logger.info(f"[Test setup] Initializing resources", extra={'correlation_id': cls.correlation_id})
        cls.boto_session = None
        if boto3 is not None:
            try:
                cls.boto_session = boto3.Session()
                logger.info("[AWS SDK] boto3 session initialized", extra={'correlation_id': cls.correlation_id})
            except (BotoCoreError, ClientError) as e:
                logger.error(f"[AWS SDK Error] Failed to init boto3 session: {e}", extra={'correlation_id': cls.correlation_id})

    @classmethod
    def tearDownClass(cls) -> None:
        logger.info(f"[Test shutdown] Tearing down resources", extra={'correlation_id': cls.correlation_id})
        cls.boto_session = None

    def test_list_posts(self) -> None:
        """Tests list_posts Lambda handler pattern with improved validation and logging."""
        correlation_id = set_correlation_id()
        logger.info("[Test] Invoking list_posts", extra={'correlation_id': correlation_id})
        try:
            res: Dict[str, Any] = list_posts(None, None)
            self.assertEqual(200, res.get('statusCode'), f"Expected status 200, got {res.get('statusCode')}")
            # Validate body content is valid JSON
            try:
                posts = json.loads(res['body'])
                self.assertTrue(len(posts) > 0, "Posts list should not be empty")
            except (json.JSONDecodeError, TypeError) as e:
                logger.error(f"[Validation Error] Could not decode posts: {e}", extra={'correlation_id': correlation_id})
                self.fail("Invalid posts body")
            logger.info("[Test] list_posts passed", extra={'correlation_id': correlation_id})
        except Exception as exc:
            logger.exception(f"[Error] list_posts failed: {exc}", extra={'correlation_id': correlation_id})
            self.fail(f"Exception in list_posts: {exc}")

    def test_get_post(self) -> None:
        """Tests get_post Lambda handler with input validation, logging and tracing."""
        correlation_id = set_correlation_id()
        logger.info("[Test] Invoking get_post", extra={'correlation_id': correlation_id})
        try:
            event: Dict[str, Any] = {'pathParameters': {}}
            # Input validation: ensure only digits, and sanitize input type
            post_id: str = "1"
            if not post_id.isdigit():
                logger.error("[Security] Invalid post id format", extra={'correlation_id': correlation_id})
                self.fail("Post id must be numeric")

            event['pathParameters']['id'] = post_id
            res: Dict[str, Any] = get_post(event, None)

            self.assertEqual(200, res.get('statusCode'), f"Expected status 200, got {res.get('statusCode')}")
            try:
                post = json.loads(res['body'])
            except (json.JSONDecodeError, TypeError) as e:
                logger.error(f"[Validation Error] Could not decode post: {e}", extra={'correlation_id': correlation_id})
                self.fail("Invalid post body")
            self.assertEqual(int(post_id), post.get('id'), f"Expected id {post_id}, got {post.get('id')}")
            self.assertEqual(
                "sunt aut facere repellat provident occaecati excepturi optio reprehenderit",
                post.get('title'),
                "Post title did not match expected test value"
            )
            # Observability: log test metric
            logger.info("[Metrics] test_get_post executed successfully", extra={'correlation_id': correlation_id})
        except Exception as exc:
            logger.exception(f"[Error] get_post failed: {exc}", extra={'correlation_id': correlation_id})
            self.fail(f"Exception in get_post: {exc}")

if __name__ == '__main__':
    unittest.main()