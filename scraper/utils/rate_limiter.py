"""
Rate limiting utilities for respectful web scraping.

Implements configurable rate limiting with per-domain tracking
and async support for concurrent operations.
"""

import asyncio
import time
from collections import defaultdict
from typing import Dict, Optional, Any
from urllib.parse import urlparse
from loguru import logger


class RateLimiter:
    """
    Rate limiter with per-domain tracking and async support.
    
    Ensures respectful scraping by enforcing delays between requests
    to the same domain.
    """
    
    def __init__(self, default_delay: float = 1.0):
        """
        Initialize rate limiter.
        
        Args:
            default_delay: Default delay in seconds between requests
        """
        self.default_delay = default_delay
        self.last_request_times: Dict[str, float] = defaultdict(float)
        self.domain_delays: Dict[str, float] = {}
        self._lock = asyncio.Lock()
    
    def set_domain_delay(self, domain: str, delay: float):
        """Set custom delay for specific domain."""
        self.domain_delays[domain] = delay
        logger.debug(f"Set rate limit for {domain}: {delay}s")
    
    def _get_domain(self, url: str) -> str:
        """Extract domain from URL."""
        try:
            parsed = urlparse(url)
            return parsed.netloc.lower()
        except Exception:
            return "unknown"
    
    def _get_delay_for_domain(self, domain: str) -> float:
        """Get the configured delay for a domain."""
        return self.domain_delays.get(domain, self.default_delay)
    
    async def wait_if_needed(self, url: str, custom_delay: Optional[float] = None):
        """
        Wait if necessary to respect rate limits.
        
        Args:
            url: URL being requested
            custom_delay: Override delay for this specific request
        """
        domain = self._get_domain(url)
        delay = custom_delay or self._get_delay_for_domain(domain)
        
        async with self._lock:
            current_time = time.time()
            last_request = self.last_request_times[domain]
            time_since_last = current_time - last_request
            
            if time_since_last < delay:
                wait_time = delay - time_since_last
                logger.debug(f"Rate limiting {domain}: waiting {wait_time:.2f}s")
                await asyncio.sleep(wait_time)
                current_time = time.time()
            
            self.last_request_times[domain] = current_time
    
    def wait_if_needed_sync(self, url: str, custom_delay: Optional[float] = None):
        """
        Synchronous version of wait_if_needed.
        
        Args:
            url: URL being requested  
            custom_delay: Override delay for this specific request
        """
        domain = self._get_domain(url)
        delay = custom_delay or self._get_delay_for_domain(domain)
        
        current_time = time.time()
        last_request = self.last_request_times[domain]
        time_since_last = current_time - last_request
        
        if time_since_last < delay:
            wait_time = delay - time_since_last
            logger.debug(f"Rate limiting {domain}: waiting {wait_time:.2f}s")
            time.sleep(wait_time)
            current_time = time.time()
        
        self.last_request_times[domain] = current_time
    
    def get_stats(self) -> Dict[str, Any]:
        """Get rate limiting statistics."""
        return {
            'domains_tracked': len(self.last_request_times),
            'custom_delays': dict(self.domain_delays),
            'default_delay': self.default_delay
        }
