// Client minimal de l'API. Même origine que le backend : pas de CORS nécessaire.
const API_BASE = "/api/v1";

export async function getHealth() {
  const response = await fetch(`${API_BASE}/health`, { headers: { Accept: "application/json" } });
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  return response.json();
}
