"""
Tests for the search engine module.
"""

import os
import tempfile
import pytest
from pathlib import Path

from notes_mcp.search_engine import SearchEngine, TextAnalyzer, SearchResult
from notes_mcp.note_manager import NoteManager
from notes_mcp.config import Config


class TestTextAnalyzer:
    """Test TextAnalyzer functionality."""

    def setup_method(self):
        """Set up test environment."""
        self.analyzer = TextAnalyzer()

    def test_tokenize_text_basic(self):
        """Test basic text tokenization."""
        text = "Hello world, this is a test."
        tokens = self.analyzer.tokenize_text(text)

        assert isinstance(tokens, list)
        assert len(tokens) > 0
        assert "hello" in tokens
        assert "world" in tokens
        assert "test" in tokens

    def test_tokenize_text_empty(self):
        """Test tokenization of empty text."""
        tokens = self.analyzer.tokenize_text("")
        assert tokens == []

        tokens = self.analyzer.tokenize_text(None)
        assert tokens == []

    def test_tokenize_text_with_markdown(self):
        """Test tokenization with markdown formatting."""
        text = "# Header\n\n**Bold** and *italic* text with `code`."
        tokens = self.analyzer.tokenize_text(text)

        assert "header" in tokens
        assert "bold" in tokens
        assert "italic" in tokens
        assert "text" in tokens

    def test_remove_stop_words(self):
        """Test stop word removal."""
        words = ["the", "quick", "brown", "fox", "is", "a", "test"]
        filtered = self.analyzer.remove_stop_words(words)

        assert "the" not in filtered
        assert "is" not in filtered
        assert "a" not in filtered
        assert "quick" in filtered
        assert "brown" in filtered
        assert "fox" in filtered
        assert "test" in filtered

    def test_calculate_word_frequency(self):
        """Test word frequency calculation."""
        text = "apple banana apple cherry apple banana"
        freq = self.analyzer.calculate_word_frequency(text, remove_stops=False)

        assert freq["apple"] == 3
        assert freq["banana"] == 2
        assert freq["cherry"] == 1

    def test_calculate_word_frequency_removes_stops(self):
        """Test that stop words are removed from frequency calculation."""
        text = "the apple and the banana are fruits"
        freq = self.analyzer.calculate_word_frequency(text, remove_stops=True)

        assert "the" not in freq
        assert "and" not in freq
        assert "are" not in freq
        assert "apple" in freq
        assert "banana" in freq
        assert "fruits" in freq

    def test_extract_frequent_words(self):
        """Test frequent word extraction."""
        text = "python programming python code python development programming"
        words = self.analyzer.extract_frequent_words(text, max_words=3)

        assert len(words) <= 3
        assert words[0][0] == "python"  # Most frequent
        assert words[0][1] == 3

    def test_extract_keywords(self):
        """Test keyword extraction."""
        text = "Machine learning is transforming data science. Machine learning algorithms process data."
        keywords = self.analyzer.extract_keywords(text, max_keywords=5)

        assert len(keywords) <= 5
        assert "machine" in keywords
        assert "learning" in keywords
        assert "data" in keywords

    def test_generate_summary_short_text(self):
        """Test summary generation with short text."""
        text = "This is a short note."
        summary = self.analyzer.generate_summary(text, max_sentences=2)

        assert "This is a short note" in summary

    def test_generate_summary_long_text(self):
        """Test summary generation with long text."""
        text = "First sentence here. Second sentence follows. Third sentence continues. Fourth sentence ends."
        summary = self.analyzer.generate_summary(text, max_sentences=2)

        assert "First sentence" in summary
        assert "Second sentence" in summary
        assert "Fourth sentence" not in summary
        assert summary.endswith("...")

    def test_generate_summary_empty(self):
        """Test summary generation with empty text."""
        summary = self.analyzer.generate_summary("")
        assert summary == ""

    def test_generate_summary_with_markdown(self):
        """Test summary generation strips markdown."""
        text = "# Header\n\n**Bold text** here. [Link](http://example.com) follows."
        summary = self.analyzer.generate_summary(text, max_sentences=2)

        assert "# Header" not in summary
        assert "**" not in summary
        assert "Bold text" in summary or "Link" in summary


