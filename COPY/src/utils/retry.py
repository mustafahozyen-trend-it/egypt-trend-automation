"""Retry utilities with exponential backoff."""

from __future__ import annotations

import asyncio
import functools
import logging
import random
from typing import Any, Callable, Optional, Type

logger = logging.getLogger(__name__)


class RetryExhaustedError(Exception):
    """Raised when all retry attempts have been exhausted."""

    def __init__(self, attempts: int, last_error: Exception):
        self.attempts = attempts
        self.last_error = last_error
        super().__init__(
            f"All {attempts} retry attempts exhausted. Last error: {last_error}"
        )


def retry_async(
    max_attempts: int = 3,
    base_delay: float = 5.0,
    max_delay: float = 60.0,
    exponential: bool = True,
    exceptions: tuple[Type[Exception], ...] = (Exception,),
    on_retry: Optional[Callable] = None,
) -> Callable:
    """Decorator for async functions with retry logic.

    Args:
        max_attempts: Maximum number of attempts.
        base_delay: Base delay between retries in seconds.
        max_delay: Maximum delay between retries.
        exponential: Use exponential backoff.
        exceptions: Tuple of exception types to catch.
        on_retry: Optional callback called on each retry with (attempt, error).
    """

    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            last_error: Optional[Exception] = None
            for attempt in range(1, max_attempts + 1):
                try:
                    return await func(*args, **kwargs)
                except exceptions as e:
                    last_error = e
                    if attempt == max_attempts:
                        logger.error(
                            f"[Retry] {func.__name__} failed after {max_attempts} "
                            f"attempts: {e}"
                        )
                        raise RetryExhaustedError(max_attempts, e) from e

                    # Calculate delay
                    if exponential:
                        delay = min(
                            base_delay * (2 ** (attempt - 1)) + random.uniform(0, 1),
                            max_delay,
                        )
                    else:
                        delay = base_delay

                    logger.warning(
                        f"[Retry] {func.__name__} attempt {attempt}/{max_attempts} "
                        f"failed: {e}. Retrying in {delay:.1f}s..."
                    )

                    if on_retry:
                        on_retry(attempt, e)

                    await asyncio.sleep(delay)

            raise RetryExhaustedError(max_attempts, last_error)  # type: ignore

        return wrapper

    return decorator


def retry_sync(
    max_attempts: int = 3,
    base_delay: float = 5.0,
    max_delay: float = 60.0,
    exponential: bool = True,
    exceptions: tuple[Type[Exception], ...] = (Exception,),
) -> Callable:
    """Decorator for sync functions with retry logic."""

    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            import time

            last_error: Optional[Exception] = None
            for attempt in range(1, max_attempts + 1):
                try:
                    return func(*args, **kwargs)
                except exceptions as e:
                    last_error = e
                    if attempt == max_attempts:
                        raise RetryExhaustedError(max_attempts, e) from e

                    if exponential:
                        delay = min(
                            base_delay * (2 ** (attempt - 1)) + random.uniform(0, 1),
                            max_delay,
                        )
                    else:
                        delay = base_delay

                    logger.warning(
                        f"[Retry] {func.__name__} attempt {attempt}/{max_attempts} "
                        f"failed: {e}. Retrying in {delay:.1f}s..."
                    )
                    time.sleep(delay)

            raise RetryExhaustedError(max_attempts, last_error)  # type: ignore

        return wrapper

    return decorator


async def retry_with_fallback(
    primary_fn: Callable,
    fallback_fn: Callable,
    max_attempts: int = 3,
    base_delay: float = 5.0,
) -> Any:
    """Try primary function with retries, then fall back to fallback function.

    Args:
        primary_fn: Primary async callable to try.
        fallback_fn: Fallback async callable if primary exhausts retries.
        max_attempts: Max attempts for primary function.
        base_delay: Base delay between retries.

    Returns:
        Result from either primary or fallback function.
    """
    last_error: Optional[Exception] = None
    for attempt in range(1, max_attempts + 1):
        try:
            return await primary_fn()
        except Exception as e:
            last_error = e
            if attempt < max_attempts:
                delay = min(base_delay * (2 ** (attempt - 1)), 60.0)
                logger.warning(
                    f"[Retry] Primary attempt {attempt}/{max_attempts} failed: {e}. "
                    f"Retrying in {delay:.1f}s..."
                )
                await asyncio.sleep(delay)

    logger.warning(
        f"[Fallback] Primary function exhausted {max_attempts} attempts. "
        f"Last error: {last_error}. Trying fallback..."
    )
    return await fallback_fn()
