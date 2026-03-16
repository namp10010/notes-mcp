"""
Search engine for Notes MCP server.

Provides text analysis and search functionality including:
- Text tokenisation and stop word removal
- Keyword extraction and frequency analysis
- Full-text search with relevance scoring
- Fuzzy matching using Levenshtein distance
"""

import logging
import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from rapidfuzz import fuzz

from .config import Config
from .index_manager import IndexManager
from .note import Note
from .note_manager import NoteManager
from .semantic_engine import SemanticEngine

logger = logging.getLogger(__name__)

# Default English stop words (fallback if NLTK unavailable)
DEFAULT_STOP_WORDS = {
    'a', 'an', 'and', 'are', 'as', 'at', 'be', 'by', 'for', 'from',
    'has', 'he', 'in', 'is', 'it', 'its', 'of', 'on', 'that', 'the',
    'to', 'was', 'were', 'will', 'with', 'the', 'this', 'but', 'they',
    'have', 'had', 'what', 'when', 'where', 'who', 'which', 'why', 'how',
    'all', 'each', 'every', 'both', 'few', 'more', 'most', 'other', 'some',
    'such', 'no', 'nor', 'not', 'only', 'own', 'same', 'so', 'than', 'too',
    'very', 'just', 'can', 'should', 'now', 'i', 'you', 'your', 'we', 'our',
    'my', 'me', 'him', 'her', 'them', 'their', 'would', 'could', 'do', 'does',
    'did', 'been', 'being', 'am', 'also', 'about', 'into', 'through', 'during',
    'before', 'after', 'above', 'below', 'between', 'under', 'again', 'further',
    'then', 'once', 'here', 'there', 'any', 'if', 'or', 'because', 'until',
    'while', 'over', 'out', 'up', 'down', 'off', 'these', 'those'
}


def _get_nltk_stop_words() -> set:
    """Get stop words from NLTK if available.

    Returns:
        Set of stop words
    """
    try:
        import nltk
        try:
            from nltk.corpus import stopwords
            return set(stopwords.words('english'))
        except LookupError:
            # Download stop words if not available
            nltk.download('stopwords', quiet=True)
            from nltk.corpus import stopwords
            return set(stopwords.words('english'))
    except ImportError:
        logger.warning("NLTK not available, using default stop words")
        return DEFAULT_STOP_WORDS


def _get_nltk_tokenizer():
    """Get word tokenizer from NLTK if available.

    Returns:
        NLTK word_tokenize function or None
    """
    try:
        import nltk
        try:
            from nltk.tokenize import word_tokenize
            # Test if punkt is available
            word_tokenize("test")
            return word_tokenize
        except LookupError:
            # Download punkt if not available
            nltk.download('punkt', quiet=True)
            nltk.download('punkt_tab', quiet=True)
            from nltk.tokenize import word_tokenize
            return word_tokenize
    except ImportError:
        return None


@dataclass
class SearchResult:
    """Represents a search result with metadata."""
    note: Note
    score: float = 0.0
    matched_fields: List[str] = field(default_factory=list)
    highlights: Dict[str, str] = field(default_factory=dict)


