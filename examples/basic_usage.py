#!/usr/bin/env python3
"""
Basic usage example for NewsThingScraper.

Demonstrates how to use the scraper programmatically for simple
web scraping and RSS feed processing tasks.
"""

import asyncio
import sys
from pathlib import Path

# Add parent directory to path to import scraper
sys.path.append(str(Path(__file__).parent.parent))

from scraper import WebScraper, RSSReader, JSONStorage, ScraperConfig
from scraper.config.settings import SourceConfig


async def basic_web_scraping_example():
    """Example of basic web scraping."""
    print("=== Basic Web Scraping Example ===")
    
    # Create configuration
    config = ScraperConfig(
        storage_path="./examples_output",
        user_agent="Mozilla/5.0 (compatible; ExampleBot/1.0)",
        timeout=15
    )
    
    # Create web scraper
    web_scraper = WebScraper(config)
    
    # Define a source to scrape
    source = SourceConfig(
        name="Example News",
        type="web",
        url="https://httpbin.org/html",  # Test URL that returns HTML
        rate_limit=1.0,
        selectors={
            "title": "h1",
            "content": "body p",
        }
    )
    
    try:
        # Scrape the source
        content = await web_scraper.scrape(source)
        
        if content:
            print(f"Successfully scraped {len(content)} items")
            for item in content:
                print(f"Title: {item.title}")
                print(f"URL: {item.url}")
                print(f"Content length: {len(item.content)} characters")
                print("---")
        else:
            print("No content was scraped")
            
    finally:
        await web_scraper.cleanup()


async def basic_rss_example():
    """Example of basic RSS feed processing."""
    print("\n=== Basic RSS Feed Example ===")
    
    # Create configuration
    config = ScraperConfig(
        storage_path="./examples_output",
        timeout=15
    )
    
    # Create RSS reader
    rss_reader = RSSReader(config)
    
    # Define RSS source
    source = SourceConfig(
        name="Example RSS",
        type="rss", 
        url="https://feeds.feedburner.com/oreilly/radar",  # O'Reilly Radar RSS
        rate_limit=0.5,
        max_items=5
    )
    
    try:
        # Parse the RSS feed
        content = await rss_reader.scrape(source)
        
        if content:
            print(f"Successfully parsed {len(content)} RSS items")
            for item in content:
                print(f"Title: {item.title}")
                print(f"Author: {item.author}")
                print(f"Published: {item.publish_date}")
                print(f"URL: {item.url}")
                print("---")
        else:
            print("No RSS items were parsed")
            
    finally:
        await rss_reader.cleanup()


async def json_storage_example():
    """Example of using JSON storage."""
    print("\n=== JSON Storage Example ===")
    
    # Create storage instance
    storage = JSONStorage("./examples_output", indent=2)
    
    # Example content (would normally come from scrapers)
    from scraper.core.base_scraper import ScrapedContent
    from datetime import datetime
    
    example_content = [
        ScrapedContent(
            source_name="Example Source",
            source_type="web",
            url="https://example.com/article1",
            title="Example Article 1",
            content="This is example content for article 1.",
            author="John Doe",
            publish_date=datetime.now(),
            metadata={"category": "tech"}
        ),
        ScrapedContent(
            source_name="Example Source",
            source_type="web", 
            url="https://example.com/article2",
            title="Example Article 2",
            content="This is example content for article 2.",
            author="Jane Smith",
            publish_date=datetime.now(),
            metadata={"category": "science"}
        )
    ]
    
    # Save content
    file_path = storage.save_content(example_content, "Example Source")
    print(f"Saved content to: {file_path}")
    
    # Load content back
    loaded_content = storage.load_content("Example Source")
    print(f"Loaded {len(loaded_content)} items from storage")
    
    # Show storage statistics
    stats = storage.get_storage_stats()
    print(f"Storage stats: {stats}")


async def main():
    """Run all examples."""
    print("NewsThingScraper - Basic Usage Examples")
    print("=" * 50)
    
    # Run examples
    await basic_web_scraping_example()
    await basic_rss_example()
    await json_storage_example()
    
    print("\n=== Examples Complete ===")
    print("Check ./examples_output/ for generated JSON files")


if __name__ == "__main__":
    asyncio.run(main())
