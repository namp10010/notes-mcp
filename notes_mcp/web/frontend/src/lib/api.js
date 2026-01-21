const API_BASE = '/api';

export async function fetchNotes({ limit = 12, search = '', tags = '', sort = 'date' } = {}) {
  const params = new URLSearchParams();
  params.set('limit', limit);
  if (search) params.set('search', search);
  if (tags) params.set('tags', tags);
  params.set('sort', sort);

  const response = await fetch(`${API_BASE}/notes?${params}`);
  if (!response.ok) throw new Error('Failed to fetch notes');
  return response.json();
}

export async function fetchNote(ulid) {
  const response = await fetch(`${API_BASE}/notes/${ulid}`);
  if (!response.ok) throw new Error('Failed to fetch note');
  return response.json();
}

export async function fetchTags() {
  const response = await fetch(`${API_BASE}/tags`);
  if (!response.ok) throw new Error('Failed to fetch tags');
  return response.json();
}

export async function fetchStats() {
  const response = await fetch(`${API_BASE}/stats`);
  if (!response.ok) throw new Error('Failed to fetch stats');
  return response.json();
}
