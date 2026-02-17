"""
Semantic search engine using embeddings and FAISS.

Provides vector-based semantic similarity search for finding conceptually
similar notes regardless of exact keyword matches.
"""

import json
import logging
import os
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Tuple

import numpy as np

from .config import Config
from .note import Note

logger = logging.getLogger(__name__)

try:
    import faiss
    FAISS_AVAILABLE = True
except ImportError:
    FAISS_AVAILABLE = False
    logger.warning("FAISS not available, semantic search disabled")

try:
    from sentence_transformers import SentenceTransformer
    SENTENCE_TRANSFORMERS_AVAILABLE = True
except ImportError:
    SENTENCE_TRANSFORMERS_AVAILABLE = False
    logger.warning("sentence-transformers not available, semantic search disabled")


@dataclass
class SemanticSearchResult:
    """Represents a semantic search result."""
    note: Note
    similarity_score: float  # 0-1, higher is more similar


class SemanticEngine:
    """Semantic search engine using embeddings and FAISS."""

    def __init__(self, notes_dir: str, config: Config = None, model_name: str = "bge-small-en-v1.5"):
        """Initialise the semantic engine.

        Args:
            notes_dir: Directory containing notes
            config: Configuration object
            model_name: Name of the sentence transformer model to use
        """
        self.config = config or Config()
        self.notes_dir = Path(notes_dir).expanduser()
        self.model_name = model_name
        self.index_path = self.notes_dir / ".semantic_index.faiss"
        self.metadata_path = self.notes_dir / ".semantic_metadata.json"

        self.model = None
        self.index = None
        self.metadata = []  # List of {"ulid": str, "embedding_id": int}
        self.embedding_dim = 384  # Dimension of bge-small-en-v1.5

        self.enabled = SENTENCE_TRANSFORMERS_AVAILABLE and FAISS_AVAILABLE

        if self.enabled:
            self._load_model()
            self._load_index()

    def _load_model(self):
        """Load the sentence transformer model."""
        try:
            logger.info(f"Loading embedding model: {self.model_name}")
            self.model = SentenceTransformer(self.model_name)
        except Exception as e:
            logger.warning(f"Failed to load embedding model '{self.model_name}': {e}")
            logger.info("Falling back to all-MiniLM-L6-v2")
            try:
                self.model = SentenceTransformer('all-MiniLM-L6-v2')
                self.embedding_dim = 384
            except Exception as e2:
                logger.error(f"Failed to load fallback model: {e2}")
                self.enabled = False

    def _load_index(self):
        """Load FAISS index and metadata from disk."""
        if not self.index_path.exists():
            # Create new index
            self.index = faiss.IndexFlatL2(self.embedding_dim)
            self.metadata = []
            return

        try:
            self.index = faiss.read_index(str(self.index_path))
            with open(self.metadata_path, 'r') as f:
                self.metadata = json.load(f)
            logger.info(f"Loaded semantic index with {len(self.metadata)} notes")
        except Exception as e:
            logger.error(f"Failed to load semantic index: {e}")
            # Create new index on error
            self.index = faiss.IndexFlatL2(self.embedding_dim)
            self.metadata = []

    def _save_index(self):
        """Save FAISS index and metadata to disk."""
        if not self.enabled or self.index is None:
            return

        try:
            self.notes_dir.mkdir(parents=True, exist_ok=True)
            faiss.write_index(self.index, str(self.index_path))
            with open(self.metadata_path, 'w') as f:
                json.dump(self.metadata, f)
        except Exception as e:
            logger.error(f"Failed to save semantic index: {e}")

    def add_note(self, note: Note):
        """Add a note's embedding to the index.

        Args:
            note: Note to add
        """
        if not self.enabled or self.model is None:
            return

        try:
            # Generate embedding from title + content
            text = f"{note.title} {note.content}"
            embedding = self.model.encode(text, convert_to_numpy=True)

            # Add to FAISS index
            embedding = embedding.reshape(1, -1).astype(np.float32)
            embedding_id = len(self.metadata)
            self.index.add(embedding)

            # Store metadata
            self.metadata.append({
                "ulid": note.ulid,
                "embedding_id": embedding_id
            })

            self._save_index()
            logger.debug(f"Added embedding for note {note.ulid}")
        except Exception as e:
            logger.error(f"Failed to add note embedding: {e}")

    def remove_note(self, ulid: str):
        """Remove a note's embedding from the index.

        Note: FAISS doesn't support deletion, so we rebuild the index
        from the remaining embeddings.

        Args:
            ulid: ULID of note to remove
        """
        if not self.enabled or self.index is None:
            return

        try:
            # Collect indices to keep
            remaining = []
            for m in self.metadata:
                if m["ulid"] != ulid:
                    remaining.append(m)

            if len(remaining) == len(self.metadata):
                logger.warning(f"Note {ulid} not found in semantic index")
                return

            # Reconstruct embeddings for the entries we are keeping
            old_index = self.index
            new_index = faiss.IndexFlatL2(self.embedding_dim)

            for m in remaining:
                vec = old_index.reconstruct(m["embedding_id"])
                new_index.add(vec.reshape(1, -1))

            # Reassign embedding_ids to match new index positions
            self.metadata = [
                {"ulid": m["ulid"], "embedding_id": i}
                for i, m in enumerate(remaining)
            ]
            self.index = new_index

            self._save_index()
            logger.debug(f"Removed embedding for note {ulid}, index rebuilt")
        except Exception as e:
            logger.error(f"Failed to remove note {ulid} from semantic index: {e}")

    def rebuild_index(self, notes: List[Note]):
        """Rebuild the semantic index from scratch.

        Args:
            notes: List of all notes to index
        """
        if not self.enabled:
            return

        try:
            logger.info(f"Rebuilding semantic index for {len(notes)} notes")
            self.index = faiss.IndexFlatL2(self.embedding_dim)
            self.metadata = []

            for note in notes:
                self.add_note(note)

            self._save_index()
            logger.info("Semantic index rebuilt successfully")
        except Exception as e:
            logger.error(f"Failed to rebuild semantic index: {e}")

    def search(self, query: str, limit: int = 10) -> List[SemanticSearchResult]:
        """Search for semantically similar notes.

        Args:
            query: Search query
            limit: Maximum number of results

        Returns:
            List of SemanticSearchResult ordered by similarity
        """
        if not self.enabled or self.model is None or self.index is None:
            return []

        if not query or len(self.metadata) == 0:
            return []

        try:
            # Encode query
            query_embedding = self.model.encode(query, convert_to_numpy=True)
            query_embedding = query_embedding.reshape(1, -1).astype(np.float32)

            # Search FAISS index
            distances, indices = self.index.search(query_embedding, min(limit, len(self.metadata)))

            # Convert distances to similarity scores (L2 distance to similarity)
            # Normalize: distance 0 = score 1.0, distance ~10 = score 0.0
            max_distance = 10.0  # Empirical threshold
            results = []

            for idx, distance in zip(indices[0], distances[0]):
                if idx == -1:  # FAISS returns -1 for unused results
                    continue

                if idx >= len(self.metadata):
                    continue

                # Convert L2 distance to similarity (0-1)
                similarity = max(0.0, 1.0 - (distance / max_distance))
                results.append((idx, similarity))

            return results
        except Exception as e:
            logger.error(f"Semantic search failed: {e}")
            return []

    def search_with_notes(self, query: str, notes: List[Note], limit: int = 10
                         ) -> List[Tuple[Note, float]]:
        """Search and return actual note objects with similarity scores.

        Args:
            query: Search query
            notes: List of all notes (for mapping)
            limit: Maximum number of results

        Returns:
            List of (Note, similarity_score) tuples
        """
        results = self.search(query, limit)

        # Map embedding IDs to notes
        note_by_ulid = {note.ulid: note for note in notes}
        search_results = []

        for embedding_id, similarity in results:
            if embedding_id < len(self.metadata):
                ulid = self.metadata[embedding_id]["ulid"]
                if ulid in note_by_ulid:
                    search_results.append((note_by_ulid[ulid], similarity))

        return search_results

    def is_enabled(self) -> bool:
        """Check if semantic search is enabled.

        Returns:
            True if enabled, False otherwise
        """
        return self.enabled
