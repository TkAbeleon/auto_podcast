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

export const listMedia = (episodeId) => request(`/episodes/${episodeId}/media`);
export const uploadVoiceOff = (episodeId, file) => {
  const body = new FormData();
  body.append("file", file);
  return request(`/episodes/${episodeId}/media/voice-off`, { method: "POST", body });
};

export const startSegmentation = (episodeId) =>
  request(`/episodes/${episodeId}/voice-off/segmentation`, { method: "POST" });
export const getTask = (taskId) => request(`/tasks/${taskId}`);
