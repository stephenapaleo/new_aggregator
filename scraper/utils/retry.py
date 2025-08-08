"""
Retry logic utilities for handling transient failures.

Implements exponential backoff and configurable retry strategies
for robust error handling in web scraping operations.
"""

import asyncio
import random
import time
from typing import Callable, Any, Optional, Type, Tuple, Union
from functools import wraps
from loguru import logger
import aiohttp
import requests


class RetryHandler:
    """
    Configurable retry handler with exponential backoff.
    
    Handles both synchronous and asynchronous operations with
    intelligent retry logic for different types of failures.
    """
    
    def __init__(
        self,
        max_retries: int = 3,
        base_delay: float = 1.0,
        exponential_base: float = 2.0,
        max_delay: float = 60.0,
        jitter: bool = True
    ):
        """
        Initialize retry handler.
        
        Args:
            max_retries: Maximum number of retry attempts
            base_delay: Base delay in seconds before first retry
            exponential_base: Multiplier for exponential backoff
            max_delay: Maximum delay between retries
            jitter: Add random jitter to delays to avoid thundering herd
        """
        self.max_retries = max_retries
        self.base_delay = base_delay
        self.exponential_base = exponential_base
        self.max_delay = max_delay
        self.jitter = jitter
        
        # Define which exceptions should trigger retries
        self.retryable_exceptions = (
            ConnectionError,
            TimeoutError,
            aiohttp.ClientTimeout,
            aiohttp.ClientConnectionError,
            aiohttp.ServerTimeoutError,
            requests.ConnectionError,
            requests.Timeout,
            requests.HTTPError
        )
    
    def _calculate_delay(self, attempt: int) -> float:
        """Calculate delay for given attempt number."""
        delay = self.base_delay * (self.exponential_base ** attempt)
        delay = min(delay, self.max_delay)
        
        if self.jitter:
            # Add ±25% jitter
            jitter_amount = delay * 0.25
            delay += random.uniform(-jitter_amount, jitter_amount)
        
        return max(0, delay)
    
    def _should_retry(self, exception: Exception, attempt: int) -> bool:
        """Determine if an exception should trigger a retry."""
        if attempt >= self.max_retries:
            return False
        
        # Always retry on network-related exceptions
        if isinstance(exception, self.retryable_exceptions):
            return True
        
        # Retry on specific HTTP status codes
        if hasattr(exception, 'response'):
            status_code = getattr(exception.response, 'status_code', None)
            if status_code in [429, 502, 503, 504]:  # Rate limit, bad gateway, service unavailable, gateway timeout
                return True
        
        return False
    
    async def retry_async(
        self,
        func: Callable,
        *args,
        **kwargs
    ) -> Any:
        """
        Execute async function with retry logic.
        
        Args:
            func: Async function to execute
            *args: Positional arguments for function
            **kwargs: Keyword arguments for function
            
        Returns:
            Function result
            
        Raises:
            Last exception if all retries exhausted
        """
        last_exception = None
        
        for attempt in range(self.max_retries + 1):
            try:
                result = await func(*args, **kwargs)
                if attempt > 0:
                    logger.info(f"Retry successful after {attempt} attempts")
                return result
                
            except Exception as e:
                last_exception = e
                
                if not self._should_retry(e, attempt):
                    logger.error(f"Non-retryable error or max retries reached: {e}")
                    break
                
                if attempt < self.max_retries:
                    delay = self._calculate_delay(attempt)
                    logger.warning(f"Attempt {attempt + 1} failed: {e}. Retrying in {delay:.2f}s")
                    await asyncio.sleep(delay)
                else:
                    logger.error(f"All {self.max_retries} retry attempts exhausted")
        
        raise last_exception
    
    def retry_sync(
        self,
        func: Callable,
        *args,
        **kwargs
    ) -> Any:
        """
        Execute sync function with retry logic.
        
        Args:
            func: Function to execute
            *args: Positional arguments for function
            **kwargs: Keyword arguments for function
            
        Returns:
            Function result
            
        Raises:
            Last exception if all retries exhausted
        """
        last_exception = None
        
        for attempt in range(self.max_retries + 1):
            try:
                result = func(*args, **kwargs)
                if attempt > 0:
                    logger.info(f"Retry successful after {attempt} attempts")
                return result
                
            except Exception as e:
                last_exception = e
                
                if not self._should_retry(e, attempt):
                    logger.error(f"Non-retryable error or max retries reached: {e}")
                    break
                
                if attempt < self.max_retries:
                    delay = self._calculate_delay(attempt)
                    logger.warning(f"Attempt {attempt + 1} failed: {e}. Retrying in {delay:.2f}s")
                    time.sleep(delay)
                else:
                    logger.error(f"All {self.max_retries} retry attempts exhausted")
        
        raise last_exception


def retry_on_failure(
    max_retries: int = 3,
    base_delay: float = 1.0,
    exponential_base: float = 2.0,
    max_delay: float = 60.0,
    jitter: bool = True
):
    """
    Decorator for adding retry logic to functions.
    
    Args:
        max_retries: Maximum number of retry attempts
        base_delay: Base delay in seconds
        exponential_base: Exponential backoff multiplier
        max_delay: Maximum delay between retries
        jitter: Add random jitter to delays
    """
    def decorator(func):
        retry_handler = RetryHandler(
            max_retries=max_retries,
            base_delay=base_delay,
            exponential_base=exponential_base,
            max_delay=max_delay,
            jitter=jitter
        )
        
        if asyncio.iscoroutinefunction(func):
            @wraps(func)
            async def async_wrapper(*args, **kwargs):
                return await retry_handler.retry_async(func, *args, **kwargs)
            return async_wrapper
        else:
            @wraps(func)
            def sync_wrapper(*args, **kwargs):
                return retry_handler.retry_sync(func, *args, **kwargs)
            return sync_wrapper
    
    return decorator
