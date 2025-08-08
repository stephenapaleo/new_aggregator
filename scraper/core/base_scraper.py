"""
Base scraper class and data models.

Defines the common interface for all scrapers and the data structures
used throughout the application.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, asdict
from datetime import datetime
from typing import Optional, Dict, Any, List
import hashlib
import json


@dataclass
class ScrapedContent:
    """Data model for scraped content."""
    
    source_name: str
    source_type: str  # 'web' or 'rss'
    url: str
    title: str
    content: str
    author: Optional[str] = None
    publish_date: Optional[datetime] = None
    scraped_at: datetime = None
    metadata: Dict[str, Any] = None
    content_hash: str = ""
    
    def __post_init__(self):
        """Initialize computed fields after object creation."""
        if self.scraped_at is None:
            self.scraped_at = datetime.utcnow()
        
        if self.metadata is None:
            self.metadata = {}
            
        if not self.content_hash:
            self.content_hash = self._generate_content_hash()
    
    def _generate_content_hash(self) -> str:
        """Generate a hash of the content for deduplication."""
        content_string = f"{self.title}{self.content}{self.url}"
        return hashlib.md5(content_string.encode('utf-8')).hexdigest()
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary with datetime serialization."""
        data = asdict(self)
        
        # Convert datetime objects to ISO format strings
        if self.scraped_at:
            data['scraped_at'] = self.scraped_at.isoformat()
        if self.publish_date:
            data['publish_date'] = self.publish_date.isoformat()
            
        return data
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ScrapedContent':
        """Create instance from dictionary with datetime parsing."""
        # Parse datetime strings back to datetime objects
        if 'scraped_at' in data and isinstance(data['scraped_at'], str):
            data['scraped_at'] = datetime.fromisoformat(data['scraped_at'])
        if 'publish_date' in data and isinstance(data['publish_date'], str):
            data['publish_date'] = datetime.fromisoformat(data['publish_date'])
            
        return cls(**data)


class BaseScraper(ABC):
    """Abstract base class for all scrapers."""
    
    def __init__(self, config: 'ScraperConfig'):
        """Initialize scraper with configuration."""
        self.config = config
        self.session = None
        
    @abstractmethod
    async def scrape(self, source_config: 'SourceConfig') -> List[ScrapedContent]:
        """
        Scrape content from a configured source.
        
        Args:
            source_config: Configuration for the specific source
            
        Returns:
            List of ScrapedContent objects
        """
        pass
    
    @abstractmethod
    def validate_source(self, source_config: 'SourceConfig') -> bool:
        """
        Validate that a source configuration is compatible with this scraper.
        
        Args:
            source_config: Configuration to validate
            
        Returns:
            True if configuration is valid for this scraper
        """
        pass
    
    async def __aenter__(self):
        """Async context manager entry."""
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        await self.cleanup()
        
    async def cleanup(self):
        """Clean up resources."""
        if hasattr(self, 'session') and self.session:
            if hasattr(self.session, 'close'):
                if hasattr(self.session.close, '__await__'):
                    # Async session
                    await self.session.close()
                else:
                    # Sync session
                    self.session.close()
