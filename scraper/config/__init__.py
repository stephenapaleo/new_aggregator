"""
Configuration management for the scraper.

Handles loading and validation of YAML configuration files,
environment variables, and application settings.
"""

from .settings import ScraperConfig, SourceConfig

__all__ = ["ScraperConfig", "SourceConfig"]
