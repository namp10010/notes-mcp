"""
Tests for the semantic search engine module.
"""

import json
import tempfile
from pathlib import Path

import pytest

from notes_mcp.semantic_engine import SemanticEngine, SemanticSearchResult
from notes_mcp.config import Config
from notes_mcp.note import Note


class TestSemanticEngine:
    """Test SemanticEngine functionality."""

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

    @pytest.fixture
    def engine(self, config, temp_notes_dir):
        """Create semantic engine instance."""
        return SemanticEngine(temp_notes_dir, config)

    @pytest.fixture
    def sample_notes(self, config):
        """Create sample notes for testing."""
        notes = []

        # Note 1: Project planning
        note1 = Note.from_content(
            title="Project Planning",
            content="We need to organize our Q1 goals and set team objectives.",
            tags=["planning", "project"],
            config=config
        )
        notes.append(note1)

        # Note 2: Meeting minutes
        note2 = Note.from_content(
            title="Team Meeting Minutes",
            content="Discussed quarterly roadmap and sprint planning for upcoming releases.",
            tags=["meeting", "planning"],
            config=config
        )
        notes.append(note2)

        # Note 3: Cooking recipe
        note3 = Note.from_content(
            title="Pasta Recipe",
            content="Boil water, add pasta, cook for 10 minutes. Serve with sauce.",
            tags=["cooking", "recipe"],
            config=config
        )
        notes.append(note3)

        # Note 4: Unrelated topic
        note4 = Note.from_content(
            title="Astronomy Notes",
            content="Mars is the fourth planet from the sun. Its color is reddish.",
            tags=["space", "science"],
            config=config
        )
        notes.append(note4)

        return notes

    def test_engine_initialization(self, engine):
        """Test engine initializes correctly."""
        assert engine is not None
        assert engine.notes_dir is not None
        assert engine.index is not None

    def test_engine_is_enabled(self, engine):
        """Test engine enabled status."""
        # Engine should be enabled if dependencies are available
        assert isinstance(engine.is_enabled(), bool)

    def test_add_note_to_index(self, engine, config):
        """Test adding a note to semantic index."""
        if not engine.is_enabled():
            pytest.skip("Semantic engine not enabled")

        note = Note.from_content(
            title="Test Note",
            content="This is a test note content.",
            config=config
        )

        initial_count = len(engine.metadata)
        engine.add_note(note)

        assert len(engine.metadata) > initial_count
        assert engine.metadata[-1]["ulid"] == note.ulid

    def test_remove_note_from_index(self, engine, config):
        """Test removing a note from semantic index."""
        if not engine.is_enabled():
            pytest.skip("Semantic engine not enabled")

        note = Note.from_content(
            title="Test Note",
            content="This is a test note content.",
            config=config
        )

        engine.add_note(note)
        initial_count = len(engine.metadata)

        engine.remove_note(note.ulid)

        assert len(engine.metadata) < initial_count
        assert all(m["ulid"] != note.ulid for m in engine.metadata)

    def test_rebuild_index(self, engine, sample_notes):
        """Test rebuilding semantic index."""
        if not engine.is_enabled():
            pytest.skip("Semantic engine not enabled")

        engine.rebuild_index(sample_notes)

        assert len(engine.metadata) == len(sample_notes)
        ulids = {m["ulid"] for m in engine.metadata}
        assert ulids == {n.ulid for n in sample_notes}

    def test_search_semantic(self, engine, sample_notes):
        """Test semantic search functionality."""
        if not engine.is_enabled():
            pytest.skip("Semantic engine not enabled")

        engine.rebuild_index(sample_notes)

        # Search for project-related content
        results = engine.search("project planning", limit=5)

        assert isinstance(results, list)
        # Results should be tuples of (embedding_id, similarity_score)
        if results:
            for embedding_id, similarity_score in results:
                assert isinstance(embedding_id, (int, np.integer))
                assert 0 <= similarity_score <= 1

    def test_search_with_notes(self, engine, sample_notes):
        """Test semantic search returning note objects."""
        if not engine.is_enabled():
            pytest.skip("Semantic engine not enabled")

        engine.rebuild_index(sample_notes)

        results = engine.search_with_notes("project planning", sample_notes, limit=5)

        assert isinstance(results, list)
        # Should find notes related to project planning
        if results:
            for note, similarity_score in results:
                assert isinstance(note, Note)
                assert 0 <= similarity_score <= 1

    def test_search_empty_query(self, engine, sample_notes):
        """Test search with empty query."""
        if not engine.is_enabled():
            pytest.skip("Semantic engine not enabled")

        engine.rebuild_index(sample_notes)

        results = engine.search("", limit=5)
        assert results == []

        results = engine.search(None, limit=5)
        assert results == []

    def test_search_empty_index(self, engine):
        """Test search on empty index."""
        if not engine.is_enabled():
            pytest.skip("Semantic engine not enabled")

        results = engine.search("test query")
        assert results == []

    def test_persistence(self, config, temp_notes_dir, sample_notes):
        """Test that semantic index persists to disk."""
        if not SemanticEngine(temp_notes_dir, config).is_enabled():
            pytest.skip("Semantic engine not enabled")

        # Create engine and add notes
        engine1 = SemanticEngine(temp_notes_dir, config)
        engine1.rebuild_index(sample_notes)

        # Verify index file was created
        index_path = Path(temp_notes_dir) / ".semantic_index.faiss"
        metadata_path = Path(temp_notes_dir) / ".semantic_metadata.json"

        assert index_path.exists()
        assert metadata_path.exists()

        # Create new engine instance and verify it loads the saved index
        engine2 = SemanticEngine(temp_notes_dir, config)
        assert len(engine2.metadata) == len(sample_notes)

    def test_semantic_result_dataclass(self):
        """Test SemanticSearchResult dataclass."""
        config = Config()
        note = Note.from_content(
            title="Test",
            content="Test content",
            config=config
        )

        result = SemanticSearchResult(note=note, similarity_score=0.95)

        assert result.note == note
        assert result.similarity_score == 0.95

    def test_model_loading_with_fallback(self, config, temp_notes_dir):
        """Test that semantic engine handles model loading gracefully."""
        # This tests the graceful degradation when model can't be loaded
        engine = SemanticEngine(temp_notes_dir, config, model_name="nonexistent-model-xyz")

        # Engine should either load a fallback or disable gracefully
        assert engine is not None
        # enabled should be boolean
        assert isinstance(engine.is_enabled(), bool)

    def test_search_limit(self, engine, sample_notes):
        """Test search respects limit parameter."""
        if not engine.is_enabled():
            pytest.skip("Semantic engine not enabled")

        engine.rebuild_index(sample_notes)

        results = engine.search("planning", limit=2)

        assert len(results) <= 2

    def test_semantic_result_scoring(self, engine, sample_notes):
        """Test that semantic search returns reasonable scores."""
        if not engine.is_enabled():
            pytest.skip("Semantic engine not enabled")

        engine.rebuild_index(sample_notes)

        results = engine.search_with_notes("project planning", sample_notes, limit=10)

        if results:
            # Scores should be in reasonable range
            scores = [score for _, score in results]
            assert all(0 <= score <= 1 for score in scores)

            # Scores should be ordered (descending)
            assert scores == sorted(scores, reverse=True)


