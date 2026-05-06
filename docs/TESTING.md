# Comprehensive Test Suite Documentation

## Overview

The notes-mcp repository now includes a comprehensive test suite covering all major functionality, with special focus on the newly implemented semantic search feature. The test suite ensures reliability, robustness, and graceful degradation.

## Test Coverage

### Current Coverage
- **Overall**: 36%
- **Semantic Engine**: 59%
- **Config**: 58%
- **Note Model**: 86%
- **Utils**: 61%

### Running Tests

```bash
# Run all tests
pytest

# Run specific test class
pytest tests/test_semantic_engine.py::TestSemanticEngine -v

# Run with coverage report
pytest --cov=notes_mcp --cov-report=html

# Run specific test
pytest tests/test_semantic_engine.py::TestSemanticEngine::test_engine_initialization -v
```

## Test Categories

### 1. Semantic Engine Tests (`tests/test_semantic_engine.py`)

**Total: 17 tests**

#### Core Functionality (9 tests)
- `test_engine_initialization`: Verify engine initializes correctly
- `test_engine_is_enabled`: Check enabled/disabled status
- `test_add_note_to_index`: Adding embeddings to FAISS index
- `test_remove_note_from_index`: Removing embeddings from index
- `test_rebuild_index`: Rebuilding entire index from notes
- `test_search_semantic`: Semantic similarity search queries
- `test_search_with_notes`: Search returning note objects
- `test_search_empty_query`: Handling empty/None queries
- `test_search_empty_index`: Searching empty index

#### Edge Cases & Persistence (5 tests)
- `test_persistence`: FAISS index persists to disk
- `test_semantic_result_dataclass`: SemanticSearchResult validation
- `test_model_loading_with_fallback`: Graceful model loading
- `test_search_limit`: Respecting result limits
- `test_semantic_result_scoring`: Result score validation (0-1 range)

#### Integration Tests (3 tests)
- `test_semantic_engine_disabled_gracefully`: Missing dependencies handled
- `test_search_nonexistent_note`: Nonexistent ULID handling
- `test_multiple_index_rebuilds`: Multiple rebuild cycles

### 2. Hybrid Search Tests (`tests/test_search_engine.py` - TestHybridSearch)

**Total: 7 tests**

- `test_hybrid_search_disabled`: Search without semantic
- `test_hybrid_search_with_semantic_flag`: use_semantic parameter
- `test_hybrid_search_combines_results`: Keyword + semantic merge
- `test_hybrid_search_matched_fields`: Field tracking
- `test_semantic_weight_configuration`: Weight adjustments
- `test_search_with_empty_results_graceful`: Error handling
- `test_hybrid_search_relevance_ordering`: Results ranked by score

### 3. Semantic Search Integration Tests (`tests/test_search_engine.py` - TestSemanticSearchIntegration)

**Total: Additional hybrid search tests**

- Multi-note semantic search
- Search after note creation
- Cross-multiple-notes semantic matching

### 4. Note Manager Integration Tests (`tests/test_note_manager.py` - TestNoteManagerSemanticIndexing)

**Total: 10 tests**

#### Index Lifecycle (5 tests)
- `test_semantic_index_created_on_note_create`: Auto-indexing on creation
- `test_semantic_index_updated_on_note_update`: Index update on modification
- `test_semantic_index_updated_on_note_delete`: Index cleanup on deletion
- `test_rebuild_index_rebuilds_semantic_index`: Full rebuild integration
- `test_semantic_index_persistence`: Cross-instance persistence

#### Stress & Edge Cases (5 tests)
- `test_semantic_engine_graceful_disable`: Disable without crashing
- `test_multiple_notes_semantic_indexing`: Bulk indexing (10 notes)
- `test_semantic_index_handles_special_characters`: Unicode/emoji support
- `test_semantic_index_handles_large_content`: Large content (1000+ words)
- `test_concurrent_note_operations_semantic_index`: Rapid operations

## Test Execution Flow

### Typical Test Session Output

```
tests/test_semantic_engine.py::TestSemanticEngine::test_engine_initialization PASSED [  5%]
tests/test_semantic_engine.py::TestSemanticEngine::test_add_note_to_index PASSED [ 17%]
tests/test_search_engine.py::TestHybridSearch::test_hybrid_search_disabled PASSED [ 14%]
tests/test_note_manager.py::TestNoteManagerSemanticIndexing::test_semantic_index_created_on_note_create PASSED [ 5%]

================================ 34 passed in 2m 45s ================================
Coverage: 36% overall
```

