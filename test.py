import unittest
import json
import logging
import uuid
import time
from typing import Any, Dict, Optional
from handler import list_posts, get_post

# Set up structured logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s %(levelname)s %(name)s %(correlation_id)s %(message)s',
)
logger = logging.getLogger("TestHandler")


def get_correlation_id() -> str:
    return str(uuid.uuid4())


def sanitize_post_id(post_id: Any) -> Optional[int]:
    try:
        pid = int(post_id)
        if pid <= 0:
            return None
        return pid
    except (ValueError, TypeError):
        return None


class CustomTestResult(unittest.TextTestResult):
    def startTest(self, test):
        self._correlation_id = get_correlation_id()
        logger.info(
            f"Starting test: {test}", extra={'correlation_id': self._correlation_id}
        )
        self._start_time = time.time()
        super().startTest(test)

    def stopTest(self, test):
        duration = time.time() - self._start_time
        logger.info(
            f"Finished test: {test} in {duration:.4f}s", extra={'correlation_id': self._correlation_id}
        )
        super().stopTest(test)

    def addError(self, test, err):
        logger.error(
            f"Error in test: {test} - {err}", extra={'correlation_id': self._correlation_id}
        )
        super().addError(test, err)

    def addFailure(self, test, err):
        logger.error(
            f"Failure in test: {test} - {err}", extra={'correlation_id': self._correlation_id}
        )
        super().addFailure(test, err)


class TestHandler(unittest.TestCase):
    """Tests handler methods with enhanced error handling, logging, validation, and observability"""

    correlation_id: str

    def setUp(self) -> None:
        self.correlation_id = get_correlation_id()
        logger.info("Setting up test case",
                    extra={'correlation_id': self.correlation_id})

    def tearDown(self) -> None:
        logger.info("Tearing down test case",
                    extra={'correlation_id': self.correlation_id})

    def test_list_posts(self) -> None:
        """Tests list_posts with metrics, error handling, tracing"""
        start_time = time.time()
        try:
            event: Optional[Dict[str, Any]] = None
            context: Optional[Any] = None
            logger.info("Invoking list_posts Lambda",
                        extra={'correlation_id': self.correlation_id})
            res = list_posts(event, context)
            self.assertEqual(200, res['statusCode'], "Expected statusCode 200")
            self.assertIn('body', res, "Missing 'body' in response")

            body = res['body']
            if isinstance(body, str):
                posts = json.loads(body)
            else:
                posts = body

            self.assertTrue(len(posts) > 0, "Posts should not be empty")

            logger.info(
                f"test_list_posts success, returned {len(posts)} posts",
                extra={'correlation_id': self.correlation_id}
            )
        except AssertionError as ae:
            logger.error(
                f"AssertionError in test_list_posts: {ae}",
                extra={'correlation_id': self.correlation_id}
            )
            raise
        except Exception as ex:
            logger.exception(
                f"Exception in test_list_posts: {ex}",
                extra={'correlation_id': self.correlation_id}
            )
            self.fail(f"Exception in test_list_posts: {ex}")
        finally:
            duration = time.time() - start_time
            logger.info(
                f"test_list_posts duration: {duration:.4f}s",
                extra={'correlation_id': self.correlation_id}
            )

    def test_get_post(self) -> None:
        """Tests get_post with validation, error handling, metrics, tracing"""
        start_time = time.time()
        try:
            raw_post_id: str = "1"
            post_id = sanitize_post_id(raw_post_id)
            self.assertIsNotNone(post_id, "Invalid sanitized post id")
            event: Dict[str, Any] = {
                "pathParameters": {"id": str(post_id)}
            }
            context: Optional[Any] = None
            logger.info("Invoking get_post Lambda",
                        extra={'correlation_id': self.correlation_id})

            res = get_post(event, context)
            self.assertEqual(200, res['statusCode'], "Expected statusCode 200")
            self.assertIn('body', res, "Missing 'body' in response")

            post = json.loads(res['body'])
            self.assertEqual(
                post_id, post.get('id'),
                f"Expected post id {post_id}, got {post.get('id')}"
            )
            self.assertIsInstance(post.get('title'), str)
            self.assertEqual(
                "sunt aut facere repellat provident occaecati excepturi optio reprehenderit",
                post.get('title'),
                "Title does not match expected value"
            )

            logger.info(
                f"test_get_post success, returned post id {post.get('id')}",
                extra={'correlation_id': self.correlation_id}
            )
        except AssertionError as ae:
            logger.error(
                f"AssertionError in test_get_post: {ae}",
                extra={'correlation_id': self.correlation_id}
            )
            raise
        except Exception as ex:
            logger.exception(
                f"Exception in test_get_post: {ex}",
                extra={'correlation_id': self.correlation_id}
            )
            self.fail(f"Exception in test_get_post: {ex}")
        finally:
            duration = time.time() - start_time
            logger.info(
                f"test_get_post duration: {duration:.4f}s",
                extra={'correlation_id': self.correlation_id}
            )


def run_tests() -> None:
    suite = unittest.TestLoader().loadTestsFromTestCase(TestHandler)
    runner = unittest.TextTestRunner(
        verbosity=2,
        resultclass=CustomTestResult
    )
    runner.run(suite)


if __name__ == '__main__':
    run_tests()