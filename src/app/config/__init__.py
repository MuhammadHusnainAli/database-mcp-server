"""
Configuration for the MCP server (Pydantic settings from environment).
"""

from app.config.settings import Settings, get_settings

__all__ = ["Settings", "get_settings"]
