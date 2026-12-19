import logging
from tenacity import RetryCallState, retry, stop_after_attempt, retry_if_exception
import httpx

logger = logging.getLogger(__name__)

DEFAULT_WAIT_SECONDS = 2.0
MAX_WAIT_SECONDS = 60.0

def _is_retryable(exc: BaseException) -> bool:
    if isinstance(exc, httpx.HTTPStatusError):
        return exc.response.status_code == 429 or exc.response.status_code >= 500
    return isinstance(exc, httpx.RequestError)

def _wait_seconds(retry_state: RetryCallState) -> float:
    exc = retry_state.outcome.exception()
    if isinstance(exc, httpx.HTTPStatusError):
        retry_after = exc.response.headers.get("Retry-After", "")
        if retry_after.isdigit():
            return min(float(retry_after), MAX_WAIT_SECONDS)
    return DEFAULT_WAIT_SECONDS

def with_retry():
    return retry(
        stop = stop_after_attempt(3),
        wait = _wait_seconds,
        retry = retry_if_exception(_is_retryable),
        reraise = True,
        before_sleep = lambda retry_state: logger.warning(
            f'Network error: {retry_state.outcome.exception()}. '
            f'Retrying in {retry_state.next_action.sleep}s. '
            f'Attempt {retry_state.attempt_number}'
        )
    )