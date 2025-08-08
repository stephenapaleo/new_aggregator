"""
JSON storage implementation for scraped content.

Provides robust JSON-based storage with proper formatting,
validation, and incremental update capabilities.
"""

import json
import os
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional
from loguru import logger

from ..core.base_scraper import ScrapedContent


class JSONStorage:
    """
    JSON file storage for scraped content.
    
    Organizes content by source with proper formatting and supports
    incremental updates, data validation, and content deduplication.
    """
    
    def __init__(self, storage_path: str, indent: int = 2):
        """
        Initialize JSON storage.
        
        Args:
            storage_path: Base directory for storing JSON files
            indent: JSON formatting indentation level
        """
        self.storage_path = Path(storage_path)
        self.indent = indent
        
        # Create storage directory if it doesn't exist
        self.storage_path.mkdir(parents=True, exist_ok=True)
        
        logger.info(f"JSON storage initialized at {self.storage_path}")
    
    def _get_source_file_path(self, source_name: str) -> Path:
        """Get the file path for a specific source."""
        # Sanitize source name for filename
        safe_name = "".join(c for c in source_name if c.isalnum() or c in (' ', '-', '_')).strip()
        safe_name = safe_name.replace(' ', '_')
        return self.storage_path / f"{safe_name}.json"
    
    def _get_metadata_file_path(self, source_name: str) -> Path:
        """Get the metadata file path for a specific source."""
        # Sanitize source name for filename
        safe_name = "".join(c for c in source_name if c.isalnum() or c in (' ', '-', '_')).strip()
        safe_name = safe_name.replace(' ', '_')
        return self.storage_path / f"{safe_name}_metadata.json"
    
    def save_content(self, content: List[ScrapedContent], source_name: str) -> str:
        """
        Save content to JSON file, replacing existing content.
        
        Args:
            content: List of ScrapedContent objects to save
            source_name: Name of the source (used for filename)
            
        Returns:
            Path to the saved file
        """
        file_path = self._get_source_file_path(source_name)
        
        try:
            # Convert content to serializable format
            content_data = [item.to_dict() for item in content]
            
            # Create file data structure
            file_data = {
                'source_name': source_name,
                'last_updated': datetime.utcnow().isoformat(),
                'content_count': len(content_data),
                'content': content_data
            }
            
            # Write to file with atomic operation
            temp_path = file_path.with_suffix('.tmp')
            with open(temp_path, 'w', encoding='utf-8') as f:
                json.dump(file_data, f, indent=self.indent, ensure_ascii=False)
            
            # Atomic rename
            temp_path.replace(file_path)
            
            # Save metadata
            self._save_metadata(source_name, len(content_data))
            
            logger.info(f"Saved {len(content_data)} items to {file_path}")
            return str(file_path)
            
        except Exception as e:
            logger.error(f"Failed to save content for {source_name}: {e}")
            raise
    
    def load_content(self, source_name: str) -> List[ScrapedContent]:
        """
        Load content from JSON file.
        
        Args:
            source_name: Name of the source to load
            
        Returns:
            List of ScrapedContent objects
        """
        file_path = self._get_source_file_path(source_name)
        
        if not file_path.exists():
            logger.debug(f"No existing content file for {source_name}")
            return []
        
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                file_data = json.load(f)
            
            content_data = file_data.get('content', [])
            content_objects = []
            
            for item_data in content_data:
                try:
                    content_obj = ScrapedContent.from_dict(item_data)
                    content_objects.append(content_obj)
                except Exception as e:
                    logger.warning(f"Failed to parse content item: {e}")
                    continue
            
            logger.info(f"Loaded {len(content_objects)} items from {file_path}")
            return content_objects
            
        except Exception as e:
            logger.error(f"Failed to load content for {source_name}: {e}")
            return []
    
    def append_content(self, new_content: List[ScrapedContent], source_name: str) -> str:
        """
        Append new content to existing JSON file, avoiding duplicates.
        
        Args:
            new_content: List of new ScrapedContent objects
            source_name: Name of the source
            
        Returns:
            Path to the updated file
        """
        # Load existing content
        existing_content = self.load_content(source_name)
        
        # Create set of existing content hashes for deduplication
        existing_hashes = {item.content_hash for item in existing_content}
        
        # Filter out duplicates
        unique_new_content = []
        for item in new_content:
            if item.content_hash not in existing_hashes:
                unique_new_content.append(item)
                existing_hashes.add(item.content_hash)
        
        if not unique_new_content:
            logger.info(f"No new unique content to append for {source_name}")
            return str(self._get_source_file_path(source_name))
        
        # Combine existing and new content
        all_content = existing_content + unique_new_content
        
        # Sort by scraped_at timestamp (newest first)
        all_content.sort(key=lambda x: x.scraped_at, reverse=True)
        
        # Save combined content
        file_path = self.save_content(all_content, source_name)
        
        logger.info(f"Appended {len(unique_new_content)} new items to {source_name}")
        return file_path
    
    def _save_metadata(self, source_name: str, content_count: int):
        """Save metadata about the source."""
        metadata_path = self._get_metadata_file_path(source_name)
        
        metadata = {
            'source_name': source_name,
            'content_count': content_count,
            'last_updated': datetime.utcnow().isoformat(),
            'file_path': str(self._get_source_file_path(source_name))
        }
        
        try:
            with open(metadata_path, 'w', encoding='utf-8') as f:
                json.dump(metadata, f, indent=self.indent, ensure_ascii=False)
        except Exception as e:
            logger.warning(f"Failed to save metadata for {source_name}: {e}")
    
    def get_source_metadata(self, source_name: str) -> Dict[str, Any]:
        """Get metadata for a specific source."""
        metadata_path = self._get_metadata_file_path(source_name)
        
        if not metadata_path.exists():
            return {}
        
        try:
            with open(metadata_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            logger.warning(f"Failed to load metadata for {source_name}: {e}")
            return {}
    
    def list_sources(self) -> List[str]:
        """List all available sources."""
        sources = []
        
        for file_path in self.storage_path.glob("*.json"):
            if not file_path.name.endswith('_metadata.json'):
                # Extract source name from filename
                source_name = file_path.stem.replace('_', ' ')
                sources.append(source_name)
        
        return sorted(sources)
    
    def get_content_count(self, source_name: str) -> int:
        """Get the number of content items for a source."""
        metadata = self.get_source_metadata(source_name)
        return metadata.get('content_count', 0)
    
    def delete_source(self, source_name: str) -> bool:
        """
        Delete all files for a specific source.
        
        Args:
            source_name: Name of source to delete
            
        Returns:
            True if deletion was successful
        """
        try:
            content_path = self._get_source_file_path(source_name)
            metadata_path = self._get_metadata_file_path(source_name)
            
            if content_path.exists():
                content_path.unlink()
                logger.info(f"Deleted content file: {content_path}")
            
            if metadata_path.exists():
                metadata_path.unlink()
                logger.info(f"Deleted metadata file: {metadata_path}")
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to delete source {source_name}: {e}")
            return False
    
    def cleanup_old_content(self, source_name: str, keep_days: int = 30):
        """
        Remove content older than specified days.
        
        Args:
            source_name: Source to clean up
            keep_days: Number of days to keep content
        """
        content = self.load_content(source_name)
        
        if not content:
            return
        
        cutoff_date = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
        cutoff_date = cutoff_date.replace(day=cutoff_date.day - keep_days)
        
        filtered_content = [
            item for item in content 
            if item.scraped_at and item.scraped_at >= cutoff_date
        ]
        
        if len(filtered_content) < len(content):
            removed_count = len(content) - len(filtered_content)
            self.save_content(filtered_content, source_name)
            logger.info(f"Cleaned up {removed_count} old items from {source_name}")
    
    def get_storage_stats(self) -> Dict[str, Any]:
        """Get statistics about stored content."""
        sources = self.list_sources()
        total_items = 0
        source_stats = {}
        
        for source_name in sources:
            count = self.get_content_count(source_name)
            total_items += count
            source_stats[source_name] = count
        
        return {
            'total_sources': len(sources),
            'total_items': total_items,
            'storage_path': str(self.storage_path),
            'source_breakdown': source_stats
        }
