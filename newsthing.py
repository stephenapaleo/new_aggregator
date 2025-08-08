#!/usr/bin/env python3
"""
NewsThingScraper - Web Scraper and RSS Feed Reader

A comprehensive tool for scraping websites and RSS feeds with
robust error handling, rate limiting, and JSON storage.
"""

import asyncio
import argparse
import sys
from pathlib import Path
from typing import List, Dict
from loguru import logger

from scraper import WebScraper, RSSReader, JSONStorage, ScraperConfig
from scraper.core.base_scraper import ScrapedContent


class NewsThingScraper:
    """Main orchestrator for the scraping application."""
    
    def __init__(self, config_path: str = "scraper/config/sources.yaml"):
        """Initialize scraper with configuration."""
        self.config = ScraperConfig.from_yaml(config_path)
        
        # Override with environment variables if present
        env_config = ScraperConfig.from_env()
        if env_config.storage_path != "./data":  # If env var was set
            self.config.storage_path = env_config.storage_path
        
        # Validate configuration
        if not self.config.validate():
            logger.error("Configuration validation failed")
            sys.exit(1)
        
        # Initialize components
        self.web_scraper = WebScraper(self.config)
        self.rss_reader = RSSReader(self.config)
        self.storage = JSONStorage(self.config.storage_path, self.config.json_indent)
        
        # Configure logging
        self._setup_logging()
    
    def _setup_logging(self):
        """Configure logging based on settings."""
        logger.remove()  # Remove default handler
        
        # Console logging
        logger.add(
            sys.stderr,
            level=self.config.log_level,
            format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>"
        )
        
        # File logging if configured
        if self.config.log_file:
            logger.add(
                self.config.log_file,
                level=self.config.log_level,
                rotation="10 MB",
                retention="1 week",
                format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} - {message}"
            )
    
    async def scrape_source(self, source_config) -> List[ScrapedContent]:
        """Scrape a single source."""
        if not source_config.enabled:
            logger.info(f"Skipping disabled source: {source_config.name}")
            return []
        
        logger.info(f"Processing source: {source_config.name} ({source_config.type})")
        
        if source_config.type == 'web':
            return await self.web_scraper.scrape(source_config)
        elif source_config.type == 'rss':
            return await self.rss_reader.scrape(source_config)
        else:
            logger.error(f"Unknown source type: {source_config.type}")
            return []
    
    async def scrape_all_sources(self, append_mode: bool = True) -> Dict[str, int]:
        """
        Scrape all configured sources.
        
        Args:
            append_mode: If True, append to existing data. If False, replace.
            
        Returns:
            Dictionary of source_name -> item_count
        """
        if not self.config.sources:
            logger.warning("No sources configured")
            return {}
        
        results = {}
        
        # Create semaphore to limit concurrent requests
        semaphore = asyncio.Semaphore(self.config.max_concurrent)
        
        async def scrape_with_semaphore(source_config):
            async with semaphore:
                return await self.scrape_source(source_config)
        
        # Process all sources concurrently
        logger.info(f"Starting to process {len(self.config.sources)} sources")
        
        tasks = [scrape_with_semaphore(source) for source in self.config.sources]
        source_results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Process results and save to storage
        for source_config, content_result in zip(self.config.sources, source_results):
            if isinstance(content_result, Exception):
                logger.error(f"Source {source_config.name} failed: {content_result}")
                results[source_config.name] = 0
                continue
            
            content_items = content_result
            if content_items:
                try:
                    if append_mode:
                        self.storage.append_content(content_items, source_config.name)
                    else:
                        self.storage.save_content(content_items, source_config.name)
                    
                    results[source_config.name] = len(content_items)
                    logger.info(f"Saved {len(content_items)} items from {source_config.name}")
                except Exception as e:
                    logger.error(f"Failed to save content from {source_config.name}: {e}")
                    results[source_config.name] = 0
            else:
                results[source_config.name] = 0
        
        return results
    
    async def cleanup(self):
        """Clean up resources."""
        await self.web_scraper.cleanup()
        await self.rss_reader.cleanup()
    
    def print_stats(self):
        """Print storage statistics."""
        stats = self.storage.get_storage_stats()
        
        print("\n=== Scraper Statistics ===")
        print(f"Total Sources: {stats['total_sources']}")
        print(f"Total Items: {stats['total_items']}")
        print(f"Storage Path: {stats['storage_path']}")
        print("\nSource Breakdown:")
        
        for source_name, count in stats['source_breakdown'].items():
            print(f"  {source_name}: {count} items")


async def main():
    """Main entry point for the application."""
    parser = argparse.ArgumentParser(description="NewsThingScraper - Web and RSS scraper")
    parser.add_argument(
        "--config", 
        default="scraper/config/sources.yaml",
        help="Path to configuration file (default: scraper/config/sources.yaml)"
    )
    parser.add_argument(
        "--replace", 
        action="store_true",
        help="Replace existing data instead of appending"
    )
    parser.add_argument(
        "--stats", 
        action="store_true",
        help="Show storage statistics after scraping"
    )
    parser.add_argument(
        "--source",
        help="Scrape only the specified source name"
    )
    
    args = parser.parse_args()
    
    # Initialize scraper
    scraper = NewsThingScraper(args.config)
    
    try:
        # Filter sources if specific source requested
        if args.source:
            matching_sources = [s for s in scraper.config.sources if s.name == args.source]
            if not matching_sources:
                logger.error(f"Source '{args.source}' not found in configuration")
                sys.exit(1)
            scraper.config.sources = matching_sources
        
        # Run scraping
        append_mode = not args.replace
        results = await scraper.scrape_all_sources(append_mode)
        
        # Print results
        total_items = sum(results.values())
        print(f"\n=== Scraping Complete ===")
        print(f"Total items scraped: {total_items}")
        
        for source_name, count in results.items():
            status = "✓" if count > 0 else "✗"
            print(f"{status} {source_name}: {count} items")
        
        # Show stats if requested
        if args.stats:
            scraper.print_stats()
        
    except KeyboardInterrupt:
        logger.info("Scraping interrupted by user")
    except Exception as e:
        logger.error(f"Scraping failed: {e}")
        sys.exit(1)
    finally:
        await scraper.cleanup()


if __name__ == "__main__":
    asyncio.run(main())