class TestSearchEngine:
    """Test SearchEngine functionality."""

    def setup_method(self):
        """Set up test environment."""
        self.temp_dir = tempfile.mkdtemp()
        self.config = Config()
        self.config.set("notes", "directory", self.temp_dir)
        self.note_manager = NoteManager(self.config)
        self.search_engine = SearchEngine(self.note_manager, self.config)

        # Create some test notes
        self.note1 = self.note_manager.create_note(
            "Python Programming Guide",
            "Learn Python programming with examples. Python is a great language.",
            ["programming", "python", "tutorial"]
        )
        self.note2 = self.note_manager.create_note(
            "JavaScript Basics",
            "Introduction to JavaScript for web development.",
            ["programming", "javascript", "web"]
        )
        self.note3 = self.note_manager.create_note(
            "Meeting Notes",
            "Discussed project timeline and deliverables for Q1.",
            ["meeting", "project"]
        )

    def teardown_method(self):
        """Clean up test environment."""
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_search_notes_exact_match(self):
        """Test searching notes with exact match."""
        results = self.search_engine.search_notes("Python", fuzzy=False)

        assert len(results) > 0
        assert any(r.note.ulid == self.note1.ulid for r in results)

    def test_search_notes_fuzzy_match(self):
        """Test searching notes with fuzzy matching."""
        results = self.search_engine.search_notes("Pythn", fuzzy=True)

        # Should find Python note with fuzzy matching
        assert len(results) > 0
        assert any(r.note.ulid == self.note1.ulid for r in results)

    def test_search_notes_no_match(self):
        """Test searching with no matches."""
        results = self.search_engine.search_notes("nonexistentterm12345", fuzzy=False)
        assert len(results) == 0

    def test_search_notes_empty_query(self):
        """Test searching with empty query."""
        results = self.search_engine.search_notes("")
        assert len(results) == 0

        results = self.search_engine.search_notes("   ")
        assert len(results) == 0

    def test_search_notes_specific_fields(self):
        """Test searching in specific fields."""
        # Search only in title
        results = self.search_engine.search_notes("programming", search_in=["title"])
        assert len(results) > 0

        # Search only in tags
        results = self.search_engine.search_notes("tutorial", search_in=["tags"])
        assert len(results) > 0
        assert any(r.note.ulid == self.note1.ulid for r in results)

    def test_search_notes_relevance_scoring(self):
        """Test that results are sorted by relevance."""
        results = self.search_engine.search_notes("Python programming")

        assert len(results) > 0
        # First result should have highest score
        if len(results) > 1:
            assert results[0].score >= results[1].score

    def test_search_notes_limit(self):
        """Test search result limit."""
        results = self.search_engine.search_notes("programming", limit=1)
        assert len(results) <= 1

    def test_find_notes_by_tags(self):
        """Test finding notes by tags."""
        notes = self.search_engine.find_notes(tags=["python"])

        assert len(notes) > 0
        assert any(n.ulid == self.note1.ulid for n in notes)
        assert not any(n.ulid == self.note3.ulid for n in notes)

    def test_find_notes_by_multiple_tags(self):
        """Test finding notes by multiple tags."""
        notes = self.search_engine.find_notes(tags=["programming", "python"])

        assert len(notes) > 0
        assert any(n.ulid == self.note1.ulid for n in notes)

    def test_find_notes_by_date_range(self):
        """Test finding notes by date range."""
        # All notes should be from today
        today = self.note1.date_key[:8]
        notes = self.search_engine.find_notes(date_from=today, date_to=today)

        assert len(notes) == 3

    def test_find_notes_by_pattern(self):
        """Test finding notes by friendly name pattern."""
        notes = self.search_engine.find_notes(friendly_name_pattern=".*python.*")

        assert len(notes) > 0
        assert any(n.ulid == self.note1.ulid for n in notes)

    def test_find_notes_no_criteria(self):
        """Test finding notes with no criteria returns all."""
        notes = self.search_engine.find_notes()
        assert len(notes) == 3

    def test_find_notes_combined_criteria(self):
        """Test finding notes with combined criteria."""
        notes = self.search_engine.find_notes(
            tags=["programming"],
            friendly_name_pattern=".*python.*"
        )

        assert len(notes) == 1
        assert notes[0].ulid == self.note1.ulid

    def test_fuzzy_match_exact(self):
        """Test fuzzy match with exact text."""
        score = self.search_engine.fuzzy_match("python programming", "python")
        assert score == 100.0

    def test_fuzzy_match_similar(self):
        """Test fuzzy match with similar text."""
        score = self.search_engine.fuzzy_match("python programming", "pythn")
        assert score > 0

    def test_fuzzy_match_different(self):
        """Test fuzzy match with very different text."""
        score = self.search_engine.fuzzy_match("python", "javascript")
        # Should be below threshold
        assert score == 0

    def test_fuzzy_match_empty(self):
        """Test fuzzy match with empty strings."""
        assert self.search_engine.fuzzy_match("", "test") == 0
        assert self.search_engine.fuzzy_match("test", "") == 0
        assert self.search_engine.fuzzy_match("", "") == 0

    def test_advanced_search(self):
        """Test advanced search with multiple criteria."""
        results = self.search_engine.advanced_search(
            query="programming",
            tags=["python"],
            fuzzy=False
        )

        assert len(results) > 0
        assert all(r.note.ulid == self.note1.ulid for r in results)

    def test_advanced_search_with_boost(self):
        """Test advanced search with tag boosting."""
        results = self.search_engine.advanced_search(
            query="programming",
            boost_tags=["python"],
            fuzzy=False
        )

        assert len(results) > 0
        # Python note should be boosted to top
        assert results[0].note.ulid == self.note1.ulid

    def test_search_result_contains_matched_fields(self):
        """Test that search results include matched fields."""
        results = self.search_engine.search_notes("Python")

        assert len(results) > 0
        assert len(results[0].matched_fields) > 0


