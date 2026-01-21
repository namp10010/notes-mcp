<script>
  import { createEventDispatcher } from 'svelte';

  export let note;

  const dispatch = createEventDispatcher();

  function handleClick() {
    dispatch('select', note.ulid);
  }

  function formatDate(dateString) {
    const date = new Date(dateString);
    return date.toLocaleDateString('en-GB', {
      day: 'numeric',
      month: 'short',
      year: date.getFullYear() !== new Date().getFullYear() ? 'numeric' : undefined
    });
  }
</script>

<button class="card note-card" on:click={handleClick}>
  <h3 class="title">{note.title}</h3>
  <p class="preview">{note.preview || 'No content'}</p>
  <div class="footer">
    <div class="tags">
      {#each note.tags.slice(0, 3) as tag}
        <span class="tag-badge">{tag}</span>
      {/each}
      {#if note.tags.length > 3}
        <span class="tag-badge more">+{note.tags.length - 3}</span>
      {/if}
    </div>
    <span class="date">{formatDate(note.updated_at)}</span>
  </div>
</button>

<style>
  .note-card {
    display: flex;
    flex-direction: column;
    padding: 16px;
    text-align: left;
    cursor: pointer;
    width: 100%;
    height: 100%;
    min-height: 160px;
  }

  .title {
    font-size: 1rem;
    font-weight: 600;
    margin-bottom: 8px;
    color: var(--text-primary);
    line-height: 1.3;
  }

  .preview {
    flex: 1;
    font-size: 14px;
    color: var(--text-secondary);
    line-height: 1.5;
    overflow: hidden;
    display: -webkit-box;
    -webkit-line-clamp: 3;
    -webkit-box-orient: vertical;
  }

  .footer {
    display: flex;
    justify-content: space-between;
    align-items: flex-end;
    margin-top: 12px;
    gap: 8px;
  }

  .tags {
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
    flex: 1;
    min-width: 0;
  }

  .tag-badge {
    font-size: 11px;
    padding: 2px 8px;
    background-color: var(--bg-primary);
    color: var(--text-secondary);
    border-radius: 100px;
    white-space: nowrap;
  }

  .tag-badge.more {
    background-color: transparent;
    color: var(--text-muted);
  }

  .date {
    font-size: 12px;
    color: var(--text-muted);
    white-space: nowrap;
  }
</style>
