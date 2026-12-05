// Aides de formatage partagées (durées, tailles, dates, états).

export function formatDuration(ms) {
  if (ms === null || ms === undefined || Number.isNaN(ms)) return "—";
  const totalSeconds = Math.round(ms / 1000);
  const hours = Math.floor(totalSeconds / 3600);
  const minutes = Math.floor((totalSeconds % 3600) / 60);
  const seconds = totalSeconds % 60;
  if (hours > 0) {
    return `${hours} h ${String(minutes).padStart(2, "0")} min ${String(seconds).padStart(2, "0")} s`;
  }
  return `${minutes} min ${String(seconds).padStart(2, "0")} s`;
}

export function formatClock(seconds) {
  if (!Number.isFinite(seconds)) return "0:00";
  const total = Math.max(0, Math.round(seconds));
  const minutes = Math.floor(total / 60);
  const rest = total % 60;
  return `${minutes}:${String(rest).padStart(2, "0")}`;
}

export function formatSize(bytes) {
  if (bytes === null || bytes === undefined) return "—";
  if (bytes >= 1073741824) return `${(bytes / 1073741824).toFixed(2)} Go`;
  if (bytes >= 1048576) return `${(bytes / 1048576).toFixed(1)} Mo`;
  return `${Math.max(1, Math.round(bytes / 1024))} Ko`;
}

export function formatDate(iso) {
  if (!iso) return "—";
  const date = new Date(iso);
  return date.toLocaleString("fr-FR", { dateStyle: "medium", timeStyle: "short" });
}

export function formatDb(value) {
  if (value === null || value === undefined || !Number.isFinite(value)) return "—";
  return `${value > 0 ? "+" : ""}${value.toFixed(1)} dBFS`;
}

// Libellés et classes des statuts d'épisode (texte toujours présent : la
// couleur ne porte jamais l'information seule).
export const STATUS_LABELS = {
  draft: "Brouillon",
  analyzing: "Analyse en cours",
  ready_to_check: "Prêt à vérifier",
  conflict_detected: "Conflit détecté",
  rendering: "Montage en cours",
  completed: "Terminé",
  failed: "Échec",
};

export const ROLE_LABELS = {
  voice_off: "Voix off",
  opening_jingle: "Générique d'ouverture",
  ending_jingle: "Générique de fin",
  song: "Chant",
  dedicated_bed: "Fond dédié",
};

export const CHECK_STATE_LABELS = {
  pass: "Valide",
  warning: "Avertissement",
  blocked: "Bloquant",
  not_checked: "Non vérifié",
};

export function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  const { dataset, style, ...rest } = props;
  Object.assign(node, rest);
  if (dataset) Object.assign(node.dataset, dataset);
  if (style) Object.assign(node.style, style);
  for (const child of children) {
    if (child === null || child === undefined) continue;
    node.append(child);
  }
  return node;
}

export function clear(node) {
  node.replaceChildren();
  return node;
}

export function statusBadge(status) {
  const span = el("span", { className: `badge badge-${status}` });
  span.dataset.state = "status";
  span.append(el("span", { className: "badge-dot", "aria-hidden": "true" }));
  span.append(STATUS_LABELS[status] ?? status);
  return span;
}

export function errorBox(message) {
  return el("div", { className: "notice notice-error", role: "alert" }, message);
}

export function infoBox(message) {
  return el("div", { className: "notice notice-info", role: "status" }, message);
}
