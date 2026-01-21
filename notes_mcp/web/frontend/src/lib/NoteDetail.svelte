<script>
  import { onMount, createEventDispatcher } from 'svelte';
  import { marked } from 'marked';
  import { fetchNote } from './api.js';

  export let ulid;

  const dispatch = createEventDispatcher();

  let note = null;
  let loading = true;
  let error = null;

  async function loadNote() {
    loading = true;
    error = null;
    try {
      note = await fetchNote(ulid);
    } catch (e) {
      error = e.message;
    } finally {
      loading = false;
    }
  }

  function handleBack() {
    dispatch('back');
  }

  function formatDate(dateString) {
    const date = new Date(dateString);
    return date.toLocaleDateString('en-GB', {
      day: 'numeric',
      month: 'long',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit'
    });
  }

  onMount(loadNote);
</script>

<div class="note-detail">
  <header class="detail-header">
    <button class="back-btn" on:click={handleBack}>
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
        <path d="m15 18-6-6 6-6"/>
      </svg>
      Back
    </button>
    {#if note}
      <h1 class="title">{note.title}</h1>
    {/if}
  </header>

  {#if loading}
    <div class="loading">Loading note...</div>
  {:else if error}
    <div class="error">Error: {error}</div>
  {:else if note}
    <div class="content-wrapper">
      <article class="content">
        <div class="markdown-content">
          {@html marked(note.content)}
        </div>
      </article>

      <aside class="sidebar">
        <section class="stats-section">
          <h3>Stats</h3>
          <div class="stat">
            <span class="stat-label">Words</span>
            <span class="stat-value">{note.stats.word_count}</span>
          </div>
          <div class="stat">
            <span class="stat-label">Created</span>
            <span class="stat-value">{formatDate(note.created_at)}</span>
          </div>
          <div class="stat">
            <span class="stat-label">Updated</span>
            <span class="stat-value">{formatDate(note.updated_at)}</span>
          </div>
        </section>

        {#if note.stats.top_words.length > 0}
          <section class="stats-section">
            <h3>Top Words</h3>
            <ul class="word-list">
              {#each note.stats.top_words as item}
                <li>
                  <span class="word">{item.word}</span>
                  <span class="count">{item.count}</span>
                </li>
              {/each}
            </ul>
          </section>
        {/if}

        {#if note.tags.length > 0}
          <section class="stats-section">
            <h3>Tags</h3>
            <div class="tags">
              {#each note.tags as tag}
                <span class="tag">{tag}</span>
              {/each}
            </div>
          </section>
        {/if}
      </aside>
    </div>
  {/if}
</div>

<style>
  .note-detail {
    animation: fadeIn 0.2s ease;
  }

  @keyframes fadeIn {
    from { opacity: 0; transform: translateY(8px); }
    to { opacity: 1; transform: translateY(0); }
  }

  .detail-header {
    margin-bottom: 24px;
  }

  .back-btn {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    color: var(--accent-color);
    font-size: 14px;
    margin-bottom: 12px;
    padding: 4px 0;
  }

  .back-btn:hover {
    text-decoration: underline;
  }

  .back-btn svg {
    width: 18px;
    height: 18px;
  }

  .title {
    font-size: 1.5rem;
    font-weight: 600;
  }

  .content-wrapper {
    display: grid;
    grid-template-columns: 1fr 280px;
    gap: 32px;
    align-items: start;
  }

  @media (max-width: 768px) {
    .content-wrapper {
      grid-template-columns: 1fr;
    }

    .sidebar {
      order: -1;
    }
  }

  .content {
    background: var(--bg-secondary);
    border-radius: var(--radius-md);
    padding: 32px;
    box-shadow: var(--shadow-sm);
  }

  .sidebar {
    position: sticky;
    top: 24px;
  }

  .stats-section {
    background: var(--bg-secondary);
    border-radius: var(--radius-md);
    padding: 20px;
    box-shadow: var(--shadow-sm);
    margin-bottom: 16px;
  }

  .stats-section h3 {
    font-size: 13px;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.5px;
    color: var(--text-secondary);
    margin-bottom: 12px;
  }

  .stat {
    display: flex;
    justify-content: space-between;
    padding: 6px 0;
    font-size: 14px;
  }

  .stat-label {
    color: var(--text-secondary);
  }

  .stat-value {
    font-weight: 500;
  }

  .word-list {
    list-style: none;
  }

  .word-list li {
    display: flex;
    justify-content: space-between;
    padding: 4px 0;
    font-size: 14px;
  }

  .word-list .word {
    color: var(--text-primary);
  }

  .word-list .count {
    color: var(--text-muted);
    font-size: 13px;
  }

  .tags {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }

  .loading, .error {
    text-align: center;
    padding: 48px;
    color: var(--text-secondary);
  }

  .error {
    color: #d93025;
  }
</style>