class TextAnalyzer:
    """Text analysis utilities for note processing."""

    def __init__(self, config: Config = None):
        """Initialise the text analyser.

        Args:
            config: Configuration object
        """
        self.config = config or Config()
        self._stop_words = None
        self._tokenizer = None

    @property
    def stop_words(self) -> set:
        """Lazy-load stop words."""
        if self._stop_words is None:
            self._stop_words = _get_nltk_stop_words()
        return self._stop_words

    @property
    def tokenizer(self):
        """Lazy-load NLTK tokenizer."""
        if self._tokenizer is None:
            self._tokenizer = _get_nltk_tokenizer()
        return self._tokenizer

    def tokenize_text(self, text: str) -> List[str]:
        """Tokenize text into words.

        Args:
            text: Text to tokenize

        Returns:
            List of tokens
        """
        if not text:
            return []

        # Try NLTK tokenizer first
        if self.tokenizer:
            try:
                return self.tokenizer(text.lower())
            except Exception:
                pass

        # Fallback to simple regex tokenization
        text = text.lower()
        # Remove markdown formatting
        text = re.sub(r'[#*_`\[\](){}|\\]', ' ', text)
        # Extract words
        tokens = re.findall(r'\b[a-z]+\b', text)
        return tokens

    def remove_stop_words(self, words: List[str]) -> List[str]:
        """Remove stop words from a list of words.

        Args:
            words: List of words

        Returns:
            Filtered list without stop words
        """
        return [word for word in words if word.lower() not in self.stop_words]

    def calculate_word_frequency(self, text: str, remove_stops: bool = True) -> Dict[str, int]:
        """Calculate word frequency in text.

        Args:
            text: Text to analyse
            remove_stops: Whether to remove stop words

        Returns:
            Dictionary mapping words to their frequency
        """
        tokens = self.tokenize_text(text)

        if remove_stops:
            tokens = self.remove_stop_words(tokens)

        # Filter short words
        tokens = [t for t in tokens if len(t) > 2]

        return dict(Counter(tokens))

    def extract_frequent_words(self, text: str, max_words: int = 20) -> List[Tuple[str, int]]:
        """Extract most frequent words from text.

        Args:
            text: Text to analyse
            max_words: Maximum number of words to return

        Returns:
            List of (word, count) tuples sorted by frequency
        """
        freq = self.calculate_word_frequency(text)
        sorted_words = sorted(freq.items(), key=lambda x: x[1], reverse=True)
        return sorted_words[:max_words]

    def extract_keywords(self, text: str, max_keywords: int = 10) -> List[str]:
        """Extract keywords from text based on frequency and position.

        Args:
            text: Text to analyse
            max_keywords: Maximum number of keywords

        Returns:
            List of keywords
        """
        freq = self.calculate_word_frequency(text)

        # Score words: higher frequency + appearing in first 100 chars gets bonus
        first_part = text[:100].lower()
        scored_words = {}

        for word, count in freq.items():
            score = count
            if word in first_part:
                score *= 1.5  # Bonus for appearing early
            scored_words[word] = score

        sorted_keywords = sorted(scored_words.items(), key=lambda x: x[1], reverse=True)
        return [word for word, _ in sorted_keywords[:max_keywords]]

    def generate_summary(self, text: str, max_sentences: int = 2) -> str:
        """Generate a summary from text.

        Args:
            text: Text to summarise
            max_sentences: Maximum number of sentences

        Returns:
            Summary string
        """
        if not text:
            return ""

        # Clean markdown formatting
        clean_text = re.sub(r'^#+\s*', '', text, flags=re.MULTILINE)  # Headers
        clean_text = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', clean_text)  # Links
        clean_text = re.sub(r'[*_`]', '', clean_text)  # Emphasis
        clean_text = re.sub(r'```[\s\S]*?```', '', clean_text)  # Code blocks
        clean_text = re.sub(r'`[^`]+`', '', clean_text)  # Inline code

        # Split into sentences
        sentences = re.split(r'[.!?]+', clean_text)
        sentences = [s.strip() for s in sentences if s.strip() and len(s.strip()) > 10]

        if not sentences:
            # Fallback: return first part of text
            return text[:200].strip() + ('...' if len(text) > 200 else '')

        if len(sentences) <= max_sentences:
            return '. '.join(sentences) + '.'

        return '. '.join(sentences[:max_sentences]) + '...'


