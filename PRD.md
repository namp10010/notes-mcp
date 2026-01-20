# Note-Taking MCP - Product Requirements Document

## Overview
Convert the current repository into a local note-taking Model Context Protocol (MCP) server that provides tools for creating, retrieving, finding, and searching markdown-based notes with intelligent indexing.

## Requirements

### 1. Repository Structure Analysis
- **Current State**: Empty repository
- **Target Structure**: Standard Python MCP server with similar structure to existing MCP implementations
- **Key Components**:
  - MCP server implementation
  - Note storage management
  - Index management system
  - Tool implementations

### 2. Note Storage System

#### File Format
- **Storage Format**: Markdown files
- **Location**: User-configured directory (default: `~/notes` or configurable via environment variable)
- **Filename Convention**: `<ULID>_<YYYYMMDDHHmmss>_<friendly_name>.md`
  - ULID: Universally Unique Lexicographically Sortable Identifier
  - YYYYMMDDHHmmss: Date and time in ISO format (24-hour)
  - friendly_name: URL-safe, descriptive name (max 50 chars)

#### File Structure
```markdown
---
title: Note Title
date: YYYY-MM-DD
tags: tag1;tag2;tag3
ulid: <ULID>
---

# Note Content

Note body in markdown format...
```

### 3. Index Management System

#### Database-First Design Principle
The index structure is designed to mirror a relational database schema for easy migration:

**Primary Table: notes**
```sql
CREATE TABLE notes (
    ulid VARCHAR(26) PRIMARY KEY,
    date_key VARCHAR(14) NOT NULL,  -- YYYYMMDDHHmmss for partitioning
    friendly_name VARCHAR(255) NOT NULL,
    title VARCHAR(500) NOT NULL,
    content TEXT NOT NULL,
    file_path VARCHAR(1000),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_accessed TIMESTAMP,
    file_size INTEGER,
    checksum VARCHAR(64)  -- SHA-256 for integrity
);
```

**Auxiliary Tables for Normalization**
```sql
CREATE TABLE note_tags (
    ulid VARCHAR(26) REFERENCES notes(ulid),
    tag VARCHAR(100) NOT NULL,
    PRIMARY KEY (ulid, tag)
);

CREATE TABLE note_frequent_words (
    ulid VARCHAR(26) REFERENCES notes(ulid),
    word VARCHAR(100) NOT NULL,
    frequency INTEGER NOT NULL,
    PRIMARY KEY (ulid, word)
);

CREATE TABLE note_metadata (
    ulid VARCHAR(26) REFERENCES notes(ulid),
    key VARCHAR(100) NOT NULL,
    value TEXT,
    PRIMARY KEY (ulid, key)
);
```

#### Index File
- **Filename**: `.notes_index.csv`
- **Location**: Same directory as notes
- **Format**: CSV with pipe (|) delimiter
- **Header Row**: `ulid|date_key|friendly_name|title|tags|frequent_words|summary|file_path|created_at|updated_at|last_accessed|file_size|checksum`
- **Sample Row**: `01H8X9V2P3R5Y7T8Q0W2E4R6T8Y0U2I3|20260120143000|meeting_notes|Project Meeting Notes|project;meeting;urgent|project:3;meeting:2;urgent:1|Discussed project timeline and deliverables. Team agreed on new milestones for next sprint.|/Users/nam/notes/01H8X9V2P3R5Y7T8Q0W2E4R6T8Y0U2I3_20260120143000_meeting_notes.md|2026-01-20T14:30:00Z|2026-01-20T14:30:00Z|2026-01-20T14:30:00Z|2048|a1b2c3d4e5f6...`

#### Column Specifications
1. **ulid**: Unique identifier (VARCHAR(26) PRIMARY KEY)
2. **date_key**: Date and time for partitioning (YYYYMMDDHHmmss, VARCHAR(14))
3. **friendly_name**: Human-readable name (VARCHAR(255))
4. **title**: Note title extracted from content (VARCHAR(500))
5. **tags**: Semicolon-separated user-defined tags (normalized in DB)
6. **frequent_words**: Semicolon-separated words with frequency (normalized in DB)
7. **summary**: 2-sentence summary (TEXT)
8. **file_path**: Full path to note file (VARCHAR(1000))
9. **created_at**: ISO timestamp of creation (TIMESTAMP)
10. **updated_at**: ISO timestamp of modification (TIMESTAMP)
11. **last_accessed**: ISO timestamp of last access (TIMESTAMP)
12. **file_size**: File size in bytes (INTEGER)
13. **checksum**: SHA-256 checksum for integrity (VARCHAR(64))

#### Index Updates
- Automatic index update on note creation/modification/access
- Index rebuild capability for existing notes
- Concurrent access handling with file locking

### 4. MCP Tools Implementation

#### 4.1 create_note
**Purpose**: Create a new note with automatic indexing

**Parameters**:
- `title` (string, required): Note title
- `content` (string, required): Markdown content
- `tags` (array of strings, optional): User-defined tags
- `friendly_name` (string, optional): Custom friendly name (auto-generated if not provided)
- `date` (string, optional): Custom date (defaults to current date)

