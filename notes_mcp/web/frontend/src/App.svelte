<script>
  import { onMount } from 'svelte';
  import { fetchNotes, fetchTags, fetchStats } from './lib/api.js';
  import SearchBar from './lib/SearchBar.svelte';
  import TagFilter from './lib/TagFilter.svelte';
  import NoteList from './lib/NoteList.svelte';
  import NoteDetail from './lib/NoteDetail.svelte';

  let notes = [];
  let tags = [];
  let stats = null;
  let selectedNote = null;
  let loading = true;
  let error = null;

  let searchQuery = '';
  let selectedTags = [];
  let sortBy = 'date';

  async function loadData() {
    loading = true;
    error = null;
    try {
      const [notesData, tagsData, statsData] = await Promise.all([
        fetchNotes({
          search: searchQuery,
          tags: selectedTags.join(','),
          sort: sortBy
        }),
        fetchTags(),
        fetchStats()
      ]);
      notes = notesData.notes;
      tags = tagsData.tags;
      stats = statsData;
    } catch (e) {
      error = e.message;
    } finally {
      loading = false;
    }
  }

  function handleSearch(event) {
    searchQuery = event.detail;
    loadData();
  }

  function handleTagSelect(event) {
    const tag = event.detail;
    if (selectedTags.includes(tag)) {
      selectedTags = selectedTags.filter(t => t !== tag);
    } else {
      selectedTags = [...selectedTags, tag];
    }
    loadData();
  }

  function handleSortChange(event) {
    sortBy = event.detail;
    loadData();
  }

  function handleNoteSelect(event) {
    selectedNote = event.detail;
  }

  function handleBack() {
    selectedNote = null;
  }

  onMount(loadData);
</script>

<main>
  <header>
    <h1>Notes MCP</h1>
  </header>

  {#if selectedNote}
    <NoteDetail ulid={selectedNote} on:back={handleBack} />
  {:else}
    <SearchBar
      value={searchQuery}
      {sortBy}
      on:search={handleSearch}
      on:sortChange={handleSortChange}
    />

    <TagFilter
      {tags}
      {selectedTags}
      on:select={handleTagSelect}
    />

    {#if loading}
      <div class="loading">Loading notes...</div>
    {:else if error}
      <div class="error">Error: {error}</div>
    {:else}
      <NoteList {notes} on:select={handleNoteSelect} />
    {/if}
  {/if}
</main>

<style>
  main {
    min-height: 100vh;
  }

  header {
    margin-bottom: 24px;
  }

  header h1 {
    font-size: 1.75rem;
    font-weight: 600;
    color: var(--text-primary);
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
