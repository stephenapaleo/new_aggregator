"""
Web scraper implementation for extracting content from HTML pages.

Provides robust web scraping with CSS selectors, rate limiting,
and error handling for various website structures.
"""

import asyncio
from datetime import datetime
from typing import List, Dict, Optional, Any
from urllib.parse import urljoin, urlparse
from loguru import logger

import aiohttp
import requests
from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

from .base_scraper import BaseScraper, ScrapedContent
from .content_processor import ContentProcessor
from ..config.settings import ScraperConfig, SourceConfig
from ..utils.rate_limiter import RateLimiter
from ..utils.retry import RetryHandler
from ..utils.validators import URLValidator, ContentValidator


class WebScraper(BaseScraper):
    """
    Web scraper for extracting content from HTML pages.
    
    Supports both simple HTTP requests and JavaScript rendering
    with Selenium for dynamic content.
    """
    
    def __init__(self, config: ScraperConfig):
        """Initialize web scraper with configuration."""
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
        self.selenium_driver: Optional[webdriver.Chrome] = None
    
    async def _get_session(self) -> aiohttp.ClientSession:
        """Get or create aiohttp session."""
        if self.session is None:
            timeout = aiohttp.ClientTimeout(total=self.config.timeout)
            headers = {'User-Agent': self.config.user_agent}
            
            connector = aiohttp.TCPConnector(
                limit=self.config.max_concurrent,
                limit_per_host=5
            )
            
            self.session = aiohttp.ClientSession(
                timeout=timeout,
                headers=headers,
                connector=connector
            )
        
        return self.session
    
    def _get_selenium_driver(self) -> webdriver.Chrome:
        """Get or create Selenium WebDriver."""
        if self.selenium_driver is None:
            options = Options()
            options.add_argument('--headless')
            options.add_argument('--no-sandbox')
            options.add_argument('--disable-dev-shm-usage')
            options.add_argument(f'--user-agent={self.config.user_agent}')
            options.add_argument('--disable-blink-features=AutomationControlled')
            options.add_experimental_option("excludeSwitches", ["enable-automation"])
            options.add_experimental_option('useAutomationExtension', False)
            
            try:
                self.selenium_driver = webdriver.Chrome(options=options)
                self.selenium_driver.execute_script(
                    "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
                )
                logger.info("Selenium WebDriver initialized")
            except Exception as e:
                logger.error(f"Failed to initialize Selenium driver: {e}")
                raise
        
        return self.selenium_driver
    
    async def _fetch_with_requests(self, url: str) -> str:
        """Fetch content using aiohttp."""
        session = await self._get_session()
        
        async with session.get(url) as response:
            response.raise_for_status()
            
            # Check content type
            content_type = response.headers.get('content-type', '').lower()
            if 'text/html' not in content_type:
                logger.warning(f"Unexpected content type for {url}: {content_type}")
            
            # Get content with proper encoding
            content = await response.text()
            
            logger.debug(f"Fetched {len(content)} characters from {url}")
            return content
    
    def _fetch_with_selenium(self, url: str, wait_selector: Optional[str] = None) -> str:
        """Fetch content using Selenium for JavaScript rendering."""
        driver = self._get_selenium_driver()
        
        try:
            driver.get(url)
            
            # Wait for specific element if provided
            if wait_selector:
                wait = WebDriverWait(driver, self.config.timeout)
                wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, wait_selector)))
            else:
                # Default wait for body to load
                wait = WebDriverWait(driver, self.config.timeout)
                wait.until(EC.presence_of_element_located((By.TAG_NAME, "body")))
            
            # Get page source after JavaScript execution
            content = driver.page_source
            
            logger.debug(f"Fetched {len(content)} characters from {url} with Selenium")
            return content
            
        except Exception as e:
            logger.error(f"Selenium fetch failed for {url}: {e}")
            raise
    
    async def _extract_content_with_selectors(
        self, 
        html: str, 
        url: str, 
        selectors: Dict[str, str]
    ) -> Dict[str, Any]:
        """
        Extract content using CSS selectors.
        
        Args:
            html: HTML content
            url: Source URL
            selectors: Dictionary of field -> CSS selector mappings
            
        Returns:
            Dictionary of extracted content
        """
        soup = BeautifulSoup(html, 'lxml')
        extracted = {}
        
        for field, selector in selectors.items():
            try:
                elements = soup.select(selector)
                
                if elements:
                    if field == 'content':
                        # For content, combine all matching elements
                        content_parts = []
                        for elem in elements:
                            if elem.get_text(strip=True):
                                content_parts.append(str(elem))
                        extracted[field] = '\n'.join(content_parts)
                    else:
                        # For other fields, take first match
                        elem = elements[0]
                        if field in ['date', 'publish_date']:
                            # Try to extract datetime attribute first
                            date_value = (elem.get('datetime') or 
                                        elem.get('content') or 
                                        elem.get_text(strip=True))
                            extracted[field] = date_value
                        else:
                            extracted[field] = elem.get_text(strip=True)
                else:
                    logger.debug(f"No elements found for selector '{selector}' in {url}")
                    extracted[field] = ""
                    
            except Exception as e:
                logger.warning(f"Failed to extract {field} with selector '{selector}': {e}")
                extracted[field] = ""
        
        return extracted
    
    def _parse_date(self, date_string: str) -> Optional[datetime]:
        """Parse date string into datetime object."""
        if not date_string:
            return None
        
        try:
            from dateutil import parser
            return parser.parse(date_string)
        except Exception as e:
            logger.debug(f"Failed to parse date '{date_string}': {e}")
            return None
    
    async def scrape_url(self, url: str, selectors: Dict[str, str], use_selenium: bool = False) -> Optional[ScrapedContent]:
        """
        Scrape a single URL with given selectors.
        
        Args:
            url: URL to scrape
            selectors: CSS selectors for content extraction
            use_selenium: Whether to use Selenium for JavaScript rendering
            
        Returns:
            ScrapedContent object or None if failed
        """
        if not URLValidator.is_valid_url(url):
            logger.error(f"Invalid URL: {url}")
            return None
        
        try:
            # Rate limiting
            await self.rate_limiter.wait_if_needed(url)
            
            # Fetch content
            if use_selenium:
                html = await asyncio.get_event_loop().run_in_executor(
                    None, 
                    lambda: self._fetch_with_selenium(url, selectors.get('wait_for'))
                )
            else:
                html = await self.retry_handler.retry_async(self._fetch_with_requests, url)
            
            if not html:
                logger.warning(f"No content received from {url}")
                return None
            
            # Extract content using selectors
            extracted = await self._extract_content_with_selectors(html, url, selectors)
            
            # Create ScrapedContent object
            content = ScrapedContent(
                source_name="web_scraper",  # Will be overridden by caller
                source_type="web",
                url=url,
                title=extracted.get('title', ''),
                content=extracted.get('content', ''),
                author=extracted.get('author'),
                publish_date=self._parse_date(extracted.get('date', '')),
                metadata=self.content_processor.extract_metadata(html, url)
            )
            
            # Validate content
            if not ContentValidator.is_valid_content(content.content):
                logger.warning(f"Content validation failed for {url}")
                return None
            
            # Normalize content
            content = self.content_processor.normalize_content(content)
            
            logger.info(f"Successfully scraped {url}")
            return content
            
        except Exception as e:
            logger.error(f"Failed to scrape {url}: {e}")
            return None
    
    async def scrape(self, source_config: SourceConfig) -> List[ScrapedContent]:
        """
        Scrape content from a configured web source.
        
        Args:
            source_config: Configuration for the web source
            
        Returns:
            List of ScrapedContent objects
        """
        if not self.validate_source(source_config):
            logger.error(f"Invalid source configuration for {source_config.name}")
            return []
        
        logger.info(f"Starting web scrape for {source_config.name}")
        
        # Set custom rate limit for this domain
        domain = URLValidator.extract_domain(source_config.url)
        if domain:
            self.rate_limiter.set_domain_delay(domain, source_config.rate_limit)
        
        # Determine if Selenium is needed
        use_selenium = source_config.metadata.get('use_selenium', False)
        
        try:
            # Scrape the configured URL
            content = await self.scrape_url(
                source_config.url, 
                source_config.selectors or {}, 
                use_selenium
            )
            
            if content:
                content.source_name = source_config.name
                logger.info(f"Web scraping completed for {source_config.name}")
                return [content]
            else:
                logger.warning(f"No content extracted from {source_config.name}")
                return []
                
        except Exception as e:
            logger.error(f"Web scraping failed for {source_config.name}: {e}")
            return []
    
    def validate_source(self, source_config: SourceConfig) -> bool:
        """
        Validate web source configuration.
        
        Args:
            source_config: Source configuration to validate
            
        Returns:
            True if configuration is valid
        """
        if source_config.type != 'web':
            return False
        
        if not URLValidator.is_valid_url(source_config.url):
            logger.error(f"Invalid URL in source {source_config.name}: {source_config.url}")
            return False
        
        if not source_config.selectors:
            logger.warning(f"No selectors defined for web source {source_config.name}")
            return True  # Still valid, but may not extract much
        
        # Validate selector names
        valid_selector_names = ['title', 'content', 'author', 'date', 'wait_for']
        for field_name in source_config.selectors.keys():
            if field_name not in valid_selector_names:
                logger.warning(f"Unknown selector field '{field_name}' in {source_config.name}")
        
        return True
    
    async def cleanup(self):
        """Clean up resources."""
        await super().cleanup()
        
        if self.selenium_driver:
            try:
                await asyncio.get_event_loop().run_in_executor(None, self.selenium_driver.quit)
                logger.debug("Selenium driver closed")
            except Exception as e:
                logger.warning(f"Error closing Selenium driver: {e}")
