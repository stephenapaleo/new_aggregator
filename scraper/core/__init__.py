"""
Core scraping functionality package.

Contains the main scraping implementations for websites and RSS feeds,
along with content processing utilities.
"""

from .base_scraper import BaseScraper, ScrapedContent
from .web_scraper import WebScraper
from .rss_scraper import RSSReader
from .content_processor import ContentProcessor

__all__ = [
    "BaseScraper",
    "ScrapedContent",
    "WebScraper",
    "RSSReader",
    "ContentProcessor"
]
