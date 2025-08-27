import unittest
import json
import logging
import uuid
import os
from typing import Any, Dict, Optional

import boto3
from botocore.exceptions import ClientError, BotoCoreError

from handler import list_posts, get_post

# Performance: initialize logger and boto3 clients at module load
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

# Observability metric helper
def emit_metric(name: str, value: int = 1, correlation_id: Optional[str] = None):
    logger.info(f"Metric: {name} Value: {value} CorrelationId: {correlation_id}")

def get_correlation_id(event: Optional[Dict[str, Any]] = None) -> str:
    # Try to extract correlation id from headers, else generate new one
    if event:
        headers = event.get('headers', {})
        correlation_id = headers.get('X-Correlation-Id')
        if correlation_id:
            return correlation_id
    return str(uuid.uuid4())

def is_valid_post_id(post_id: Any) -> bool:
    try:
        pid = int(post_id)
        return 1 <= pid <= 10000  # Arbitrary sanity check
    except (ValueError, TypeError):
        return False

class TestHandler(unittest.TestCase):
    """
    Unit tests for handler methods with improved patterns and observability.
    """

    def setUp(self):
        # Can inject test event/context if needed
        self.test_correlation_id = str(uuid.uuid4())

    def test_list_posts(self):
        """Test list_posts endpoint with error handling, logging, and observability."""
        event = {
            'headers': {'X-Correlation-Id': self.test_correlation_id}
        }

        res = None
        try:
            emit_metric('TestListPostsInvoked', correlation_id=self.test_correlation_id)
            logger.info(f"[{self.test_correlation_id}] Invoking list_posts handler")
            res = list_posts(event, None)
            self.assertIsInstance(res, dict, "Handler did not return a dict")
            self.assertEqual(200, res.get('statusCode'), f"[{self.test_correlation_id}] Expected 200 but got {res.get('statusCode')}")
            self.assertIn('body', res)
            # Ensure the body is a valid JSON
            posts = json.loads(res['body'])
            self.assertTrue(isinstance(posts, list) and len(posts) > 0, "No posts returned")
        except Exception as e:
            logger.exception(f"[{self.test_correlation_id}] test_list_posts failed: {str(e)}")
            self.fail(f"Exception raised in test_list_posts: {e}")
        finally:
            emit_metric('TestListPostsCompleted', correlation_id=self.test_correlation_id)

    def test_get_post(self):
        """Test get_post endpoint with input validation, error handling, and observability."""
        post_id = "1"
        if not is_valid_post_id(post_id):
            self.fail(f"Invalid post ID provided: {post_id}")
        event = {
            'pathParameters': {'id': post_id},
            'headers': {'X-Correlation-Id': self.test_correlation_id}
        }

        res = None
        try:
            emit_metric('TestGetPostInvoked', correlation_id=self.test_correlation_id)
            logger.info(f"[{self.test_correlation_id}] Invoking get_post handler for id={post_id}")

            res = get_post(event, None)
            self.assertIsInstance(res, dict, "Handler did not return a dict")
            self.assertEqual(200, res.get('statusCode'), f"[{self.test_correlation_id}] Expected 200 but got {res.get('statusCode')}")
            self.assertIn('body', res)

            post = json.loads(res['body'])
            self.assertEqual(int(post_id), post.get('id'))
            expected_title = "sunt aut facere repellat provident occaecati excepturi optio reprehenderit"
            self.assertEqual(expected_title, post.get('title'))
        except Exception as e:
            logger.exception(f"[{self.test_correlation_id}] test_get_post failed: {str(e)}")
            self.fail(f"Exception raised in test_get_post: {e}")
        finally:
            emit_metric('TestGetPostCompleted', correlation_id=self.test_correlation_id)

if __name__ == '__main__':
    unittest.main()