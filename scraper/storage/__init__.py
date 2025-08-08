"""
Storage utilities for scraped content.

Provides JSON-based storage capabilities with proper formatting,
validation, and incremental update support.
"""

from .json_storage import JSONStorage

__all__ = ["JSONStorage"]
