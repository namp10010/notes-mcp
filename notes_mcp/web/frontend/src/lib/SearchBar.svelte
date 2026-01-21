<script>
  import { createEventDispatcher } from 'svelte';

  export let value = '';
  export let sortBy = 'date';

  const dispatch = createEventDispatcher();

  let timeout;

  function handleInput(event) {
    clearTimeout(timeout);
    const query = event.target.value;
    timeout = setTimeout(() => {
      dispatch('search', query);
    }, 300);
  }

  function handleSortChange(event) {
    dispatch('sortChange', event.target.value);
  }
</script>

<div class="search-bar">
  <div class="search-input-wrapper">
    <svg class="search-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
      <circle cx="11" cy="11" r="8"/>
      <path d="m21 21-4.35-4.35"/>
    </svg>
    <input
      type="text"
      placeholder="Search notes..."
      value={value}
      on:input={handleInput}
    />
  </div>

  <select value={sortBy} on:change={handleSortChange}>
    <option value="date">Date</option>
    <option value="title">Title</option>
  </select>
</div>

<style>
  .search-bar {
    display: flex;
    gap: 12px;
    margin-bottom: 20px;
  }

  .search-input-wrapper {
    flex: 1;
    position: relative;
  }

  .search-icon {
    position: absolute;
    left: 14px;
    top: 50%;
    transform: translateY(-50%);
    width: 18px;
    height: 18px;
    color: var(--text-muted);
    pointer-events: none;
  }

  input {
    width: 100%;
    padding-left: 42px;
  }

  select {
    min-width: 100px;
    cursor: pointer;
  }
</style>