class SearchEngine:
    """Search engine for notes with fuzzy matching and relevance scoring."""

    def __init__(self, note_manager: NoteManager = None, config: Config = None):
        """Initialise the search engine.

        Args:
            note_manager: Note manager instance
            config: Configuration object
        """
        self.config = config or Config()
        self.note_manager = note_manager or NoteManager(self.config)
        self.index_manager = self.note_manager.index_manager
        self.text_analyzer = TextAnalyzer(self.config)

        # Configuration
        self.fuzzy_threshold = self.config.get("search", "fuzzy_threshold")
        self.max_results = self.config.get("search", "max_results")

        # Semantic search
        notes_dir = self.config.get("notes", "directory")
        self.semantic_engine = SemanticEngine(notes_dir, self.config)
        self.semantic_enabled = self.config.get("search", "enable_semantic", default=True)
        self.semantic_weight = self.config.get("search", "semantic_weight", default=0.5)
        self.keyword_weight = self.config.get("search", "keyword_weight", default=0.5)

    def search_notes(self, query: str, search_in: List[str] = None,
                    fuzzy: bool = False, limit: int = None, use_semantic: bool = True,
                    include_archived: bool = False) -> List[SearchResult]:
        """Search notes by query with optional semantic search.

        Args:
            query: Search query
            search_in: Fields to search in (default: title, content, tags, summary)
            fuzzy: Enable fuzzy matching
            limit: Maximum results (default from config)
            use_semantic: Use semantic search if available
            include_archived: Include notes with 'archived' tag

        Returns:
            List of SearchResult objects sorted by relevance
        """
        if not query or not query.strip():
            return []

        if search_in is None:
            search_in = ['title', 'content', 'tags', 'summary']

        if limit is None:
            limit = self.max_results

        query_lower = query.strip().lower()

        # Keyword search
        keyword_results = {}

        if not fuzzy:
            # Use FTS5 BM25 for non-fuzzy keyword search (O(log n))
            ranked = self.index_manager.search_text_ranked(query.strip(), limit=limit * 2)
            for note, bm25_score in ranked:
                # Normalise BM25 score to similar scale as legacy scoring
                keyword_results[note.ulid] = (bm25_score, ['title', 'content', 'tags', 'summary'])
        else:
            notes = self.index_manager.get_all_notes()
            for note in notes:
                score, matched_fields = self._calculate_relevance(note, query_lower, search_in, fuzzy)
                if score > 0:
                    keyword_results[note.ulid] = (score, matched_fields)

        notes = self.index_manager.get_all_notes()

        # Semantic search (if enabled)
        semantic_results = {}
        if use_semantic and self.semantic_enabled and self.semantic_engine.is_enabled():
            try:
                semantic_matches = self.semantic_engine.search_with_notes(query, notes, limit=limit * 2)
                for note, similarity_score in semantic_matches:
                    # Normalize similarity (0-1) to same scale as keyword scores (0-3+)
                    normalized_score = similarity_score * 2.0
                    semantic_results[note.ulid] = (normalized_score, ['semantic'])
            except Exception as e:
                logger.warning(f"Semantic search failed: {e}")

        # Merge results using weighted hybrid scoring
        merged_results = {}

        # Add keyword results
        for ulid, (score, matched_fields) in keyword_results.items():
            merged_results[ulid] = {
                'keyword_score': score,
                'semantic_score': 0.0,
                'matched_fields': matched_fields
            }

        # Merge semantic results
        for ulid, (score, matched_fields) in semantic_results.items():
            if ulid in merged_results:
                merged_results[ulid]['semantic_score'] = score
                merged_results[ulid]['matched_fields'].extend(['semantic'])
            else:
                merged_results[ulid] = {
                    'keyword_score': 0.0,
                    'semantic_score': score,
                    'matched_fields': ['semantic']
                }

        # Convert to SearchResult with combined score
        results = []
        for note in notes:
            if note.ulid in merged_results:
                r = merged_results[note.ulid]
                combined_score = (r['keyword_score'] * self.keyword_weight +
                                r['semantic_score'] * self.semantic_weight)
                results.append(SearchResult(
                    note=note,
                    score=combined_score,
                    matched_fields=list(set(r['matched_fields']))
                ))

        # Filter out archived notes unless explicitly requested
        if not include_archived:
            results = [r for r in results if 'archived' not in (r.note.tags or [])]

        # Sort by score (descending)
        results.sort(key=lambda r: r.score, reverse=True)

        return results[:limit]

    def find_notes(self, date_from: str = None, date_to: str = None,
                  tags: List[str] = None, friendly_name_pattern: str = None,
                  limit: int = None, include_archived: bool = False) -> List[Note]:
        """Find notes by criteria.

        Args:
            date_from: Start date (YYYYMMDD or YYYYMMDDHHmmss)
            date_to: End date (YYYYMMDD or YYYYMMDDHHmmss)
            tags: List of tags to filter by
            friendly_name_pattern: Regex pattern for friendly name
            limit: Maximum results
            include_archived: Include notes with 'archived' tag

        Returns:
            List of matching notes
        """
        if limit is None:
            limit = self.max_results

        notes = self.index_manager.get_all_notes()

        # Apply filters
        if date_from or date_to:
            notes = self._filter_by_date(notes, date_from, date_to)

        if tags:
            notes = self._filter_by_tags(notes, tags)

        if friendly_name_pattern:
            notes = self._filter_by_pattern(notes, friendly_name_pattern)

        # Filter out archived notes unless explicitly requested or 'archived' is in tags filter
        if not include_archived and 'archived' not in (tags or []):
            notes = [note for note in notes if 'archived' not in (note.tags or [])]

        return notes[:limit]

    def fuzzy_match(self, text: str, query: str, threshold: float = None) -> float:
        """Calculate fuzzy match score between text and query.

        Args:
            text: Text to search in
            query: Query to match
            threshold: Minimum score threshold (0-100)

        Returns:
            Match score (0-100), 0 if below threshold
        """
        if threshold is None:
            threshold = self.fuzzy_threshold * 100

        if not text or not query:
            return 0.0

        # Try multiple fuzzy matching strategies
        text_lower = text.lower()
        query_lower = query.lower()

        # Exact substring match
        if query_lower in text_lower:
            return 100.0

        # Partial ratio (best partial match)
        partial_score = fuzz.partial_ratio(query_lower, text_lower)

        # Token set ratio (word-based matching)
        token_score = fuzz.token_set_ratio(query_lower, text_lower)

        # Use the best score
        best_score = max(partial_score, token_score)

        if best_score >= threshold:
            return float(best_score)

        return 0.0

    def _calculate_relevance(self, note: Note, query: str,
                           search_fields: List[str], fuzzy: bool) -> Tuple[float, List[str]]:
        """Calculate relevance score for a note.

        Args:
            note: Note to score
            query: Search query
            search_fields: Fields to search in
            fuzzy: Whether to use fuzzy matching

        Returns:
            Tuple of (score, matched_fields)
        """
        score = 0.0
        matched_fields = []
        query_lower = query.lower()

        # Field weights
        weights = {
            'title': 3.0,
            'source_dir': 3.0,
            'source_repo': 3.0,
            'tags': 2.0,
            'summary': 1.5,
            'content': 1.0,
            'frequent_words': 1.0
        }

        for field in search_fields:
            field_value = self._get_field_value(note, field)
            if not field_value:
                continue

            weight = weights.get(field, 1.0)
            field_score = 0.0

            if fuzzy:
                field_score = self.fuzzy_match(field_value, query) / 100.0
            else:
                # Exact matching with bonus for word boundaries
                if query_lower in field_value.lower():
                    field_score = 1.0
                    # Bonus for exact word match
                    words = re.findall(r'\b\w+\b', field_value.lower())
                    if query_lower in words:
                        field_score = 1.5

            if field_score > 0:
                score += field_score * weight
                matched_fields.append(field)

        # Apply recency boost
        score = self._apply_recency_boost(note, score)

        return score, matched_fields

    def _get_field_value(self, note: Note, field: str) -> str:
        """Get the value of a field from a note.

        Args:
            note: Note instance
            field: Field name

        Returns:
            Field value as string
        """
        if field == 'title':
            return note.title
        elif field == 'content':
            return note.content
        elif field == 'tags':
            return ' '.join(note.tags)
        elif field == 'summary':
            return note.get_summary()
        elif field == 'frequent_words':
            return ' '.join(note.get_frequent_words())
        elif field == 'friendly_name':
            return note.friendly_name.replace('_', ' ')
        else:
            return getattr(note, field, '')

    def _apply_recency_boost(self, note: Note, score: float) -> float:
        """Apply a recency boost to the score.

        Args:
            note: Note instance
            score: Current score

        Returns:
            Boosted score
        """
        if score <= 0:
            return score

        try:
            updated_str = note.updated_at.replace('Z', '+00:00')
            updated_dt = datetime.fromisoformat(updated_str)
            days_ago = (datetime.now(timezone.utc) - updated_dt).days

            # Decay over 365 days, max 20% boost
            recency_factor = max(0, 1.0 - (days_ago / 365))
            score += score * recency_factor * 0.2
        except Exception:
            pass

        return score

    def _filter_by_date(self, notes: List[Note], date_from: str = None,
                       date_to: str = None) -> List[Note]:
        """Filter notes by date range.

        Args:
            notes: List of notes to filter
            date_from: Start date
            date_to: End date

        Returns:
            Filtered list of notes
        """
        result = []

        # Normalise dates to YYYYMMDD format
        if date_from:
            date_from = date_from[:8].ljust(8, '0')
        if date_to:
            date_to = date_to[:8].ljust(8, '9')

        for note in notes:
            note_date = note.date_key[:8]

            if date_from and note_date < date_from:
                continue
            if date_to and note_date > date_to:
                continue

            result.append(note)

        return result

    def _filter_by_tags(self, notes: List[Note], tags: List[str],
                       match_all: bool = False) -> List[Note]:
        """Filter notes by tags.

        Args:
            notes: List of notes to filter
            tags: Tags to match
            match_all: Require all tags to match

        Returns:
            Filtered list of notes
        """
        tags_lower = {tag.lower() for tag in tags}
        result = []

        for note in notes:
            note_tags_lower = {tag.lower() for tag in note.tags}

            if match_all:
                if tags_lower.issubset(note_tags_lower):
                    result.append(note)
            else:
                if tags_lower & note_tags_lower:  # Any intersection
                    result.append(note)

        return result

    def _filter_by_pattern(self, notes: List[Note], pattern: str) -> List[Note]:
        """Filter notes by friendly name pattern.

        Args:
            notes: List of notes to filter
            pattern: Regex pattern

        Returns:
            Filtered list of notes
        """
        try:
            regex = re.compile(pattern, re.IGNORECASE)
        except re.error as e:
            logger.warning(f"Invalid regex pattern '{pattern}': {e}")
            return notes

        return [note for note in notes if regex.search(note.friendly_name)]

    def advanced_search(self, query: str, tags: List[str] = None,
                       date_from: str = None, date_to: str = None,
                       fuzzy: bool = False, boost_tags: List[str] = None,
                       limit: int = None) -> List[SearchResult]:
        """Advanced search combining text search with filters.

        Args:
            query: Search query
            tags: Filter by tags
            date_from: Start date
            date_to: End date
            fuzzy: Enable fuzzy matching
            boost_tags: Tags to boost in ranking
            limit: Maximum results

        Returns:
            List of SearchResult objects
        """
        if limit is None:
            limit = self.max_results

        # Start with text search
        results = self.search_notes(query, fuzzy=fuzzy, limit=None)

        # Apply additional filters
        if date_from or date_to:
            filtered_notes = self._filter_by_date(
                [r.note for r in results], date_from, date_to
            )
            filtered_ulids = {n.ulid for n in filtered_notes}
            results = [r for r in results if r.note.ulid in filtered_ulids]

        if tags:
            filtered_notes = self._filter_by_tags(
                [r.note for r in results], tags
            )
            filtered_ulids = {n.ulid for n in filtered_notes}
            results = [r for r in results if r.note.ulid in filtered_ulids]

        # Apply tag boost
        if boost_tags:
            boost_tags_lower = {t.lower() for t in boost_tags}
            for result in results:
                note_tags_lower = {t.lower() for t in result.note.tags}
                matching = boost_tags_lower & note_tags_lower
                result.score += len(matching) * 0.5

            # Re-sort after boosting
            results.sort(key=lambda r: r.score, reverse=True)

        return results[:limit]
