"""
RSS feed reader implementation for parsing RSS/Atom feeds.

Provides comprehensive RSS feed parsing with support for different
feed formats, content extraction, and metadata processing.
"""

import asyncio
from datetime import datetime
from typing import List, Dict, Optional, Any
from urllib.parse import urljoin
from loguru import logger

import aiohttp
import feedparser
from bs4 import BeautifulSoup
from dateutil import parser as date_parser

from .base_scraper import BaseScraper, ScrapedContent
from .content_processor import ContentProcessor
from ..config.settings import ScraperConfig, SourceConfig
from ..utils.rate_limiter import RateLimiter
from ..utils.retry import RetryHandler
from ..utils.validators import URLValidator, ContentValidator


class RSSReader(BaseScraper):
    """
    RSS/Atom feed reader and parser.
    
    Handles various feed formats and extracts structured content
    with proper metadata and content processing.
    """
    
    def __init__(self, config: ScraperConfig):
        """Initialize RSS reader with configuration."""
        super().__init__(config)
        self.rate_limiter = RateLimiter(config.default_rate_limit)
        self.retry_handler = RetryHandler(
            max_retries=config.max_retries,
            base_delay=config.retry_delay,
            exponential_base=config.retry_exponential_base
        )
        self.content_processor = ContentProcessor(
            clean_html=config.clean_html,
            extract_links=config.extract_links
        )
        self.session: Optional[aiohttp.ClientSession] = None
    
    async def _get_session(self) -> aiohttp.ClientSession:
        """Get or create aiohttp session."""
        if self.session is None:
            timeout = aiohttp.ClientTimeout(total=self.config.timeout)
            headers = {'User-Agent': self.config.user_agent}
            
            self.session = aiohttp.ClientSession(
                timeout=timeout,
                headers=headers
            )
        
        return self.session
    
    async def _fetch_feed_content(self, feed_url: str) -> str:
        """Fetch RSS feed content."""
        session = await self._get_session()
        
        async with session.get(feed_url) as response:
            response.raise_for_status()
            
            content_type = response.headers.get('content-type', '').lower()
            if not any(ct in content_type for ct in ['xml', 'rss', 'atom', 'feed']):
                logger.warning(f"Unexpected content type for feed {feed_url}: {content_type}")
            
            content = await response.text()
            logger.debug(f"Fetched feed content: {len(content)} characters")
            return content
    
    def _parse_feed_date(self, entry: Dict[str, Any]) -> Optional[datetime]:
        """Parse date from feed entry."""
        # Try different date fields
        date_fields = ['published_parsed', 'updated_parsed', 'published', 'updated']
        
        for field in date_fields:
            date_value = entry.get(field)
            if date_value:
                try:
                    if hasattr(date_value, 'tm_year'):  # time.struct_time
                        return datetime(*date_value[:6])
                    elif isinstance(date_value, str):
                        return date_parser.parse(date_value)
                except Exception as e:
                    logger.debug(f"Failed to parse date field {field}: {e}")
                    continue
        
        return None
    
    def _extract_content_from_entry(self, entry: Dict[str, Any]) -> str:
        """Extract the best available content from a feed entry."""
        # Try different content fields in order of preference
        content_fields = [
            'content',      # Full content
            'summary',      # Summary/description
            'description'   # Basic description
        ]
        
        for field in content_fields:
            content_data = entry.get(field)
            if content_data:
                if isinstance(content_data, list):
                    # Some feeds have content as list of dicts
                    for content_item in content_data:
                        if isinstance(content_item, dict):
                            content_text = content_item.get('value', '')
                            if content_text:
                                return content_text
                elif isinstance(content_data, dict):
                    content_text = content_data.get('value', '')
                    if content_text:
                        return content_text
                elif isinstance(content_data, str):
                    return content_data
        
        return ""
    
    def _extract_author_from_entry(self, entry: Dict[str, Any]) -> Optional[str]:
        """Extract author information from feed entry."""
        author_fields = ['author', 'author_detail', 'dc_creator']
        
        for field in author_fields:
            author_data = entry.get(field)
            if author_data:
                if isinstance(author_data, dict):
                    # Author as object with name/email
                    author_name = author_data.get('name', author_data.get('email', ''))
                    if author_name:
                        return ContentValidator.clean_text(author_name)
                elif isinstance(author_data, str):
                    return ContentValidator.clean_text(author_data)
        
        return None
    
    def _parse_feed_entry(self, entry: Dict[str, Any], source_name: str) -> Optional[ScrapedContent]:
        """
        Parse a single feed entry into ScrapedContent.
        
        Args:
            entry: Feed entry from feedparser
            source_name: Name of the source
            
        Returns:
            ScrapedContent object or None if parsing failed
        """
        try:
            # Extract basic fields
            title = entry.get('title', '').strip()
            url = entry.get('link', '').strip()
            content = self._extract_content_from_entry(entry)
            author = self._extract_author_from_entry(entry)
            publish_date = self._parse_feed_date(entry)
            
            # Validate required fields
            if not title or not url:
                logger.debug("Skipping entry: missing title or URL")
                return None
            
            if not URLValidator.is_valid_url(url):
                logger.debug(f"Skipping entry with invalid URL: {url}")
                return None
            
            # Create metadata from feed entry
            metadata = {
                'feed_entry_id': entry.get('id', ''),
                'tags': [tag.get('term', '') for tag in entry.get('tags', [])],
                'category': entry.get('category', ''),
                'feed_title': entry.get('title_detail', {}).get('value', title),
                'summary': entry.get('summary', ''),
            }
            
            # Add media information if available
            if 'media_content' in entry:
                metadata['media_content'] = entry['media_content']
            if 'enclosures' in entry:
                metadata['enclosures'] = entry['enclosures']
            
            # Create content object
            scraped_content = ScrapedContent(
                source_name=source_name,
                source_type="rss",
                url=url,
                title=title,
                content=content,
                author=author,
                publish_date=publish_date,
                metadata=metadata
            )
            
            return scraped_content
            
        except Exception as e:
            logger.error(f"Failed to parse feed entry: {e}")
            return None
    
    async def parse_feed(self, feed_url: str, max_items: Optional[int] = None) -> List[ScrapedContent]:
        """
        Parse RSS feed and extract content.
        
        Args:
            feed_url: URL of the RSS feed
            max_items: Maximum number of items to return
            
        Returns:
            List of ScrapedContent objects
        """
        try:
            # Rate limiting
            await self.rate_limiter.wait_if_needed(feed_url)
            
            # Fetch feed content
            feed_content = await self.retry_handler.retry_async(
                self._fetch_feed_content, 
                feed_url
            )
            
            # Parse with feedparser
            feed = feedparser.parse(feed_content)
            
            if feed.bozo:
                logger.warning(f"Feed parser detected issues with {feed_url}: {feed.bozo_exception}")
            
            if not feed.entries:
                logger.warning(f"No entries found in feed {feed_url}")
                return []
            
            # Extract feed metadata
            feed_info = {
                'feed_title': feed.feed.get('title', ''),
                'feed_description': feed.feed.get('description', ''),
                'feed_language': feed.feed.get('language', ''),
                'feed_updated': feed.feed.get('updated', ''),
            }
            
            logger.info(f"Found {len(feed.entries)} entries in {feed_url}")
            
            # Process entries
            content_items = []
            entries_to_process = feed.entries[:max_items] if max_items else feed.entries
            
            for entry in entries_to_process:
                parsed_content = self._parse_feed_entry(entry, "rss_reader")  # Will be overridden
                if parsed_content:
                    # Add feed metadata
                    parsed_content.metadata.update(feed_info)
                    content_items.append(parsed_content)
            
            logger.info(f"Successfully parsed {len(content_items)} items from {feed_url}")
            return content_items
            
        except Exception as e:
            logger.error(f"Failed to parse feed {feed_url}: {e}")
            return []
    
    def discover_feeds(self, website_url: str) -> List[str]:
        """
        Discover RSS feeds from a website.
        
        Args:
            website_url: Website URL to search for feeds
            
        Returns:
            List of discovered feed URLs
        """
        if not URLValidator.is_valid_url(website_url):
            logger.error(f"Invalid website URL: {website_url}")
            return []
        
        try:
            # Use synchronous requests for discovery
            import requests
            response = requests.get(
                website_url, 
                headers={'User-Agent': self.config.user_agent},
                timeout=self.config.timeout
            )
            response.raise_for_status()
            
            soup = BeautifulSoup(response.text, 'lxml')
            feeds = []
            
            # Look for RSS/Atom feed links
            feed_links = soup.find_all('link', type=lambda x: x and 'rss' in x.lower())
            feed_links += soup.find_all('link', type=lambda x: x and 'atom' in x.lower())
            feed_links += soup.find_all('link', type='application/rss+xml')
            feed_links += soup.find_all('link', type='application/atom+xml')
            
            for link in feed_links:
                href = link.get('href')
                if href:
                    feed_url = URLValidator.normalize_url(href, website_url)
                    if feed_url and feed_url not in feeds:
                        feeds.append(feed_url)
            
            # Common feed paths to check
            common_paths = ['/feed', '/rss', '/rss.xml', '/atom.xml', '/feeds/all.atom.xml']
            for path in common_paths:
                potential_feed = urljoin(website_url, path)
                if potential_feed not in feeds:
                    # Quick check if this URL exists
                    try:
                        response = requests.head(
                            potential_feed,
                            headers={'User-Agent': self.config.user_agent},
                            timeout=5
                        )
                        if response.status_code == 200:
                            feeds.append(potential_feed)
                    except:
                        pass  # Ignore failures for discovery
            
            logger.info(f"Discovered {len(feeds)} feeds from {website_url}")
            return feeds
            
        except Exception as e:
            logger.error(f"Feed discovery failed for {website_url}: {e}")
            return []
    
    async def scrape(self, source_config: SourceConfig) -> List[ScrapedContent]:
        """
        Scrape content from an RSS feed source.
        
        Args:
            source_config: Configuration for the RSS source
            
        Returns:
            List of ScrapedContent objects
        """
        if not self.validate_source(source_config):
            logger.error(f"Invalid RSS source configuration for {source_config.name}")
            return []
        
        logger.info(f"Starting RSS scrape for {source_config.name}")
        
        # Set custom rate limit for this domain
        domain = URLValidator.extract_domain(source_config.url)
        if domain:
            self.rate_limiter.set_domain_delay(domain, source_config.rate_limit)
        
        try:
            # Parse the RSS feed
            content_items = await self.parse_feed(source_config.url, source_config.max_items)
            
            # Update source name for all items
            for item in content_items:
                item.source_name = source_config.name
            
            # Process content if enabled
            if self.config.clean_html:
                content_items = self.content_processor.batch_normalize(content_items)
            
            # Deduplicate content
            content_items = self.content_processor.deduplicate_content(content_items)
            
            logger.info(f"RSS scraping completed for {source_config.name}: {len(content_items)} items")
            return content_items
            
        except Exception as e:
            logger.error(f"RSS scraping failed for {source_config.name}: {e}")
            return []
    
    def validate_source(self, source_config: SourceConfig) -> bool:
        """
        Validate RSS source configuration.
        
        Args:
            source_config: Source configuration to validate
            
        Returns:
            True if configuration is valid
        """
        if source_config.type != 'rss':
            return False
        
        if not URLValidator.is_valid_url(source_config.url):
            logger.error(f"Invalid feed URL in source {source_config.name}: {source_config.url}")
            return False
        
        if source_config.max_items is not None and source_config.max_items <= 0:
            logger.error(f"Invalid max_items in source {source_config.name}: {source_config.max_items}")
            return False
        
        return True
    
    async def cleanup(self):
        """Clean up resources."""
        await super().cleanup()