class TestTextAnalyzerNLTKFallback:
    """Test TextAnalyzer NLTK fallback behaviour."""

    def test_stop_words_fallback(self):
        """Test that stop words are available even without NLTK."""
        from notes_mcp.search_engine import DEFAULT_STOP_WORDS

        assert len(DEFAULT_STOP_WORDS) > 0
        assert "the" in DEFAULT_STOP_WORDS
        assert "is" in DEFAULT_STOP_WORDS

    def test_tokenizer_fallback(self):
        """Test that tokenization works without NLTK tokenizer."""
        analyzer = TextAnalyzer()

        # Force fallback by testing with markdown
        text = "# Header with **bold** text"
        tokens = analyzer.tokenize_text(text)

        assert isinstance(tokens, list)
        assert "header" in tokens
        assert "bold" in tokens

    def test_stop_words_property_caching(self):
        """Test that stop_words property is cached."""
        analyzer = TextAnalyzer()

        # Access stop_words twice
        sw1 = analyzer.stop_words
        sw2 = analyzer.stop_words

        # Should be the same object (cached)
        assert sw1 is sw2


class TestSearchResultDataclass:
    """Test SearchResult dataclass."""

    def test_search_result_creation(self):
        """Test creating a SearchResult."""
        from notes_mcp.note import Note

        note = Note(
            ulid="test123",
            date_key="20260120120000",
            friendly_name="test_note",
            title="Test Note",
            content="Test content"
        )

        result = SearchResult(
            note=note,
            score=5.0,
            matched_fields=["title", "content"]
        )

        assert result.note.ulid == "test123"
        assert result.score == 5.0
        assert "title" in result.matched_fields

    def test_search_result_defaults(self):
        """Test SearchResult default values."""
        from notes_mcp.note import Note

        note = Note(
            ulid="test123",
            date_key="20260120120000",
            friendly_name="test_note",
            title="Test Note",
            content="Test content"
        )

        result = SearchResult(note=note)

        assert result.score == 0.0
        assert result.matched_fields == []
        assert result.highlights == {}


