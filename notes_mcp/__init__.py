"""
Notes MCP Server

A local note-taking Model Context Protocol server with intelligent indexing.
"""

__version__ = "0.1.0"
__author__ = "Notes MCP Team"
__email__ = ""

from .config import Config
from .utils import generate_ulid, format_timestamp, sanitize_filename

__all__ = [
    "Config",
    "generate_ulid", 
    "format_timestamp",
    "sanitize_filename",
]
