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

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)
handler_stream = logging.StreamHandler()
formatter = logging.Formatter(
    '{"time":"%(asctime)s","level":"%(levelname)s","correlation_id":"%(correlation_id)s","message":"%(message)s"}'
)
handler_stream.setFormatter(formatter)
logger.handlers = [handler_stream]


def log_with_correlation(message: str, correlation_id: str, level: str = 'info') -> None:
    extra = {'correlation_id': correlation_id}
    if level == 'error':
        logger.error(message, extra=extra)
    elif level == 'warning':
        logger.warning(message, extra=extra)
    else:
        logger.info(message, extra=extra)

def metric_count(name: str, value: int = 1, correlation_id: str = "") -> None:
    log_with_correlation(f"Metric|{name}|count|{value}", correlation_id)

def validate_post_id(post_id: Any) -> int:
    try:
        pid = int(post_id)
        if pid < 1:
            raise ValueError("Post ID must be positive")
        return pid
    except Exception:
        raise ValueError("Invalid post ID provided")

class TestHandler(unittest.TestCase):
    """Tests handler methods"""

    def setUp(self) -> None:
        self.correlation_id = str(uuid.uuid4())

    def test_list_posts(self) -> None:
        """Tests list_posts"""
        metric_count("test_list_posts_start", correlation_id=self.correlation_id)
        try:
            log_with_correlation("Invoking list_posts", self.correlation_id)
            res = list_posts(None, None)
            self.assertEqual(200, res['statusCode'], f"Expected status code 200, got {res['statusCode']}")
            try:
                body = res.get('body')
                if not body:
                    raise ValueError("Empty response body")
                if isinstance(body, str):
                    posts = json.loads(body)
                else:
                    posts = body
                self.assertTrue(len(posts) > 0, "Posts list is empty")
            except (json.JSONDecodeError, ValueError) as e:
                log_with_correlation(f"Failed to decode posts body: {e}", self.correlation_id, "error")
                self.fail(f"Posts body cannot be decoded: {e}")
        except Exception as ex:
            log_with_correlation(f"Unexpected error in list_posts: {ex}", self.correlation_id, "error")
            self.fail(f"list_posts threw exception: {ex}")
        finally:
            metric_count("test_list_posts_end", correlation_id=self.correlation_id)

    def test_get_post(self) -> None:
        """Tests get_post"""
        metric_count("test_get_post_start", correlation_id=self.correlation_id)
        try:
            post_id = "1"
            try:
                valid_post_id = validate_post_id(post_id)
            except ValueError as ve:
                log_with_correlation(f"Validation error: {ve}", self.correlation_id, "error")
                self.fail(f"Invalid post_id: {ve}")
                return
            event = {
                "pathParameters": {
                    "id": str(valid_post_id)
                },
                "requestContext": {
                    "requestId": self.correlation_id
                }
            }
            log_with_correlation(f"Invoking get_post with id {valid_post_id}", self.correlation_id)
            res = get_post(event, None)
            self.assertEqual(200, res['statusCode'], f"Expected status code 200, got {res['statusCode']}")
            try:
                post = json.loads(res['body'])
                self.assertEqual(valid_post_id, post['id'], f"Expected post id {valid_post_id}, got {post.get('id')}")
                expected_title = "sunt aut facere repellat provident occaecati excepturi optio reprehenderit"
                self.assertEqual(expected_title, post['title'], f"Expected title {expected_title}, got {post.get('title')}")
            except (json.JSONDecodeError, KeyError) as e:
                log_with_correlation(f"Failed to decode post body: {e}", self.correlation_id, "error")
                self.fail(f"Post body cannot be decoded: {e}")
        except Exception as ex:
            log_with_correlation(f"Unexpected error in get_post: {ex}", self.correlation_id, "error")
            self.fail(f"get_post threw exception: {ex}")
        finally:
            metric_count("test_get_post_end", correlation_id=self.correlation_id)

    @classmethod
    def tearDownClass(cls) -> None:
        if boto3:
            try:
                session = boto3.session.Session()
                log_with_correlation("Boto3 session closed", str(uuid.uuid4()))
            except (BotoCoreError, ClientError) as e:
                log_with_correlation(f"Boto3 cleanup error: {e}", str(uuid.uuid4()), "error")

if __name__ == '__main__':
    unittest.main()