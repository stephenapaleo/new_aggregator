"""
Tests for JSON storage functionality.

Tests the JSON storage implementation including content saving,
loading, appending, and deduplication capabilities.
"""

import unittest
import tempfile
import shutil
from datetime import datetime
from pathlib import Path

from scraper.storage.json_storage import JSONStorage
from scraper.core.base_scraper import ScrapedContent


class TestJSONStorage(unittest.TestCase):
    """Test cases for JSONStorage class."""
    
    def setUp(self):
        """Set up test environment."""
        self.temp_dir = tempfile.mkdtemp()
        self.storage = JSONStorage(self.temp_dir, indent=2)
        
        # Create sample content
        self.sample_content = [
            ScrapedContent(
                source_name="Test Source",
                source_type="web",
                url="https://example.com/1",
                title="Test Article 1",
                content="Content of test article 1",
                author="Author One",
                publish_date=datetime(2024, 1, 1, 12, 0, 0),
                metadata={"category": "test"}
            ),
            ScrapedContent(
                source_name="Test Source", 
                source_type="web",
                url="https://example.com/2",
                title="Test Article 2",
                content="Content of test article 2",
                author="Author Two",
                publish_date=datetime(2024, 1, 2, 12, 0, 0),
                metadata={"category": "test"}
            )
        ]
    
    def tearDown(self):
        """Clean up test environment."""
        shutil.rmtree(self.temp_dir)
    
    def test_save_and_load_content(self):
        """Test saving and loading content."""
        # Save content
        file_path = self.storage.save_content(self.sample_content, "Test Source")
        
        # Verify file was created
        self.assertTrue(Path(file_path).exists())
        
        # Load content back
        loaded_content = self.storage.load_content("Test Source")
        
        # Verify content matches
        self.assertEqual(len(loaded_content), len(self.sample_content))
        self.assertEqual(loaded_content[0].title, self.sample_content[0].title)
        self.assertEqual(loaded_content[0].url, self.sample_content[0].url)
    
    def test_append_content(self):
        """Test appending new content."""
        # Save initial content
        self.storage.save_content(self.sample_content[:1], "Test Source")
        
        # Append new content
        new_content = self.sample_content[1:]
        self.storage.append_content(new_content, "Test Source")
        
        # Load all content
        loaded_content = self.storage.load_content("Test Source")
        
        # Verify all content is present
        self.assertEqual(len(loaded_content), 2)
    
    def test_deduplication(self):
        """Test content deduplication."""
        # Save content
        self.storage.save_content(self.sample_content, "Test Source")
        
        # Try to append duplicate content
        duplicate_content = [self.sample_content[0]]  # Same content
        self.storage.append_content(duplicate_content, "Test Source")
        
        # Load content
        loaded_content = self.storage.load_content("Test Source")
        
        # Should still have only 2 unique items
        self.assertEqual(len(loaded_content), 2)
    
    def test_list_sources(self):
        """Test listing available sources."""
        # Save content for multiple sources
        self.storage.save_content(self.sample_content, "Source One")
        self.storage.save_content(self.sample_content, "Source Two")
        
        # List sources
        sources = self.storage.list_sources()
        
        # Verify sources are listed
        self.assertIn("Source One", sources)
        self.assertIn("Source Two", sources)
    
    def test_storage_stats(self):
        """Test storage statistics."""
        # Save content
        self.storage.save_content(self.sample_content, "Test Source")
        
        # Get stats
        stats = self.storage.get_storage_stats()
        
        # Verify stats
        self.assertEqual(stats['total_sources'], 1)
        self.assertEqual(stats['total_items'], 2)
        self.assertIn("Test Source", stats['source_breakdown'])
    
    def test_empty_source(self):
        """Test loading from non-existent source."""
        content = self.storage.load_content("Non Existent")
        self.assertEqual(len(content), 0)


if __name__ == '__main__':
    unittest.main()
