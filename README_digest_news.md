# News Sentiment Analyzer (`digest_news.py`)

This script analyzes the sentiment of news articles scraped by `news_scraper.py` using OpenAI's API. It reads the scraped data files and analyzes the sentiment based on article metadata (tags and summaries).

## Features

- **Automatic Data Loading**: Reads all JSON data files from the `data/` directory
- **Intelligent Filtering**: Only analyzes articles with meaningful metadata (tags or summaries)
- **Sentiment Analysis**: Uses OpenAI API to determine sentiment, emotional tone, and themes
- **Comprehensive Reporting**: Provides both summary statistics and detailed analysis
- **Flexible Configuration**: Supports both OpenAI API and local AI models

## Requirements

```bash
pip install openai
```

## Usage

### Option 1: Using OpenAI API

Set your OpenAI API key as an environment variable:

```powershell
# Windows PowerShell
$env:OPENAI_API_KEY='your-api-key-here'
python digest_news.py
```

```bash
# Linux/Mac
export OPENAI_API_KEY='your-api-key-here'
python digest_news.py
```

### Option 2: Using Local AI Model

If you have a local AI model running (e.g., using LM Studio, Ollama, or similar):

```powershell
# Windows PowerShell
$env:BASE_URL='http://127.0.0.1:1234/v1'
$env:OPENAI_API_KEY='notneeded'
python digest_news.py
```

### Option 3: Demo Mode (No API)

Simply run without any API key to see how the script works with dummy data:

```bash
python digest_news.py
```

## Output

The script provides:

1. **Loading Summary**: Shows how many articles were loaded from each source
2. **Per-Source Analysis**: Sentiment distribution and emotional tones for each news source
3. **Overall Summary**: Combined statistics across all sources
4. **Detailed Results**: Top 5 articles with complete analysis

### Example Output

```
News Sentiment Analyzer
======================

Loading articles from data files...
Loading articles from Ars_Technica.json...
  Loaded 20 articles with analyzable metadata
Loading articles from BBC_Science_and_Environment.json...
  Loaded 47 articles with analyzable metadata

Found 122 articles across 4 sources
Starting sentiment analysis...

Analyzing Ars Technica (20 articles)...
  Analyzing article 1/20: AI industry horrified to face largest copyright...

=== Sentiment Analysis Summary for Ars Technica ===
Total articles analyzed: 20

Sentiment Distribution:
  Negative: 8 (40.0%)
  Neutral: 7 (35.0%)
  Positive: 5 (25.0%)

Average Confidence: 0.82

Top Emotional Tones:
  concerning: 6
  informative: 5
  alarming: 4
```

## Configuration

The script supports several environment variables:

- `OPENAI_API_KEY`: Your OpenAI API key
- `BASE_URL`: URL for your local AI model (default: http://127.0.0.1:1234/v1)

## Data Requirements

The script expects data files created by `news_scraper.py` in the `data/` directory. Each JSON file should contain:

```json
{
  "source_name": "Source Name",
  "content": [
    {
      "title": "Article Title",
      "url": "https://example.com/article",
      "metadata": {
        "tags": ["tag1", "tag2"],
        "summary": "Article summary text"
      }
    }
  ]
}
```

Articles without tags or summaries are automatically filtered out.

## Troubleshooting

1. **No articles found**: Make sure you've run `news_scraper.py` first to scrape data
2. **API errors**: Check your API key and internet connection
3. **Local AI not working**: Ensure your local AI server is running and accessible

## Local AI Setup Examples

### LM Studio
1. Download and install LM Studio
2. Load a model (e.g., Llama 3 or similar)
3. Start the local server (usually runs on port 1234)
