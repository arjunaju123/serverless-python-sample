import unittest
import json
import logging
import uuid
from typing import Optional, Dict, Any
from handler import list_posts, get_post

try:
    import boto3
    from botocore.exceptions import BotoCoreError, ClientError
except ImportError:
    boto3 = None

# Configure global structured logging
logger = logging.getLogger("TestHandler")
logger.setLevel(logging.INFO)
handler = logging.StreamHandler()
formatter = logging.Formatter(
    '{"timestamp":"%(asctime)s","level":"%(levelname)s","correlation_id":"%(correlation_id)s","message":"%(message)s"}'
)
handler.setFormatter(formatter)
logger.addHandler(handler)

def log_with_correlation_id(message: str, correlation_id: str, level: int = logging.INFO) -> None:
    extra = {'correlation_id': correlation_id}
    logger.log(level, message, extra=extra)

def get_correlation_id() -> str:
    return str(uuid.uuid4())

def validate_post_id(post_id: Any) -> Optional[int]:
    """ Validate and sanitize input post id """
    if not isinstance(post_id, str):
        return None
    if not post_id.isdigit():
        return None
    try:
        val = int(post_id)
        if val < 1:
            return None
        return val
    except Exception:
        return None

# Observability helpers
def emit_metric(name: str, value: int, correlation_id: str) -> None:
    # Placeholder for actual metrics compliance (ex: CloudWatch PutMetricData)
    logger.info(f'EMIT_METRIC | name={name} value={value}', extra={'correlation_id': correlation_id})

def trace_step(step: str, correlation_id: str) -> None:
    logger.debug(f'TRACE_STEP | step={step}', extra={'correlation_id': correlation_id})


class TestHandler(unittest.TestCase):
    """Tests handler methods with enhanced logging, error handling, and validation."""

    def test_list_posts(self) -> None:
        correlation_id = get_correlation_id()
        try:
            trace_step('test_list_posts_start', correlation_id)
            # Simulate connection pool cold start optimization:
            if boto3:
                try:
                    # Example: test resource creation
                    dynamodb = boto3.resource('dynamodb')
                    tables = list(dynamodb.tables.all())
                    emit_metric('DynamoDBTablesFetched', len(tables), correlation_id)
                except (BotoCoreError, ClientError) as err:
                    log_with_correlation_id(f'Boto3 error: {err}', correlation_id, logging.ERROR)
                    self.fail(f'DynamoDB error: {err}')
            res: Dict[str, Any] = list_posts(None, None)
            self.assertEqual(200, res.get('statusCode'))
            self.assertTrue(len(res.get('body', '')) > 0)
            log_with_correlation_id("list_posts test passed", correlation_id)
        except Exception as exc:
            log_with_correlation_id(f'Exception in test_list_posts: {exc}', correlation_id, logging.ERROR)
            self.fail(f'Exception in test_list_posts: {exc}')
        finally:
            trace_step('test_list_posts_end', correlation_id)

    def test_get_post(self) -> None:
        correlation_id = get_correlation_id()
        try:
            trace_step('test_get_post_start', correlation_id)
            raw_id = "1"
            valid_id = validate_post_id(raw_id)
            if not valid_id:
                log_with_correlation_id(f'Invalid post id: {raw_id}', correlation_id, logging.ERROR)
                self.fail(f'Invalid post id: {raw_id}')

            event: Dict[str, Any] = {
                'pathParameters': {
                    'id': raw_id
                }
            }
            res: Dict[str, Any] = get_post(event, None)
            self.assertEqual(200, res.get('statusCode'))

            try:
                post: Dict[str, Any] = json.loads(res.get('body', '{}'))
            except json.JSONDecodeError as jerr:
                log_with_correlation_id(f'JSON decode error: {jerr}', correlation_id, logging.ERROR)
                self.fail(f'JSON decode error: {jerr}')

            self.assertEqual(valid_id, post.get('id'))
            self.assertEqual(
                "sunt aut facere repellat provident occaecati excepturi optio reprehenderit",
                post.get('title')
            )
            emit_metric('PostValidated', 1, correlation_id)
            log_with_correlation_id("get_post test passed", correlation_id)
        except Exception as exc:
            log_with_correlation_id(f'Exception in test_get_post: {exc}', correlation_id, logging.ERROR)
            self.fail(f'Exception in test_get_post: {exc}')
        finally:
            trace_step('test_get_post_end', correlation_id)

    def tearDown(self) -> None:
        # Resource cleanup - connections, clients, etc.
        # (None in this context, but adjust as needed)
        correlation_id = get_correlation_id()
        log_with_correlation_id("tearDown called", correlation_id, logging.DEBUG)

if __name__ == '__main__':
    unittest.main()