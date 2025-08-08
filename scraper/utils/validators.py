"""
Validation utilities for URLs, content, and configurations.

Provides robust validation for user inputs and scraped content
to ensure data quality and prevent errors.
"""

import re
import urllib.parse
from typing import Optional, List, Dict, Any
from loguru import logger


class URLValidator:
    """Validates and normalizes URLs."""
    
    # Compiled regex patterns for performance
    URL_PATTERN = re.compile(
        r'^https?://'  # http or https
        r'(?:(?:[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?\.)+[A-Z]{2,6}\.?|'  # domain
        r'localhost|'  # localhost
        r'\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})'  # IP
        r'(?::\d+)?'  # optional port
        r'(?:/?|[/?]\S+)$', re.IGNORECASE
    )
    
    FORBIDDEN_SCHEMES = ['file', 'ftp', 'javascript', 'data']
    ALLOWED_SCHEMES = ['http', 'https']
    
    @classmethod
    def is_valid_url(cls, url: str) -> bool:
        """
        Validate if string is a proper URL.
        
        Args:
            url: URL string to validate
            
        Returns:
            True if URL is valid
        """
        if not url or not isinstance(url, str):
            return False
        
        # Basic regex check
        if not cls.URL_PATTERN.match(url):
            return False
        
        try:
            parsed = urllib.parse.urlparse(url)
            
            # Check scheme
            if parsed.scheme.lower() not in cls.ALLOWED_SCHEMES:
                return False
            
            # Check netloc (domain/host)
            if not parsed.netloc:
                return False
            
            return True
            
        except Exception as e:
            logger.debug(f"URL validation error for {url}: {e}")
            return False
    
    @classmethod
    def normalize_url(cls, url: str, base_url: Optional[str] = None) -> Optional[str]:
        """
        Normalize and clean URL.
        
        Args:
            url: URL to normalize
            base_url: Base URL for resolving relative URLs
            
        Returns:
            Normalized URL or None if invalid
        """
        if not url:
            return None
        
        url = url.strip()
        
        # Handle relative URLs
        if base_url and not url.startswith(('http://', 'https://')):
            try:
                url = urllib.parse.urljoin(base_url, url)
            except Exception as e:
                logger.debug(f"Failed to join URLs {base_url} + {url}: {e}")
                return None
        
        # Validate normalized URL
        if not cls.is_valid_url(url):
            return None
        
        try:
            # Parse and rebuild to normalize
            parsed = urllib.parse.urlparse(url)
            
            # Remove fragment (everything after #)
            parsed = parsed._replace(fragment='')
            
            # Normalize path (remove double slashes, etc.)
            if parsed.path:
                normalized_path = urllib.parse.quote(
                    urllib.parse.unquote(parsed.path),
                    safe='/'
                )
                parsed = parsed._replace(path=normalized_path)
            
            return urllib.parse.urlunparse(parsed)
            
        except Exception as e:
            logger.debug(f"URL normalization error for {url}: {e}")
            return None
    
    @classmethod
    def extract_domain(cls, url: str) -> Optional[str]:
        """Extract domain from URL."""
        try:
            parsed = urllib.parse.urlparse(url)
            return parsed.netloc.lower()
        except Exception:
            return None
    
    @classmethod
    def is_same_domain(cls, url1: str, url2: str) -> bool:
        """Check if two URLs are from the same domain."""
        domain1 = cls.extract_domain(url1)
        domain2 = cls.extract_domain(url2)
        return domain1 and domain2 and domain1 == domain2


class ContentValidator:
    """Validates and cleans scraped content."""
    
    # Common patterns for content validation
    SUSPICIOUS_PATTERNS = [
        r'error\s*:\s*404',
        r'page\s+not\s+found',
        r'access\s+denied',
        r'forbidden',
        r'temporarily\s+unavailable',
        r'please\s+enable\s+javascript',
        r'captcha',
        r'robot\s+check'
    ]
    
    MIN_CONTENT_LENGTH = 10
    MAX_CONTENT_LENGTH = 1000000  # 1MB
    
    @classmethod
    def is_valid_content(cls, content: str, min_length: Optional[int] = None) -> bool:
        """
        Validate if content appears to be legitimate scraped content.
        
        Args:
            content: Content to validate
            min_length: Minimum content length (uses default if None)
            
        Returns:
            True if content appears valid
        """
        if not content or not isinstance(content, str):
            return False
        
        content_clean = content.strip()
        min_len = min_length if min_length is not None else cls.MIN_CONTENT_LENGTH
        
        # Check length constraints
        if len(content_clean) < min_len:
            return False
        
        if len(content_clean) > cls.MAX_CONTENT_LENGTH:
            logger.warning(f"Content exceeds maximum length: {len(content_clean)} bytes")
            return False
        
        # Check for suspicious patterns that indicate error pages
        content_lower = content_clean.lower()
        for pattern in cls.SUSPICIOUS_PATTERNS:
            if re.search(pattern, content_lower, re.IGNORECASE):
                logger.debug(f"Content contains suspicious pattern: {pattern}")
                return False
        
        return True
    
    @classmethod
    def clean_text(cls, text: str) -> str:
        """
        Clean and normalize text content.
        
        Args:
            text: Text to clean
            
        Returns:
            Cleaned text
        """
        if not text:
            return ""
        
        # Normalize whitespace
        text = re.sub(r'\s+', ' ', text)
        
        # Remove common unwanted characters
        text = re.sub(r'[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]', '', text)
        
        # Strip leading/trailing whitespace
        text = text.strip()
        
        return text
    
    @classmethod
    def validate_title(cls, title: str) -> bool:
        """
        Validate article title.
        
        Args:
            title: Title to validate
            
        Returns:
            True if title appears valid
        """
        if not title or not isinstance(title, str):
            return False
        
        title_clean = title.strip()
        
        # Check length (reasonable title length)
        if len(title_clean) < 5 or len(title_clean) > 500:
            return False
        
        # Check for suspicious patterns
        title_lower = title_clean.lower()
        suspicious_title_patterns = [
            r'^error\s*:',
            r'^404',
            r'page\s+not\s+found',
            r'access\s+denied'
        ]
        
        for pattern in suspicious_title_patterns:
            if re.search(pattern, title_lower):
                return False
        
        return True
    
    @classmethod
    def extract_links(cls, html: str, base_url: str) -> List[str]:
        """
        Extract and validate links from HTML content.
        
        Args:
            html: HTML content
            base_url: Base URL for resolving relative links
            
        Returns:
            List of valid, normalized URLs
        """
        from bs4 import BeautifulSoup
        
        try:
            soup = BeautifulSoup(html, 'lxml')
            links = []
            
            for link_tag in soup.find_all('a', href=True):
                href = link_tag['href']
                normalized_url = URLValidator.normalize_url(href, base_url)
                
                if normalized_url and URLValidator.is_valid_url(normalized_url):
                    links.append(normalized_url)
            
            # Remove duplicates while preserving order
            seen = set()
            unique_links = []
            for link in links:
                if link not in seen:
                    seen.add(link)
                    unique_links.append(link)
            
            return unique_links
            
        except Exception as e:
            logger.error(f"Failed to extract links: {e}")
            return []
