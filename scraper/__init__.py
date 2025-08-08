"""
Web Scraper and RSS Feed Reader Package

A comprehensive Python package for scraping websites and processing RSS feeds
with robust error handling, rate limiting, and JSON storage capabilities.
"""

__version__ = "1.0.0"
__author__ = "NewsThingScraper"

from .core.web_scraper import WebScraper
from .core.rss_scraper import RSSReader
from .core.content_processor import ContentProcessor
from .storage.json_storage import JSONStorage
from .config.settings import ScraperConfig

__all__ = [
    "WebScraper",
    "RSSReader", 
    "ContentProcessor",
    "JSONStorage",
    "ScraperConfig"
]
