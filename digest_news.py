#!/usr/bin/env python3
"""
News Sentiment Analyzer

Reads scraped news data from newsthing.py and analyzes sentiment
of articles using OpenAI API based on metadata tags and summaries.
"""

import json
import os
import sys
from pathlib import Path
from typing import List, Dict, Any, Optional
from dataclasses import dataclass
from datetime import datetime

import openai
from openai import OpenAI


@dataclass
class ArticleMetadata:
    """Represents the metadata of a scraped article for sentiment analysis."""
    source_name: str
    title: str
    url: str
    tags: List[str]
    summary: str
    publish_date: str
    content_snippet: str = ""


class NewsDataReader:
    """Reads and parses news data files created by newsthing.py"""
    
    def __init__(self, data_directory: str = "data"):
        self.data_directory = Path(data_directory)
        
    def get_data_files(self) -> List[Path]:
        """Get all JSON data files (excluding metadata files)."""
        if not self.data_directory.exists():
            raise FileNotFoundError(f"Data directory '{self.data_directory}' not found")
        
        data_files = []
        for file_path in self.data_directory.glob("*.json"):
            # Skip metadata files
            if not file_path.name.endswith("_metadata.json"):
                data_files.append(file_path)
        
        return sorted(data_files)
    
    def load_articles_from_file(self, file_path: Path) -> List[ArticleMetadata]:
        """Load articles from a single JSON data file."""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            articles = []
            content_items = data.get('content', [])
            
            for item in content_items:
                # Extract metadata
                metadata = item.get('metadata', {})
                tags = metadata.get('tags', [])
                summary = metadata.get('summary', '')
                
                # Skip articles with no meaningful metadata for sentiment analysis
                if not tags and not summary.strip():
                    continue
                
                # Create a short content snippet (first 200 chars)
                content = item.get('content', '')
                if isinstance(content, str):
                    content_snippet = content[:200].strip()
                    # Remove HTML tags for cleaner snippet
                    import re
                    content_snippet = re.sub(r'<[^>]+>', '', content_snippet)
                else:
                    content_snippet = ""
                
                article = ArticleMetadata(
                    source_name=item.get('source_name', ''),
                    title=item.get('title', ''),
                    url=item.get('url', ''),
                    tags=tags,
                    summary=summary.strip(),
                    publish_date=item.get('publish_date', ''),
                    content_snippet=content_snippet
                )
                articles.append(article)
            
            return articles
            
        except Exception as e:
            print(f"Error loading file {file_path}: {e}")
            return []
    
    def load_all_articles(self) -> Dict[str, List[ArticleMetadata]]:
        """Load all articles from all data files, grouped by source."""
        data_files = self.get_data_files()
        all_articles = {}
        
        for file_path in data_files:
            print(f"Loading articles from {file_path.name}...")
            articles = self.load_articles_from_file(file_path)
            
            if articles:
                source_name = articles[0].source_name
                all_articles[source_name] = articles
                print(f"  Loaded {len(articles)} articles with analyzable metadata")
            else:
                print(f"  No articles with analyzable metadata found")
        
        return all_articles


class SentimentAnalyzer:
    """Analyzes sentiment of articles using OpenAI API."""
    
    def __init__(self, api_key: Optional[str] = None, base_url: Optional[str] = None):
        """
        Initialize the sentiment analyzer.
        
        Args:
            api_key: OpenAI API key. If None, will try to get from environment.
            base_url: Custom base URL for OpenAI API (e.g., for local models).
        """
        if api_key is None:
            api_key = os.getenv('OPENAI_API_KEY')
            if not api_key:
                print("Warning: No OpenAI API key provided. Set OPENAI_API_KEY environment variable.")
                print("Using placeholder configuration - sentiment analysis will not work.")
                api_key = "placeholder"
        
        # Set up client with custom base URL if provided
        client_kwargs = {"api_key": api_key}
        if base_url is None:
            base_url = os.getenv('BASE_URL')
        
        client_kwargs["base_url"] = base_url
            
        self.client = OpenAI(**client_kwargs)
        self.api_available = api_key != "placeholder"
    
    def analyze_article_sentiment(self, article: ArticleMetadata) -> Dict[str, Any]:
        """Analyze sentiment of a single article."""
        if not self.api_available:
            return {
                "sentiment": "unknown",
                "confidence": 0.0,
                "reasoning": "API not available",
                "themes": [],
                "emotional_tone": "neutral"
            }
        
        # Prepare the prompt for analysis
        tags_text = ", ".join(article.tags) if article.tags else "No tags"
        
        prompt = f"""
Analyze the sentiment and emotional tone of this news article based on its metadata:

Title: {article.title}
Summary: {article.summary}
Tags: {tags_text}
Source: {article.source_name}

Please provide a JSON response with the following fields:
- sentiment: "positive", "negative", or "neutral"
- confidence: float between 0.0 and 1.0
- reasoning: brief explanation of the sentiment assessment
- themes: list of main themes/topics identified
- emotional_tone: more nuanced emotional descriptor (e.g., "optimistic", "concerning", "informative", "alarming", etc.)

Focus on the overall emotional impact and tone rather than just positive/negative news content.
"""
        
        try:
            response = self.client.responses.create(
                model="openai/gpt-oss-20b",
                instructions = "You are an expert in sentiment analysis and emotional tone assessment. Always respond with valid JSON.",
                input = prompt,
                temperature=0.3
            )
            
            # Parse the JSON response
            result_text = response.output_text.strip()
            
            # Try to extract JSON from the response
            try:
                # Look for JSON block in the response
                import re
                json_match = re.search(r'\{.*\}', result_text, re.DOTALL)
                if json_match:
                    result = json.loads(json_match.group())
                else:
                    result = json.loads(result_text)
            except json.JSONDecodeError:
                # Fallback if JSON parsing fails
                return {
                    "sentiment": "neutral",
                    "confidence": 0.5,
                    "reasoning": "Failed to parse AI response",
                    "themes": article.tags,
                    "emotional_tone": "uncertain"
                }
            
            return result
            
        except Exception as e:
            print(f"Error analyzing sentiment for article '{article.title}': {e}")
            return {
                "sentiment": "error",
                "confidence": 0.0,
                "reasoning": f"API error: {str(e)}",
                "themes": article.tags,
                "emotional_tone": "error"
            }
    
    def analyze_articles(self, articles: List[ArticleMetadata]) -> List[Dict[str, Any]]:
        """Analyze sentiment for multiple articles."""
        results = []
        
        for i, article in enumerate(articles):
            print(f"  Analyzing article {i+1}/{len(articles)}: {article.title[:50]}...")
            
            sentiment_result = self.analyze_article_sentiment(article)
            
            # Combine article metadata with sentiment analysis
            result = {
                "article": article,
                "sentiment_analysis": sentiment_result
            }
            results.append(result)
        
        return results