**Returns**:
- `success` (boolean): Operation status
- `ulid` (string): Generated ULID
- `filename` (string): Created filename
- `message` (string): Status message

#### 4.2 get_note
**Purpose**: Retrieve a specific note by ULID or filename

**Parameters**:
- `identifier` (string, required): ULID or filename
- `include_metadata` (boolean, optional): Include frontmatter metadata
- `include_content` (boolean, optional): Include note body (default: true)

**Returns**:
- `success` (boolean): Operation status
- `note` (object): Note content and metadata
- `message` (string): Status message

#### 4.3 find_note
**Purpose**: Find notes by date range, tags, or friendly name pattern

**Parameters**:
- `date_from` (string, optional): Start date (YYYYMMDD)
- `date_to` (string, optional): End date (YYYYMMDD)
- `tags` (array of strings, optional): Filter by tags
- `friendly_name_pattern` (string, optional): Regex pattern for friendly name
- `limit` (integer, optional): Maximum results (default: 50)

**Returns**:
- `success` (boolean): Operation status
- `notes` (array): Array of matching notes with metadata
- `count` (integer): Total matches found
- `message` (string): Status message

#### 4.4 search_note
**Purpose**: Full-text search across note content and metadata

**Parameters**:
- `query` (string, required): Search query
- `search_in` (array of strings, optional): Search targets ["content", "title", "tags", "summary"]
- `fuzzy` (boolean, optional): Enable fuzzy matching (default: false)
- `limit` (integer, optional): Maximum results (default: 50)

**Returns**:
- `success` (boolean): Operation status
- `results` (array): Search results with relevance scores
- `count` (integer): Total matches found
- `message` (string): Status message

### 5. Technical Implementation

#### 5.1 Dependencies
- `python-ulid`: ULID generation
- `python-dateutil`: Date handling
- `nltk`: Natural language processing for word frequency (lighter than spacy)
- `regex`: Advanced pattern matching
- `mcp`: MCP server framework
- `pyyaml`: Configuration file support
- `filelock`: File locking for concurrent access

#### 5.2 Configuration
- Environment variable `NOTES_DIR` for custom storage location (default: `~/notes`)
- Configuration file `.notes_config.yaml` for advanced settings
- Default stop words list for word frequency analysis
- Configurable index rebuild frequency
- Maximum file size limits

#### 5.3 Error Handling
- Graceful handling of file system errors
- Validation of input parameters
- Proper error messages and status codes
- Backup and recovery mechanisms for index corruption

#### 5.4 Performance
- Lazy loading of index for large note collections
- Efficient search algorithms
- Caching of frequently accessed notes
- Background index rebuilding

### 6. File Structure
```
notes-mcp/
├── README.md
├── requirements.txt
├── setup.py
├── pyproject.toml
├── .gitignore
├── notes_mcp/
│   ├── __init__.py
│   ├── server.py          # Main MCP server
│   ├── note_manager.py    # Note CRUD operations
│   ├── index_manager.py   # Index management
│   ├── search_engine.py   # Search functionality
│   ├── utils.py          # Utility functions
│   └── config.py         # Configuration management
├── tests/
│   ├── __init__.py
│   ├── test_note_manager.py
│   ├── test_index_manager.py
│   ├── test_search_engine.py
│   └── test_integration.py
└── examples/
    ├── basic_usage.py
    └── advanced_search.py
```

### 7. Success Criteria
- All four MCP tools implemented and functional
- Robust error handling and validation
- Efficient search and retrieval operations
- Comprehensive test coverage (>90%)
- Clear documentation and examples
- Configuration flexibility for different use cases

### 8. Database Migration Strategy

#### 8.1 Migration Pathway
**Phase 1**: CSV-based index (current implementation)
**Phase 2**: SQLite for local development and testing
**Phase 3**: PostgreSQL/MySQL for production
**Phase 4**: NoSQL solutions (MongoDB, DynamoDB) for distributed systems

#### 8.2 Data Migration Tools
- CSV import/export utilities
- Schema validation tools
- Data integrity verification
- Rollback mechanisms
- Incremental sync capabilities

#### 8.3 API Compatibility Layer
- Abstract data access interface
- Pluggable storage backends
- Consistent tool parameters across storage types
- Unified error handling

### 9. Additional Considerations

#### 9.1 Security
- Input sanitization for all user inputs
- Path traversal prevention
- File permission management
- Safe handling of special characters in filenames

#### 9.2 Data Integrity
- Atomic file operations for note creation/updates
- Index-note consistency validation
- Automatic backup of index file
- Recovery procedures for corrupted data

#### 9.3 Scalability
- Support for large note collections (>10,000 notes)
- Memory-efficient index loading
- Configurable cache sizes
- Background processing for intensive operations

### 10. Future Enhancements
- Note linking and back-references
- Template system for different note types
- Export functionality (PDF, HTML, etc.)
- Note versioning and history
- Collaboration features
- Mobile app integration
- Advanced AI-powered features (auto-tagging, smart summaries)
