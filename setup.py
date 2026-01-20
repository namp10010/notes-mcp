#!/usr/bin/env python3
"""
Notes MCP Server - A local note-taking Model Context Protocol server.
"""

from setuptools import setup, find_packages
import os

# Read README file
def read_readme():
    readme_path = os.path.join(os.path.dirname(__file__), 'README.md')
    if os.path.exists(readme_path):
        with open(readme_path, 'r', encoding='utf-8') as f:
            return f.read()
    return "Notes MCP Server - A local note-taking Model Context Protocol server."

# Read requirements
def read_requirements():
    requirements_path = os.path.join(os.path.dirname(__file__), 'requirements.txt')
    with open(requirements_path, 'r', encoding='utf-8') as f:
        return [line.strip() for line in f if line.strip() and not line.startswith('#')]

setup(
    name="notes-mcp",
    version="0.1.0",
    description="A local note-taking Model Context Protocol server",
    long_description=read_readme(),
    long_description_content_type="text/markdown",
    author="Notes MCP Team",
    author_email="",
    url="https://github.com/notes-mcp/notes-mcp",
    packages=find_packages(),
    include_package_data=True,
    install_requires=read_requirements(),
    python_requires=">=3.8",
    entry_points={
        'console_scripts': [
            'notes-mcp=notes_mcp.server:main',
            'notes-cli=notes_mcp.cli_tools:main',
        ],
    },
    classifiers=[
        "Development Status :: 3 - Alpha",
        "Intended Audience :: Developers",
        "License :: OSI Approved :: MIT License",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.8",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
    ],
    keywords="notes mcp model-context-protocol markdown search",
    project_urls={
        "Bug Reports": "https://github.com/notes-mcp/notes-mcp/issues",
        "Source": "https://github.com/notes-mcp/notes-mcp",
    },
)
