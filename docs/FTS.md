# FTS5 — Full-Text Search for SQLite

## What FTS5 is

FTS5 (Full-Text Search 5) is a SQLite extension that adds an inverted index — the same data structure behind Elasticsearch, Lucene, and every serious search engine. Instead of scanning every row and doing substring matching in Python, FTS5 pre-builds a token-to-document mapping at write time so lookups are O(log n) instead of O(n).

You create a virtual table:

```sql
CREATE VIRTUAL TABLE notes_fts USING fts5(title, content, tags, summary);
```

Then query it with:

```sql
SELECT * FROM notes_fts WHERE notes_fts MATCH 'project planning' ORDER BY rank;
```

FTS5 handles tokenisation, stemming, ranking (BM25), prefix queries, phrase matching, and boolean operators (`AND`, `OR`, `NOT`) natively.

## What it would replace

In the current codebase, FTS5 would replace the entire keyword search path:

- `IndexManager.search_text` — the linear scan with `query_lower in field_value.lower()`
- `SearchEngine._calculate_relevance` (non-fuzzy branch) — the per-field substring matching and word-boundary bonus
- Field weighting — FTS5 supports column weights in BM25 ranking natively
- The `TextAnalyzer` tokenisation and stop-word removal — FTS5 has built-in tokenisers

## Why you should consider it

**Performance**: the current approach loads every note into Python, iterates every field of every note, and does string matching in a loop. FTS5 does this in C with a precomputed inverted index. The difference is negligible at 100 notes but significant at 1,000+.

**Better ranking**: BM25 (the default FTS5 ranker) accounts for term frequency, document length normalisation, and inverse document frequency. The current scoring is simpler — a flat 1.0 for substring match, 1.5 for word-boundary match. BM25 would naturally rank a note that mentions "planning" 5 times in a short document higher than one that mentions it once in a long document.

**Richer query syntax**: FTS5 gives you phrase matching (`"project planning"`), prefix queries (`plan*`), boolean operators (`project AND NOT meeting`), and column filters (`title:planning`) for free.

**Zero dependencies**: FTS5 is compiled into Python's bundled SQLite on all major platforms. Nothing extra to install.

## Why you might not need it

**You already have semantic search**: FTS5 solves the "finding relevant documents by keywords" problem. Semantic search solves a superset of that — it handles synonyms, paraphrasing, and conceptual similarity that no keyword engine can match. If semantic search is always enabled, FTS5 is improving the weaker half of your hybrid pipeline.

**Fuzzy matching is a gap**: FTS5 does not do fuzzy/approximate matching. It handles typo tolerance only through prefix queries (`plan*`) and possibly custom tokenisers, but not Levenshtein-style fuzzy matching like `thefuzz` does. If a user types "planing" (missing an 'n'), FTS5 won't match "planning". You'd still need `thefuzz` or a similar library as a fallback for the `fuzzy=true` path.

**Added complexity for a small collection**: migrating to SQLite + FTS5 means maintaining a schema, handling migrations, and keeping the FTS index in sync with the main table (via triggers or manual inserts). For a personal notes tool with a few hundred notes, the current approach is fast enough and simpler to debug — it's just a CSV you can open in any text editor.

**Two search engines to keep in sync**: you'd have FTS5 for keyword search and FAISS for semantic search, both needing to be updated on every write. The consistency problem doesn't go away — it just moves from CSV+FAISS to SQLite+FAISS.

## Comparison

| Factor | Current (CSV + Python loops) | FTS5 |
|---|---|---|
| Keyword search speed | O(n) per query | O(log n) per query |
| Ranking quality | Flat substring + field weights | BM25 with TF-IDF |
| Query syntax | Single substring only | Phrases, booleans, prefix, column filters |
| Fuzzy matching | Yes (thefuzz) | No — still need thefuzz |
| Dependencies | None extra | None extra (bundled in Python's sqlite3) |
| Debugging | Open CSV in a text editor | Need an SQLite client |
| Complexity | Simple loop | Schema, triggers, sync logic |

## Verdict

If you're migrating to SQLite anyway (which makes sense for the update/delete/consistency reasons), adding FTS5 is almost free and strictly better for the non-fuzzy keyword path. But it's not a reason to migrate on its own — semantic search already covers most of what FTS5 offers, and it doesn't help with fuzzy matching at all.
