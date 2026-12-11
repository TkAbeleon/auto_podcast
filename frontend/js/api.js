// Client de l'API Auto Podcast. Même origine que le backend : pas de CORS.
const API_BASE = "/api/v1";

export class ApiError extends Error {
  constructor(message, status, code) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

async function request(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: { Accept: "application/json", ...(options.body instanceof FormData ? {} : options.body ? { "Content-Type": "application/json" } : {}) },
    ...options,
  });
  if (response.status === 204) return null;
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    throw new ApiError(data?.error?.message ?? `Erreur HTTP ${response.status}`, response.status, data?.error?.code);
  }
  return data;
}

export const getHealth = () => request("/health");
export const getApiInfo = () => request("");

export const listProfiles = () => request("/profiles");
export const getProfile = (profileId) => request(`/profiles/${profileId}`);

export const listEpisodes = () => request("/episodes");
export const createEpisode = (title, profileId) =>
  request("/episodes", { method: "POST", body: JSON.stringify({ title, profile_id: profileId }) });
export const getEpisode = (episodeId) => request(`/episodes/${episodeId}`);
export const renameEpisode = (episodeId, title) =>
  request(`/episodes/${episodeId}`, { method: "PATCH", body: JSON.stringify({ title }) });
export const deleteEpisode = (episodeId) =>
  request(`/episodes/${episodeId}`, { method: "DELETE" });

export const getSettings = (episodeId) => request(`/episodes/${episodeId}/settings`);
export const putSettings = (episodeId, settings) =>
  request(`/episodes/${episodeId}/settings`, { method: "PUT", body: JSON.stringify(settings) });

export const listMedia = (episodeId) => request(`/episodes/${episodeId}/media`);
export const importMedia = (episodeId, role, file, orderIndex = null) => {
  const body = new FormData();
  body.append("file", file);
  body.append("role", role);
  if (orderIndex !== null) body.append("order_index", String(orderIndex));
  return request(`/episodes/${episodeId}/media`, { method: "POST", body });
};
export const uploadVoiceOff = (episodeId, file) => importMedia(episodeId, "voice_off", file);
export const setMediaOrder = (episodeId, mediaId, orderIndex) =>
  request(`/episodes/${episodeId}/media/${mediaId}`, {
    method: "PATCH",
    body: JSON.stringify({ order_index: orderIndex }),
  });
export const deleteMedia = (episodeId, mediaId) =>
  request(`/episodes/${episodeId}/media/${mediaId}`, { method: "DELETE" });

export const startAnalysis = (episodeId) =>
  request(`/episodes/${episodeId}/analysis`, { method: "POST" });
export const getAnalysis = (episodeId) => request(`/episodes/${episodeId}/analysis`);

export const startSegmentation = (episodeId) =>
  request(`/episodes/${episodeId}/voice-off/segmentation`, { method: "POST" });
export const startMontage = (episodeId) =>
  request(`/episodes/${episodeId}/montage`, { method: "POST" });
export const getMontageStatus = (episodeId) => request(`/episodes/${episodeId}/montage`);
export const getTimeline = (episodeId) => request(`/episodes/${episodeId}/timeline`);

export const getTask = (taskId) => request(`/tasks/${taskId}`);
export const listEpisodeTasks = (episodeId) => request(`/episodes/${episodeId}/tasks`);

// URLs audio directes (lecture et téléchargement dans le navigateur).
export const audioUrl = {
  montage: (episodeId) => `${API_BASE}/episodes/${episodeId}/audio/montage`,
  voiceOffClean: (episodeId) => `${API_BASE}/episodes/${episodeId}/audio/voice-off-clean`,
  media: (episodeId, mediaId) => `${API_BASE}/episodes/${episodeId}/audio/media/${mediaId}`,
  output: (episodeId, filename) => `${API_BASE}/episodes/${episodeId}/audio/outputs/${encodeURIComponent(filename)}`,
};

// URL de téléchargement réel : le backend répond alors en
// « Content-Disposition: attachment » avec le nom de fichier demandé
// (RFC 5987 pour les accents), le navigateur l'enregistre tel quel.
function buildDownloadUrl(base, filename) {
  const url = new URL(base, window.location.origin);
  url.searchParams.set("download", "1");
  if (filename) url.searchParams.set("filename", filename);
  return url.pathname + url.search;
}

export const downloadUrl = {
  montage: (episodeId, filename) => buildDownloadUrl(audioUrl.montage(episodeId), filename),
  voiceOffClean: (episodeId, filename) => buildDownloadUrl(audioUrl.voiceOffClean(episodeId), filename),
  media: (episodeId, mediaId, filename) => buildDownloadUrl(audioUrl.media(episodeId, mediaId), filename),
  output: (episodeId, filename, saveAs) => buildDownloadUrl(audioUrl.output(episodeId, filename), saveAs ?? filename),
};

// Sonde légère : le fichier existe-t-il réellement sur le serveur ?
// (évite de proposer un bouton qui enregistrerait une réponse d'erreur JSON)
// HEAD d'abord ; repli sur un GET d'une plage d'un octet si HEAD est refusé.
export async function audioAvailable(url) {
  try {
    const response = await fetch(url, { method: "HEAD" });
    if (response.ok || response.status === 404) return response.ok;
  } catch {
    /* serveur injoignable : repli ci-dessous */
  }
  try {
    const response = await fetch(url, { headers: { Range: "bytes=0-0" } });
    return response.status === 206 || response.status === 200;
  } catch {
    return false;
  }
}

// Interroge une tâche jusqu'à sa fin (polling régulier).
export async function waitForTask(taskId, onTick = null, intervalMs = 500) {
  let task = await getTask(taskId);
  while (task.status === "queued" || task.status === "running") {
    if (onTick) onTick(task);
    await new Promise((resolve) => setTimeout(resolve, intervalMs));
    task = await getTask(taskId);
  }
  if (onTick) onTick(task);
  return task;
}

export function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}
