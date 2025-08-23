import unittest
import json
import logging
import uuid
from typing import Any, Dict
from handler import list_posts, get_post

# Configure structured logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s %(levelname)s %(correlation_id)s %(message)s'
)

def get_correlation_id() -> str:
    """Generate a unique correlation ID for tracing"""
    return str(uuid.uuid4())

def log_with_correlation(msg: str, correlation_id: str, level: str = "info") -> None:
    logger = logging.getLogger()
    extra = {'correlation_id': correlation_id}
    if level == "info":
        logger.info(msg, extra=extra)
    elif level == "error":
        logger.error(msg, extra=extra)
    elif level == "warning":
        logger.warning(msg, extra=extra)
    else:
        logger.debug(msg, extra=extra)

class TestHandler(unittest.TestCase):
    """ Tests handler methods """

    def setUp(self) -> None:
        self.correlation_id = get_correlation_id()
        log_with_correlation(f"Starting test case with correlation_id={self.correlation_id}", self.correlation_id)

    def tearDown(self) -> None:
        log_with_correlation(f"Finished test case with correlation_id={self.correlation_id}", self.correlation_id)

    def test_list_posts(self) -> None:
        """ Tests list_posts """
        try:
            log_with_correlation("Calling list_posts handler", self.correlation_id)
            res: Dict[str, Any] = list_posts({
                "requestContext": {"correlationId": self.correlation_id}
            }, None)

            status_code = res.get('statusCode')
            body = res.get('body', '')

            self.assertEqual(200, status_code, f"Expected status code 200, got {status_code}")
            self.assertTrue(len(body) > 0, "Response body is empty")
            log_with_correlation("list_posts successful", self.correlation_id)
        except Exception as ex:
            log_with_correlation(f"Exception in test_list_posts: {ex}", self.correlation_id, level="error")
            self.fail(f"Exception in test_list_posts: {ex}")

    def test_get_post(self) -> None:
        """ Tests get_post """
        try:
            event = {
                "pathParameters": {},
                "requestContext": {"correlationId": self.correlation_id}
            }
            post_id = "1"
            if not post_id.isdigit() or int(post_id) < 1:
                log_with_correlation(f"Invalid post_id: {post_id}", self.correlation_id, level="error")
                self.fail(f"Invalid post_id: {post_id}")

            event['pathParameters']['id'] = post_id
            log_with_correlation(f"Calling get_post handler with id={post_id}", self.correlation_id)

            res: Dict[str, Any] = get_post(event, None)

            status_code = res.get('statusCode')
            body: str = res.get('body', '{}')

            self.assertEqual(200, status_code, f"Expected status code 200, got {status_code}")
            post = json.loads(body)

            # Input validation and security
            self.assertIsInstance(post, dict, "Post response is not a dictionary")
            self.assertEqual(int(post_id), post.get('id'), f"Expected post id {post_id}, got {post.get('id')}")
            title = post.get('title', '')
            expected_title = "sunt aut facere repellat provident occaecati excepturi optio reprehenderit"
            self.assertEqual(expected_title, title, f"Expected title does not match actual title")

            log_with_correlation("get_post successful", self.correlation_id)
        except json.JSONDecodeError as jde:
            log_with_correlation(f"JSON decode error: {jde}", self.correlation_id, level="error")
            self.fail(f"JSON decode error: {jde}")
        except Exception as ex:
            log_with_correlation(f"Exception in test_get_post: {ex}", self.correlation_id, level="error")
            self.fail(f"Exception in test_get_post: {ex}")

if __name__ == '__main__':
    unittest.main()