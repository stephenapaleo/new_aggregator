# NewsScraper

A comprehensive Python web scraper and RSS feed reader with robust error handling, rate limiting, and JSON storage capabilities.

## Features

- **Web Scraping**: Extract content from HTML pages using CSS selectors
- **RSS Feed Processing**: Parse RSS/Atom feeds with full metadata support  
- **JSON Storage**: Clean, organized JSON output with deduplication
- **Rate Limiting**: Respectful scraping with configurable delays
- **Error Handling**: Robust retry logic with exponential backoff
- **Async Support**: Concurrent processing for improved performance
- **Content Processing**: HTML cleaning and text normalization
- **Selenium Support**: JavaScript rendering for dynamic sites

## Quick Start

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure Sources

Edit `scraper/config/sources.yaml` to add your scraping targets:

```yaml
global_settings:
  storage_path: "./data"
  rate_limit: 1.0
  
sources:
  - name: "My News Site"
    type: "web"  
    url: "https://example.com/news"
    selectors:
      title: "h1.title"
      content: ".article-content"
      author: ".author"
      date: ".publish-date"
    
  - name: "My RSS Feed"
    type: "rss"
    url: "https://example.com/feed.xml"
    max_items: 20
```

### 3. Run the Scraper

```bash
# Scrape all configured sources
python news_scraper.py

# Scrape specific source only
python news_scraper.py --source "My News Site"

# Replace existing data instead of appending
python news_scraper.py --replace

# Show detailed statistics
python news_scraper.py --stats
```

## Configuration

### Source Types

**Web Sources** (`type: web`):
- `url`: Target webpage URL
- `selectors`: CSS selectors for content extraction
  - `title`: Article title selector
  - `content`: Main content selector  
  - `author`: Author name selector
  - `date`: Publication date selector
  - `wait_for`: Element to wait for (Selenium only)
- `rate_limit`: Seconds between requests to this domain
- `metadata.use_selenium`: Set to `true` for JavaScript-heavy sites

**RSS Sources** (`type: rss`):
- `url`: RSS/Atom feed URL
- `max_items`: Maximum number of items to fetch
- `rate_limit`: Seconds between requests

### Global Settings

```yaml
global_settings:
  storage_path: "./data"           # Where to save JSON files
  json_indent: 2                   # JSON formatting
  user_agent: "Mozilla/5.0..."     # User agent string
  timeout: 30                      # Request timeout in seconds
  max_concurrent: 5                # Max concurrent requests
  default_rate_limit: 1.0          # Default delay between requests
  clean_html: true                 # Remove HTML tags from content
  extract_links: true              # Extract links from content
  log_level: "INFO"                # Logging level
```

### Environment Variables

Create a `.env` file for environment-specific settings:

```bash
SCRAPER_STORAGE_PATH=./data
SCRAPER_USER_AGENT=Mozilla/5.0 (compatible; NewsBot/1.0)
SCRAPER_TIMEOUT=30
SCRAPER_MAX_CONCURRENT=5
SCRAPER_LOG_LEVEL=INFO
SCRAPER_LOG_FILE=scraper.log
```

## Output Format

Scraped content is saved as JSON files in the configured storage directory:

```json
{
  "source_name": "Example News Site",
  "last_updated": "2024-01-15T10:30:00",
  "content_count": 5,
  "content": [
    {
      "source_name": "Example News Site",
      "source_type": "web",
      "url": "https://example.com/article-1",
      "title": "Breaking News Article",
      "content": "Article content here...",
      "author": "John Doe",
      "publish_date": "2024-01-15T09:00:00",
      "scraped_at": "2024-01-15T10:30:00",
      "metadata": {
        "og_title": "Social media title",
        "description": "Meta description",
        "canonical_url": "https://example.com/article-1"
      },
      "content_hash": "abc123..."
    }
  ]
}
```

## Advanced Usage

### Selenium for JavaScript Sites

For sites that require JavaScript rendering:

```yaml
sources:
  - name: "SPA Website"
    type: "web"
    url: "https://spa-site.com"
    selectors:
      title: "h1"
      content: ".dynamic-content"
      wait_for: ".dynamic-content"  # Wait for this to load
    metadata:
      use_selenium: true
```

### Custom Rate Limiting

Set different delays for different domains:

```yaml
sources:
  - name: "Slow Site"
    type: "web"
    url: "https://slow-site.com"
    rate_limit: 3.0  # 3 seconds between requests
    
  - name: "Fast API"
    type: "rss"  
    url: "https://fast-api.com/feed"
    rate_limit: 0.1  # 100ms between requests
```

### Content Filtering

The scraper automatically:
- Removes duplicate content based on content hash
- Validates content quality (length, suspicious patterns)
- Cleans HTML and normalizes text formatting
- Extracts metadata from HTML meta tags and Open Graph

## Error Handling

The scraper includes robust error handling:

- **Retry Logic**: Automatic retries with exponential backoff for transient failures
- **Rate Limiting**: Prevents overwhelming target servers
- **Content Validation**: Filters out error pages and invalid content
- **Graceful Degradation**: Continues processing other sources if one fails

## Logging

Detailed logging helps track scraping progress and debug issues:

```bash
# View logs in real-time
tail -f scraper.log

# Set log level
export SCRAPER_LOG_LEVEL=DEBUG
python news_scraper.py
```

## Development

### Project Structure

```
scraper/
├── core/           # Core scraping implementations
├── storage/        # JSON storage utilities  
├── config/         # Configuration management
└── utils/          # Utility functions
```

### Running Tests

```bash
# Install test dependencies
pip install pytest pytest-asyncio

# Run tests
pytest tests/
```

## Troubleshooting

### Common Issues

**Selenium WebDriver Issues**:
- Install ChromeDriver: `npm install -g chromedriver`
- Or use webdriver-manager: `pip install webdriver-manager`

**Rate Limiting**:
- Increase `rate_limit` values if getting blocked
- Check target site's robots.txt for guidance

**Content Extraction**:
- Use browser dev tools to find correct CSS selectors
- Test selectors with `document.querySelector()` in browser console

**JavaScript Heavy Sites**:
- Set `use_selenium: true` in source metadata
- Add `wait_for` selector to wait for content to load

### Getting Help

1. Check the logs for detailed error messages
2. Validate your CSS selectors in browser dev tools
3. Test individual sources with `--source "Source Name"`
4. Use `--stats` to see storage information

## License

This project is open source and available under the MIT License.
