<script>
  import { createEventDispatcher } from 'svelte';
  import NoteCard from './NoteCard.svelte';

  export let notes = [];

  const dispatch = createEventDispatcher();

  function handleSelect(event) {
    dispatch('select', event.detail);
  }
</script>

{#if notes.length === 0}
  <div class="empty">
    <p>No notes found</p>
  </div>
{:else}
  <div class="note-grid">
    {#each notes as note (note.ulid)}
      <NoteCard {note} on:select={handleSelect} />
    {/each}
  </div>
{/if}

<style>
  .note-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
    gap: 16px;
  }

  .empty {
    text-align: center;
    padding: 48px;
    color: var(--text-secondary);
  }
</style>
