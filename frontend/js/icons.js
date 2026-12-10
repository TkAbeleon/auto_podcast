// Bibliothèque d'icônes unique de l'application (SVG inline, trait 24×24).
//
// Une seule source d'icônes pour tout le produit : mêmes proportions, même
// épaisseur de trait, même alignement. Les icônes décoratives sont masquées
// aux lecteurs d'écran ; le libellé textuel du bouton reste la référence
// (une icône ne remplace jamais un libellé utile).

const PATHS = {
  dashboard: '<rect x="3.5" y="3.5" width="7.5" height="7.5" rx="1.5"/><rect x="13" y="3.5" width="7.5" height="7.5" rx="1.5"/><rect x="3.5" y="13" width="7.5" height="7.5" rx="1.5"/><rect x="13" y="13" width="7.5" height="7.5" rx="1.5"/>',
  podcasts: '<circle cx="12" cy="10.5" r="2.4"/><path d="M8.4 14.6a4.6 4.6 0 1 1 7.2 0"/><path d="M6 16.8a8 8 0 1 1 12 0"/><path d="M12 12.9l2.6 7.1h-5.2z" fill="currentColor" stroke="none"/>',
  library: '<path d="M4 4.5h3.2v15H4z"/><path d="M8.6 4.5h3.2v15H8.6z"/><path d="M14.4 5.4l3.1-.8 3.6 13.4-3.1.8z"/><path d="M15.7 9.6l2.6-.7" stroke-width="1.6"/>',
  tune: '<path d="M4 7h16"/><circle cx="9" cy="7" r="2.2" fill="var(--surface, #fff)"/><circle cx="9" cy="7" r="2.2"/><path d="M4 12h16"/><circle cx="15" cy="12" r="2.2" fill="var(--surface, #fff)"/><circle cx="15" cy="12" r="2.2"/><path d="M4 17h16"/><circle cx="7" cy="17" r="2.2" fill="var(--surface, #fff)"/><circle cx="7" cy="17" r="2.2"/>',
  settings: '<circle cx="12" cy="12" r="3.2"/><path d="M12 2.8v2.4M12 18.8v2.4M21.2 12h-2.4M5.2 12H2.8M18.5 5.5l-1.7 1.7M7.2 16.8l-1.7 1.7M18.5 18.5l-1.7-1.7M7.2 7.2L5.5 5.5"/>',
  timeline: '<path d="M3.5 6.5h17"/><circle cx="8" cy="6.5" r="2" fill="currentColor" stroke="none"/><path d="M3.5 12h17"/><circle cx="15" cy="12" r="2" fill="currentColor" stroke="none"/><path d="M3.5 17.5h17"/><circle cx="11" cy="17.5" r="2" fill="currentColor" stroke="none"/>',
  download: '<path d="M12 4v10.5"/><path d="M7.5 11l4.5 4.5 4.5-4.5"/><path d="M4.5 19.5h15"/>',
  upload: '<path d="M12 15.5V4.5"/><path d="M7.5 9l4.5-4.5 4.5 4.5"/><path d="M4.5 19.5h15"/>',
  play: '<path d="M8 5.6v12.8a.7.7 0 0 0 1.05.6l10-6.4a.7.7 0 0 0 0-1.2l-10-6.4A.7.7 0 0 0 8 5.6z" fill="currentColor" stroke="none"/>',
  pause: '<rect x="6.5" y="5" width="4" height="14" rx="1.2" fill="currentColor" stroke="none"/><rect x="13.5" y="5" width="4" height="14" rx="1.2" fill="currentColor" stroke="none"/>',
  delete: '<path d="M5 7h14"/><path d="M9.5 7V5.2a1.2 1.2 0 0 1 1.2-1.2h2.6a1.2 1.2 0 0 1 1.2 1.2V7"/><path d="M7 7l.8 12a1.6 1.6 0 0 0 1.6 1.5h5.2a1.6 1.6 0 0 0 1.6-1.5L17 7"/><path d="M10 10.5v6M14 10.5v6"/>',
  edit: '<path d="M4.5 19.5h4l10-10a2.1 2.1 0 0 0-3-3l-10 10z"/><path d="M14.5 6.5l3 3"/>',
  search: '<circle cx="10.8" cy="10.8" r="5.8"/><path d="M15.2 15.2l4.8 4.8"/>',
  close: '<path d="M6 6l12 12M18 6L6 18"/>',
  check: '<circle cx="12" cy="12" r="8.5"/><path d="M8.2 12.3l2.6 2.6 5-5.4"/>',
  warning: '<path d="M12 3.6L22 20H2z" stroke-linejoin="round"/><path d="M12 9.5v5"/><circle cx="12" cy="17" r="0.9" fill="currentColor" stroke="none"/>',
  error: '<circle cx="12" cy="12" r="8.5"/><path d="M12 7.6v5.4"/><circle cx="12" cy="16.4" r="0.9" fill="currentColor" stroke="none"/>',
  info: '<circle cx="12" cy="12" r="8.5"/><path d="M12 11v5.4"/><circle cx="12" cy="7.8" r="0.9" fill="currentColor" stroke="none"/>',
  lock: '<rect x="5.5" y="10.5" width="13" height="9" rx="2"/><path d="M8.5 10.5V8a3.5 3.5 0 0 1 7 0v2.5"/>',
  music: '<path d="M9 17.5V6.2l9-1.9v11.4"/><circle cx="6.6" cy="17.8" r="2.4"/><circle cx="15.6" cy="16" r="2.4"/>',
  mic: '<rect x="9" y="3.5" width="6" height="11" rx="3"/><path d="M5.5 11.5a6.5 6.5 0 0 0 13 0"/><path d="M12 18v3M9 21h6"/>',
  refresh: '<path d="M20 12a8 8 0 1 1-2.34-5.66"/><path d="M20 3.5V7h-3.5"/>',
  open: '<path d="M14 5h5v5"/><path d="M19 5l-8.5 8.5"/><path d="M19 14v4.5A1.5 1.5 0 0 1 17.5 20h-11A1.5 1.5 0 0 1 5 18.5v-11A1.5 1.5 0 0 1 6.5 6H11"/>',
  back: '<path d="M19 12H5"/><path d="M11 6l-6 6 6 6"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  arrowUp: '<path d="M12 19V5"/><path d="M6.5 10.5L12 5l5.5 5.5"/>',
  arrowDown: '<path d="M12 5v14"/><path d="M6.5 13.5L12 19l5.5-5.5"/>',
  journal: '<path d="M5 4.5h14a1.5 1.5 0 0 1 1.5 1.5v12a1.5 1.5 0 0 1-1.5 1.5H5A1.5 1.5 0 0 1 3.5 18V6A1.5 1.5 0 0 1 5 4.5z"/><path d="M7 9h10M7 12h10M7 15h6"/>',
  clock: '<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2.5"/>',
  storage: '<rect x="4" y="5" width="16" height="6" rx="1.6"/><rect x="4" y="13" width="16" height="6" rx="1.6"/><circle cx="7.6" cy="8" r="0.9" fill="currentColor" stroke="none"/><circle cx="7.6" cy="16" r="0.9" fill="currentColor" stroke="none"/>',
  engine: '<rect x="5" y="8" width="14" height="10" rx="2"/><circle cx="12" cy="13" r="2.6"/><path d="M9 8V5.5M15 8V5.5M5 12H2.8M21.2 12H19"/>',
  headphones: '<path d="M4.5 17v-4.5a7.5 7.5 0 0 1 15 0V17"/><rect x="3.5" y="14" width="4" height="6.5" rx="1.6"/><rect x="16.5" y="14" width="4" height="6.5" rx="1.6"/>',
  volume: '<path d="M4 9.5v5h3.5l4.5 4V5.5l-4.5 4z"/><path d="M15.5 9a4.4 4.4 0 0 1 0 6"/><path d="M17.8 6.6a8 8 0 0 1 0 10.8"/>',
  menu: '<path d="M4 7h16M4 12h16M4 17h16"/>',
  task: '<circle cx="12" cy="12" r="8.5"/><path d="M12 8v4.4l3 1.8"/>',
  wave: '<path d="M3.5 12h2l1.5-5 2 10 2-13 2 16 2-11 1.5 3h4"/>',
  scissors: '<circle cx="6.5" cy="7" r="2.5"/><circle cx="6.5" cy="17" r="2.5"/><path d="M8.7 8.6L19 19M8.7 15.4L19 5"/>',
};

export function icon(name, { size = 20, label = null } = {}) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("width", size);
  svg.setAttribute("height", size);
  svg.setAttribute("fill", "none");
  svg.setAttribute("stroke", "currentColor");
  svg.setAttribute("stroke-width", "1.8");
  svg.setAttribute("stroke-linecap", "round");
  svg.setAttribute("stroke-linejoin", "round");
  svg.classList.add("icon", `icon-${name}`);
  if (label) {
    svg.setAttribute("role", "img");
    svg.setAttribute("aria-label", label);
    const title = document.createElementNS("http://www.w3.org/2000/svg", "title");
    title.textContent = label;
    svg.append(title);
  } else {
    svg.setAttribute("aria-hidden", "true");
  }
  svg.innerHTML = PATHS[name] ?? PATHS.info;
  return svg;
}

// Icônes des niveaux de journal et des statuts (réutilisées partout).
export const LEVEL_ICONS = { info: "info", success: "check", warning: "warning", error: "error" };