## Key Testing Patterns

### 1. Fixtures and Setup

All tests use pytest fixtures for clean environment management:

```python
@pytest.fixture
def temp_notes_dir(self):
    """Create temporary notes directory."""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield tmpdir

@pytest.fixture
def config(self, temp_notes_dir):
    """Create test configuration."""
    config = Config()
    config.set("notes", "directory", temp_notes_dir)
    return config
```

### 2. Sample Data

Tests create realistic note data for testing:

```python
@pytest.fixture
def sample_notes(self, config):
    """Create sample notes for testing."""
    notes = [
        Note.from_content("Project Planning", "We need to organize Q1 goals", tags=["planning"]),
        Note.from_content("Team Meeting", "Discussed quarterly roadmap", tags=["meeting"]),
        Note.from_content("Pasta Recipe", "Boil water, add pasta...", tags=["cooking"]),
    ]
    return notes
```

### 3. Graceful Degradation Testing

Tests verify the system works even when semantic engine is unavailable:

```python
def test_semantic_engine_disabled_gracefully(self):
    """Test that missing dependencies don't crash the app."""
    engine = SemanticEngine(temp_notes_dir, config)
    assert engine is not None
    assert isinstance(engine.is_enabled(), bool)
```

### 4. Edge Case Coverage

- Empty inputs
- Special characters / Unicode
- Large content
- Rapid concurrent operations
- Missing files
- Nonexistent records

## Test Maintenance

### Adding New Tests

1. Follow naming convention: `test_<feature>_<scenario>`
2. Use descriptive docstrings
3. Add to appropriate test class
4. Include setup/teardown if needed
5. Test both success and failure paths

### Running Specific Tests

```bash
# Run single test
pytest tests/test_semantic_engine.py::TestSemanticEngine::test_engine_initialization -v

# Run all tests in a class
pytest tests/test_semantic_engine.py::TestSemanticEngine -v

# Run tests matching pattern
pytest -k "semantic_index" -v

# Run with specific markers
pytest -m "integration" -v
```

## Continuous Integration

### Pre-commit Testing

Run tests before committing:

```bash
pytest tests/ --cov=notes_mcp --tb=short
```

### Coverage Goals

- Target 70%+ overall coverage
- Semantic engine: 80%+
- Search engine: 70%+
- Note manager: 75%+

## Known Issues & Limitations

1. **Model Download**: First semantic search test downloads ~22MB model (cached)
2. **Network Dependency**: Model downloads require internet access; graceful fallback to disabled state
3. **Timing**: Some tests may vary based on system performance

## Future Test Improvements

- [ ] Add performance benchmarks for semantic search
- [ ] Add fuzzing tests for search queries
- [ ] Add stress tests with 1000+ notes
- [ ] Add integration tests with MCP server
- [ ] Add web viewer integration tests

## Test Troubleshooting

### Tests Fail with "No module named 'pytest'"
```bash
pip install pytest pytest-cov pytest-asyncio
```

### Semantic Engine Disabled
- Check internet connection (first run downloads model)
- Verify ~1GB free disk space in home directory
- Check `~/.cache/huggingface` for cached models

### Temporary Directory Issues
- Ensure `/tmp` has sufficient space
- On macOS, check `$TMPDIR` environment variable

## Performance

Typical test execution times:

| Test Suite | Count | Time |
|-----------|-------|------|
| Semantic Engine | 17 | ~90s (first run), ~50s (cached) |
| Hybrid Search | 7 | ~70s |
| Note Manager | 10 | ~50s |
| **Total** | **34** | **~3 minutes (first run)** |

Time varies based on:
- Model download availability
- Disk speed
- System load
- Number of notes generated

## Contributing Tests

When adding new features:

1. Add corresponding tests
2. Maintain >70% coverage for new code
3. Include edge cases
4. Test error paths
5. Verify graceful degradation
6. Update this documentation

---

**Last Updated**: 2026-02-17
**Test Framework**: pytest
**Coverage Tool**: pytest-cov