class TestSemanticEngineIntegration:
    """Integration tests for semantic engine with note manager."""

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

    def test_semantic_engine_disabled_gracefully(self, config, temp_notes_dir):
        """Test that missing dependencies don't crash the app."""
        # Even if sentence-transformers is unavailable, engine should handle it
        engine = SemanticEngine(temp_notes_dir, config)

        # Should not raise an exception
        assert engine is not None
        # Enabled status should be boolean
        assert isinstance(engine.is_enabled(), bool)

    def test_search_nonexistent_note(self, config, temp_notes_dir):
        """Test searching for nonexistent note ULID."""
        if not SemanticEngine(temp_notes_dir, config).is_enabled():
            pytest.skip("Semantic engine not enabled")

        engine = SemanticEngine(temp_notes_dir, config)
        nonexistent_ulid = "0000000000000000000000000000"

        engine.remove_note(nonexistent_ulid)
        # Should not raise exception

    def test_multiple_index_rebuilds(self, config, temp_notes_dir):
        """Test rebuilding index multiple times."""
        if not SemanticEngine(temp_notes_dir, config).is_enabled():
            pytest.skip("Semantic engine not enabled")

        engine = SemanticEngine(temp_notes_dir, config)

        notes1 = [Note.from_content(f"Note {i}", f"Content {i}", config=config) for i in range(3)]
        notes2 = [Note.from_content(f"Note {i}", f"Content {i}", config=config) for i in range(5)]

        engine.rebuild_index(notes1)
        assert len(engine.metadata) == 3

        engine.rebuild_index(notes2)
        assert len(engine.metadata) == 5


# Handle numpy import if needed
try:
    import numpy as np
except ImportError:
    np = None
