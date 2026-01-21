<script>
  import { createEventDispatcher } from 'svelte';

  export let tags = [];
  export let selectedTags = [];

  const dispatch = createEventDispatcher();

  let showAll = false;
  $: visibleTags = showAll ? tags : tags.slice(0, 8);
  $: hiddenCount = tags.length - 8;

  function handleTagClick(tagName) {
    dispatch('select', tagName);
  }

  function toggleShowAll() {
    showAll = !showAll;
  }
</script>

{#if tags.length > 0}
  <div class="tag-filter">
    <span class="label">Tags:</span>
    <div class="tags">
      {#each visibleTags as tag}
        <button
          class="tag"
          class:active={selectedTags.includes(tag.name)}
          on:click={() => handleTagClick(tag.name)}
        >
          {tag.name}
          <span class="count">({tag.count})</span>
        </button>
      {/each}
      {#if hiddenCount > 0}
        <button class="tag more" on:click={toggleShowAll}>
          {showAll ? 'Show less' : `+${hiddenCount} more`}
        </button>
      {/if}
    </div>
  </div>
{/if}

<style>
  .tag-filter {
    display: flex;
    align-items: flex-start;
    gap: 12px;
    margin-bottom: 24px;
  }

  .label {
    color: var(--text-secondary);
    font-size: 14px;
    padding-top: 6px;
    flex-shrink: 0;
  }

  .tags {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
  }

  .tag .count {
    opacity: 0.7;
    font-size: 12px;
    margin-left: 2px;
  }

  .tag.more {
    background-color: transparent;
    color: var(--accent-color);
    border: 1px dashed var(--border-color);
  }

  .tag.more:hover {
    background-color: var(--bg-hover);
  }
</style>
