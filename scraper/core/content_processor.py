"""
Content processing utilities for cleaning and normalizing scraped data.

Provides HTML cleaning, text extraction, and content normalization
to ensure consistent and high-quality scraped content.
"""

import re
from typing import List, Optional, Dict, Any
from bs4 import BeautifulSoup, Tag, NavigableString
from loguru import logger

from .base_scraper import ScrapedContent
from ..utils.validators import ContentValidator, URLValidator


class ContentProcessor:
    """
    Processes and cleans scraped content.
    
    Handles HTML cleaning, text extraction, link processing,
    and content normalization for consistent output.
    """
    
    def __init__(self, clean_html: bool = True, extract_links: bool = True):
        """
        Initialize content processor.
        
        Args:
            clean_html: Whether to clean HTML tags from content
            extract_links: Whether to extract and process links
        """
        self.clean_html = clean_html
        self.extract_links = extract_links
        
        # HTML tags to completely remove (including content)
        self.remove_tags = [
            'script', 'style', 'nav', 'header', 'footer',
            'aside', 'noscript', 'iframe', 'object', 'embed'
        ]
        
        # HTML tags to unwrap (remove tag but keep content)
        self.unwrap_tags = [
            'span', 'div', 'section', 'article', 'main'
        ]
    
    def clean_html(self, html: str) -> str:
        """
        Clean HTML content while preserving structure.
        
        Args:
            html: Raw HTML content
            
        Returns:
            Cleaned HTML string
        """
        if not html:
            return ""
        
        try:
            soup = BeautifulSoup(html, 'lxml')
            
            # Remove unwanted tags completely
            for tag_name in self.remove_tags:
                for tag in soup.find_all(tag_name):
                    tag.decompose()
            
            # Remove comments
            for comment in soup.find_all(string=lambda text: isinstance(text, NavigableString) and 
                                       text.parent.name in ['comment', '[document]']):
                if hasattr(comment, 'extract'):
                    comment.extract()
            
            # Clean attributes from remaining tags
            for tag in soup.find_all():
                if hasattr(tag, 'attrs'):
                    # Keep only essential attributes
                    essential_attrs = ['href', 'src', 'alt', 'title']
                    tag.attrs = {k: v for k, v in tag.attrs.items() if k in essential_attrs}
            
            # Get cleaned HTML
            cleaned = str(soup)
            
            # Remove excessive whitespace
            cleaned = re.sub(r'\n\s*\n', '\n\n', cleaned)  # Multiple newlines to double
            cleaned = re.sub(r'[ \t]+', ' ', cleaned)  # Multiple spaces/tabs to single space
            
            return cleaned.strip()
            
        except Exception as e:
            logger.warning(f"HTML cleaning failed: {e}")
            return html
    
    def extract_text(self, html: str) -> str:
        """
        Extract clean text from HTML.
        
        Args:
            html: HTML content
            
        Returns:
            Plain text content
        """
        if not html:
            return ""
        
        try:
            soup = BeautifulSoup(html, 'lxml')
            
            # Remove unwanted tags completely  
            for tag_name in self.remove_tags:
                for tag in soup.find_all(tag_name):
                    tag.decompose()
            
            # Extract text
            text = soup.get_text(separator=' ', strip=True)
            
            # Clean extracted text
            text = ContentValidator.clean_text(text)
            
            return text
            
        except Exception as e:
            logger.warning(f"Text extraction failed: {e}")
            return html
    
    def extract_metadata(self, html: str, url: str) -> Dict[str, Any]:
        """
        Extract metadata from HTML content.
        
        Args:
            html: HTML content
            url: Source URL
            
        Returns:
            Dictionary of extracted metadata
        """
        metadata = {}
        
        if not html:
            return metadata
        
        try:
            soup = BeautifulSoup(html, 'lxml')
            
            # Extract Open Graph metadata
            og_tags = soup.find_all('meta', property=lambda x: x and x.startswith('og:'))
            for tag in og_tags:
                property_name = tag.get('property', '').replace('og:', '')
                content = tag.get('content', '')
                if property_name and content:
                    metadata[f'og_{property_name}'] = content
            
            # Extract Twitter Card metadata
            twitter_tags = soup.find_all('meta', attrs={'name': lambda x: x and x.startswith('twitter:')})
            for tag in twitter_tags:
                name = tag.get('name', '').replace('twitter:', '')
                content = tag.get('content', '')
                if name and content:
                    metadata[f'twitter_{name}'] = content
            
            # Extract other meta tags
            meta_tags = soup.find_all('meta', attrs={'name': True})
            for tag in meta_tags:
                name = tag.get('name', '').lower()
                content = tag.get('content', '')
                if name in ['description', 'keywords', 'author'] and content:
                    metadata[name] = content
            
            # Extract canonical URL
            canonical = soup.find('link', rel='canonical')
            if canonical and canonical.get('href'):
                metadata['canonical_url'] = URLValidator.normalize_url(
                    canonical['href'], url
                )
            
            # Extract language
            html_tag = soup.find('html')
            if html_tag and html_tag.get('lang'):
                metadata['language'] = html_tag['lang']
            
            # Count images and links
            metadata['image_count'] = len(soup.find_all('img'))
            metadata['link_count'] = len(soup.find_all('a', href=True))
            
        except Exception as e:
            logger.warning(f"Metadata extraction failed for {url}: {e}")
        
        return metadata
    
    def normalize_content(self, content: ScrapedContent) -> ScrapedContent:
        """
        Normalize and clean scraped content.
        
        Args:
            content: ScrapedContent object to normalize
            
        Returns:
            Normalized ScrapedContent object
        """
        try:
            # Clean title
            if content.title:
                content.title = ContentValidator.clean_text(content.title)
                if not ContentValidator.validate_title(content.title):
                    logger.warning(f"Invalid title detected: {content.title[:50]}...")
            
            # Process content based on type
            if content.content:
                if self.clean_html and '<' in content.content:
                    # Extract metadata before cleaning
                    metadata = self.extract_metadata(content.content, content.url)
                    content.metadata.update(metadata)
                    
                    # Clean HTML or extract text
                    if content.source_type == 'web':
                        content.content = self.extract_text(content.content)
                    else:
                        content.content = self.clean_html(content.content)
                
                # Validate content
                if not ContentValidator.is_valid_content(content.content):
                    logger.warning(f"Content validation failed for {content.url}")
            
            # Clean author name
            if content.author:
                content.author = ContentValidator.clean_text(content.author)
            
            # Normalize URL
            normalized_url = URLValidator.normalize_url(content.url)
            if normalized_url:
                content.url = normalized_url
            
            # Extract links if enabled
            if self.extract_links and content.content and '<' in str(content.content):
                links = ContentValidator.extract_links(str(content.content), content.url)
                if links:
                    content.metadata['extracted_links'] = links[:10]  # Limit to first 10
            
            # Update content hash after normalization
            content.content_hash = content._generate_content_hash()
            
            return content
            
        except Exception as e:
            logger.error(f"Content normalization failed for {content.url}: {e}")
            return content
    
    def batch_normalize(self, content_list: List[ScrapedContent]) -> List[ScrapedContent]:
        """
        Normalize a batch of content items.
        
        Args:
            content_list: List of ScrapedContent objects
            
        Returns:
            List of normalized ScrapedContent objects
        """
        normalized = []
        
        for item in content_list:
            try:
                normalized_item = self.normalize_content(item)
                normalized.append(normalized_item)
            except Exception as e:
                logger.error(f"Failed to normalize item {item.url}: {e}")
                # Keep original item if normalization fails
                normalized.append(item)
        
        logger.info(f"Normalized {len(normalized)} content items")
        return normalized
    
    def deduplicate_content(self, content_list: List[ScrapedContent]) -> List[ScrapedContent]:
        """
        Remove duplicate content based on content hash.
        
        Args:
            content_list: List of ScrapedContent objects
            
        Returns:
            Deduplicated list of ScrapedContent objects
        """
        seen_hashes = set()
        unique_content = []
        
        for item in content_list:
            if item.content_hash not in seen_hashes:
                seen_hashes.add(item.content_hash)
                unique_content.append(item)
        
        duplicates_removed = len(content_list) - len(unique_content)
        if duplicates_removed > 0:
            logger.info(f"Removed {duplicates_removed} duplicate items")
        
        return unique_content
