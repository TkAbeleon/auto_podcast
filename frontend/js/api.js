// Client minimal de l'API. Même origine que le backend : pas de CORS nécessaire.
const API_BASE = "/api/v1";

export async function getHealth() {
  const response = await fetch(`${API_BASE}/health`, { headers: { Accept: "application/json" } });
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  return response.json();
}

async function request(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: { Accept: "application/json", ...(options.body ? { "Content-Type": "application/json" } : {}) },
    ...options,
  });
  const data = await response.json().catch(() => null);
  if (!response.ok) throw new Error(data?.error?.message ?? `Erreur HTTP ${response.status}`);
  return data;
}

export const listProfiles = () => request("/profiles");
export const listEpisodes = () => request("/episodes");
export const createEpisode = (title, profileId) =>
  request("/episodes", { method: "POST", body: JSON.stringify({ title, profile_id: profileId }) });