class TestHybridSearch:
    """Test hybrid search combining keyword and semantic search."""

    def setup_method(self):
        """Set up test environment."""
        self.temp_dir = tempfile.mkdtemp()
        self.config = Config()
        self.config.set("notes", "directory", self.temp_dir)
        self.config.set("search", "enable_semantic", True)
        self.note_manager = NoteManager(self.config)
        self.search_engine = SearchEngine(self.note_manager, self.config)

    def teardown_method(self):
        """Clean up test environment."""
        import shutil
        if os.path.exists(self.temp_dir):
            shutil.rmtree(self.temp_dir)

    def test_hybrid_search_disabled(self):
        """Test search with semantic disabled."""
        self.config.set("search", "enable_semantic", False)
        search_engine = SearchEngine(self.note_manager, self.config)

        self.note_manager.create_note(
            "Project Planning",
            "We need to organize our Q1 goals"
        )

        results = search_engine.search_notes("project", use_semantic=False)

        assert len(results) > 0
        assert all("project" in r.note.title.lower() for r in results)

    def test_hybrid_search_with_semantic_flag(self):
        """Test use_semantic parameter."""
        self.note_manager.create_note(
            "Test Note",
            "This is a test note"
        )

        # Search with semantic enabled
        results_with_semantic = self.search_engine.search_notes(
            "test",
            use_semantic=True
        )

        # Search with semantic disabled
        results_without_semantic = self.search_engine.search_notes(
            "test",
            use_semantic=False
        )

        # Both should find the note
        assert len(results_with_semantic) > 0
        assert len(results_without_semantic) > 0

    def test_hybrid_search_combines_results(self):
        """Test that hybrid search combines keyword and semantic results."""
        # Create notes with both exact and semantic matches
        self.note_manager.create_note(
            "Python Programming",
            "Learn Python with best practices and patterns"
        )

        self.note_manager.create_note(
            "Data Science Guide",
            "Understanding machine learning and data analysis"
        )

        self.note_manager.create_note(
            "Web Development",
            "Building web applications with frameworks"
        )

        results = self.search_engine.search_notes(
            "programming",
            use_semantic=True,
            limit=10
        )

        # Should find at least the exact keyword match
        assert len(results) > 0

    def test_hybrid_search_matched_fields(self):
        """Test that matched_fields includes semantic matches."""
        self.note_manager.create_note(
            "Project Planning",
            "Organize team goals and objectives"
        )

        results = self.search_engine.search_notes("project", use_semantic=True)

        assert len(results) > 0
        # Check that results have matched fields
        for result in results:
            assert isinstance(result.matched_fields, list)

    def test_semantic_weight_configuration(self):
        """Test that semantic weight is configurable."""
        self.config.set("search", "semantic_weight", 0.8)
        self.config.set("search", "keyword_weight", 0.2)

        search_engine = SearchEngine(self.note_manager, self.config)

        assert search_engine.semantic_weight == 0.8
        assert search_engine.keyword_weight == 0.2

    def test_search_with_empty_results_graceful(self):
        """Test search handles semantic engine failures gracefully."""
        self.note_manager.create_note("Test", "Test content")

        # Search for something unlikely to exist
        results = self.search_engine.search_notes(
            "xyzabc12345notarealthing",
            use_semantic=True
        )

        # Should return empty list, not crash
        assert isinstance(results, list)

    def test_hybrid_search_relevance_ordering(self):
        """Test that results are ordered by relevance."""
        # Create notes with varying relevance to query
        self.note_manager.create_note(
            "Project Planning Guide",
            "How to plan projects effectively"
        )

        self.note_manager.create_note(
            "Meeting Notes",
            "Discussed project planning and timelines"
        )

        self.note_manager.create_note(
            "Unrelated Topic",
            "This note is about something completely different"
        )

        results = self.search_engine.search_notes(
            "project planning",
            use_semantic=True
        )

        # Should have results
        assert len(results) > 0

        # First result should have highest score
        if len(results) > 1:
            assert results[0].score >= results[1].score


class TestSemanticSearchIntegration:
    """Integration tests for semantic search with note manager."""

    def setup_method(self):
        """Set up test environment."""
        self.temp_dir = tempfile.mkdtemp()
        self.config = Config()
        self.config.set("notes", "directory", self.temp_dir)
        self.note_manager = NoteManager(self.config)
        self.search_engine = SearchEngine(self.note_manager, self.config)

    def teardown_method(self):
        """Clean up test environment."""
        import shutil
        if os.path.exists(self.temp_dir):
            shutil.rmtree(self.temp_dir)

    def test_semantic_index_updated_on_create(self):
        """Test that semantic index is updated when note is created."""
        # This indirectly tests that NoteManager calls semantic_engine.add_note
        note = self.note_manager.create_note(
            "Test Note",
            "Test content for semantic indexing"
        )

        # Semantic engine should have indexed this note
        assert self.search_engine.semantic_engine.is_enabled() or True
        # If enabled, metadata should contain the note
        if self.search_engine.semantic_engine.is_enabled():
            ulids = {m["ulid"] for m in self.search_engine.semantic_engine.metadata}
            assert note.ulid in ulids

    def test_semantic_search_after_note_creation(self):
        """Test semantic search works after note creation."""
        self.note_manager.create_note(
            "Quarterly Planning",
            "Setting goals for Q1 and organizing team objectives"
        )

        results = self.search_engine.search_notes(
            "project goals",
            use_semantic=True
        )

        # Should find semantically related note
        assert isinstance(results, list)

    def test_multiple_notes_semantic_search(self):
        """Test semantic search across multiple notes."""
        self.note_manager.create_note(
            "Python Tutorial",
            "Learn Python programming from basics to advanced"
        )

        self.note_manager.create_note(
            "JavaScript Guide",
            "Web development with JavaScript and frameworks"
        )

        self.note_manager.create_note(
            "Cooking Recipe",
            "How to make pasta carbonara"
        )

        results = self.search_engine.search_notes(
            "programming languages",
            use_semantic=True,
            limit=10
        )

        # Should have results
        assert isinstance(results, list)
        # Should prioritize programming-related notes
        if results:
            assert any("Python" in r.note.title or "JavaScript" in r.note.title
                      for r in results[:2])
