"""
Configuration management for the scraper.

Handles loading and validation of application settings and source configurations.
"""

import os
import yaml
from dataclasses import dataclass, field
from typing import Dict, List, Any, Optional
from pathlib import Path
from loguru import logger


@dataclass
class SourceConfig:
    """Configuration for a single scraping source."""
    
    name: str
    type: str  # 'web' or 'rss'
    url: str
    rate_limit: float = 1.0  # seconds between requests
    selectors: Optional[Dict[str, str]] = None  # For web scraping
    max_items: Optional[int] = None  # For RSS feeds
    enabled: bool = True
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def __post_init__(self):
        """Validate configuration after initialization."""
        if self.type not in ['web', 'rss']:
            raise ValueError(f"Invalid source type: {self.type}. Must be 'web' or 'rss'")
        
        if self.type == 'web' and not self.selectors:
            logger.warning(f"Web source {self.name} has no selectors defined")
        
        if self.rate_limit < 0:
            raise ValueError("Rate limit must be non-negative")


@dataclass  
class ScraperConfig:
    """Main configuration for the scraper application."""
    
    # Storage settings
    storage_path: str = "./data"
    json_indent: int = 2
    
    # Request settings
    user_agent: str = "Mozilla/5.0 (compatible; NewsBot/1.0)"
    timeout: int = 30
    max_concurrent: int = 5
    
    # Rate limiting
    default_rate_limit: float = 1.0
    respect_robots_txt: bool = True
    
    # Retry settings
    max_retries: int = 3
    retry_delay: float = 1.0
    retry_exponential_base: float = 2.0
    
    # Content processing
    max_content_length: int = 1000000  # 1MB limit
    clean_html: bool = True
    extract_links: bool = True
    
    # Logging
    log_level: str = "INFO"
    log_file: Optional[str] = None
    
    # Sources
    sources: List[SourceConfig] = field(default_factory=list)
    
    @classmethod
    def from_yaml(cls, config_path: str) -> 'ScraperConfig':
        """Load configuration from YAML file."""
        config_path = Path(config_path)
        
        if not config_path.exists():
            logger.warning(f"Config file {config_path} not found, using defaults")
            return cls()
        
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                config_data = yaml.safe_load(f)
            
            # Extract sources if present
            sources = []
            if 'sources' in config_data:
                for source_data in config_data['sources']:
                    sources.append(SourceConfig(**source_data))
                del config_data['sources']
            
            # Extract global settings
            global_settings = config_data.get('global_settings', {})
            
            # Remove global_settings from top-level data
            if 'global_settings' in config_data:
                del config_data['global_settings']
            
            # Merge global settings with any remaining top-level settings
            merged_settings = {**config_data, **global_settings}
            
            # Create config with sources
            config = cls(**merged_settings, sources=sources)
            
            logger.info(f"Loaded configuration from {config_path}")
            logger.info(f"Found {len(sources)} configured sources")
            
            return config
            
        except Exception as e:
            logger.error(f"Failed to load config from {config_path}: {e}")
            logger.info("Using default configuration")
            return cls()
    
    @classmethod 
    def from_env(cls) -> 'ScraperConfig':
        """Load configuration from environment variables."""
        config = cls()
        
        # Map environment variables to config attributes
        env_mappings = {
            'SCRAPER_STORAGE_PATH': 'storage_path',
            'SCRAPER_USER_AGENT': 'user_agent', 
            'SCRAPER_TIMEOUT': 'timeout',
            'SCRAPER_MAX_CONCURRENT': 'max_concurrent',
            'SCRAPER_LOG_LEVEL': 'log_level',
            'SCRAPER_LOG_FILE': 'log_file',
        }
        
        for env_var, attr_name in env_mappings.items():
            env_value = os.getenv(env_var)
            if env_value is not None:
                # Type conversion based on attribute type
                if attr_name in ['timeout', 'max_concurrent']:
                    env_value = int(env_value)
                elif attr_name in ['json_indent']:
                    env_value = int(env_value)
                
                setattr(config, attr_name, env_value)
                logger.debug(f"Set {attr_name} from environment: {env_value}")
        
        return config
    
    def validate(self) -> bool:
        """Validate the configuration."""
        try:
            # Validate storage path
            storage_path = Path(self.storage_path)
            storage_path.mkdir(parents=True, exist_ok=True)
            
            # Validate numeric settings
            if self.timeout <= 0:
                raise ValueError("Timeout must be positive")
            if self.max_concurrent <= 0:
                raise ValueError("Max concurrent must be positive")
            if self.json_indent < 0:
                raise ValueError("JSON indent must be non-negative")
            
            # Validate sources
            for source in self.sources:
                if not source.name:
                    raise ValueError("Source name cannot be empty")
                if not source.url:
                    raise ValueError(f"Source {source.name} has no URL")
            
            logger.info("Configuration validation passed")
            return True
            
        except Exception as e:
            logger.error(f"Configuration validation failed: {e}")
            return False
    
    def save_to_yaml(self, config_path: str):
        """Save current configuration to YAML file."""
        config_path = Path(config_path)
        config_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Prepare data for serialization
        config_data = {
            'global_settings': {
                'storage_path': self.storage_path,
                'json_indent': self.json_indent,
                'user_agent': self.user_agent,
                'timeout': self.timeout,
                'max_concurrent': self.max_concurrent,
                'default_rate_limit': self.default_rate_limit,
                'respect_robots_txt': self.respect_robots_txt,
                'max_retries': self.max_retries,
                'retry_delay': self.retry_delay,
                'retry_exponential_base': self.retry_exponential_base,
                'max_content_length': self.max_content_length,
                'clean_html': self.clean_html,
                'extract_links': self.extract_links,
                'log_level': self.log_level,
                'log_file': self.log_file
            },
            'sources': [
                {
                    'name': source.name,
                    'type': source.type,
                    'url': source.url,
                    'rate_limit': source.rate_limit,
                    'selectors': source.selectors,
                    'max_items': source.max_items,
                    'enabled': source.enabled,
                    'metadata': source.metadata
                }
                for source in self.sources
            ]
        }
        
        with open(config_path, 'w', encoding='utf-8') as f:
            yaml.dump(config_data, f, default_flow_style=False, indent=2)
        
        logger.info(f"Configuration saved to {config_path}")