def print_sentiment_summary(results: List[Dict[str, Any]], source_name: str):
    """Print a summary of sentiment analysis results."""
    print(f"\n=== Sentiment Analysis Summary for {source_name} ===")
    print(f"Total articles analyzed: {len(results)}")
    
    # Count sentiments
    sentiment_counts = {"positive": 0, "negative": 0, "neutral": 0, "error": 0, "unknown": 0}
    total_confidence = 0
    emotional_tones = {}
    
    for result in results:
        sentiment = result["sentiment_analysis"]["sentiment"]
        confidence = result["sentiment_analysis"]["confidence"]
        tone = result["sentiment_analysis"]["emotional_tone"]
        
        sentiment_counts[sentiment] = sentiment_counts.get(sentiment, 0) + 1
        total_confidence += confidence
        emotional_tones[tone] = emotional_tones.get(tone, 0) + 1
    
    # Print sentiment distribution
    print("\nSentiment Distribution:")
    for sentiment, count in sentiment_counts.items():
        if count > 0:
            percentage = (count / len(results)) * 100
            print(f"  {sentiment.capitalize()}: {count} ({percentage:.1f}%)")
    
    # Print average confidence
    if len(results) > 0:
        avg_confidence = total_confidence / len(results)
        print(f"\nAverage Confidence: {avg_confidence:.2f}")
    
    # Print top emotional tones
    if emotional_tones:
        print("\nTop Emotional Tones:")
        sorted_tones = sorted(emotional_tones.items(), key=lambda x: x[1], reverse=True)
        for tone, count in sorted_tones[:5]:
            print(f"  {tone}: {count}")


def print_detailed_results(results: List[Dict[str, Any]], limit: int = 5):
    """Print detailed results for top articles."""
    print(f"\n=== Detailed Analysis (Top {limit} Articles) ===")
    
    for i, result in enumerate(results[:limit]):
        article = result["article"]
        analysis = result["sentiment_analysis"]
        
        print(f"\n{i+1}. {article.title}")
        print(f"   Source: {article.source_name}")
        print(f"   URL: {article.url}")
        print(f"   Sentiment: {analysis['sentiment'].upper()} (confidence: {analysis['confidence']:.2f})")
        print(f"   Emotional Tone: {analysis['emotional_tone']}")
        print(f"   Summary: {article.summary[:100]}...")
        print(f"   Tags: {', '.join(article.tags) if article.tags else 'None'}")
        print(f"   Reasoning: {analysis['reasoning']}")


def main():
    """Main function to run the sentiment analysis."""
    print("News Sentiment Analyzer")
    print("======================")
    
    # Initialize data reader
    reader = NewsDataReader()
    
    try:
        # Load all articles
        print("\nLoading articles from data files...")
        all_articles = reader.load_all_articles()
        
        if not all_articles:
            print("No articles found with analyzable metadata!")
            return
        
        # Initialize sentiment analyzer
        # You can customize these parameters:
        # - Set OPENAI_API_KEY environment variable for real OpenAI API
        # - Or provide base_url for local AI models (e.g., "http://127.0.0.1:1234/v1")
        analyzer = SentimentAnalyzer()
        
        # Analyze sentiment for each source
        total_articles = sum(len(articles) for articles in all_articles.values())
        print(f"\nFound {total_articles} articles across {len(all_articles)} sources")
        print("Starting sentiment analysis...\n")
        
        all_results = {}
        
        for source_name, articles in all_articles.items():
            print(f"Analyzing {source_name} ({len(articles)} articles)...")
            results = analyzer.analyze_articles(articles)
            all_results[source_name] = results
            
            # Print summary for this source
            print_sentiment_summary(results, source_name)
        
        # Print overall summary
        print(f"\n{'='*60}")
        print("OVERALL SENTIMENT ANALYSIS COMPLETE")
        print(f"{'='*60}")
        
        total_analyzed = sum(len(results) for results in all_results.values())
        print(f"Total articles analyzed: {total_analyzed}")
        
        # Show detailed results for most interesting articles
        all_flat_results = []
        for source_results in all_results.values():
            all_flat_results.extend(source_results)
        
        # Sort by confidence for most reliable results
        all_flat_results.sort(key=lambda x: x["sentiment_analysis"]["confidence"], reverse=True)
        
        print_detailed_results(all_flat_results, limit=5)
        
    except FileNotFoundError as e:
        print(f"Error: {e}")
        print("Make sure you have run newsthing.py first to generate the data files.")
    except Exception as e:
        print(f"Unexpected error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()