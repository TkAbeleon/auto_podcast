import { getHealth } from "./api.js";
import { SCREENS, findScreen, renderScreen } from "./screens.js";
import { icon } from "./icons.js";

const nav = document.getElementById("nav");
const screenEl = document.getElementById("screen");
const titleEl = document.getElementById("screen-title");
const subtitleEl = document.getElementById("screen-subtitle");
const sidebar = document.getElementById("sidebar");
const navToggle = document.getElementById("nav-toggle");

const NAV_ICONS = {
  "tableau-de-bord": "dashboard",
  episodes: "podcasts",
  bibliotheque: "library",
  profils: "tune",
  export: "download",
  editeur: "timeline",
  parametres: "settings",
};

function buildNav() {
  for (const screen of SCREENS) {
    if (screen.hidden) continue; // écrans accessibles depuis les autres vues
    const link = document.createElement("a");
    link.href = `#${screen.id}`;
    link.dataset.screen = screen.id;
    link.append(icon(NAV_ICONS[screen.id] ?? "task", { size: 18 }));
    link.append(document.createTextNode(screen.label));
    nav.append(link);
  }
}

// Mobile : la navigation se replie derrière le bouton hamburger.
navToggle.addEventListener("click", () => {
  const closed = sidebar.classList.toggle("nav-closed");
  navToggle.setAttribute("aria-expanded", String(!closed));
});
nav.addEventListener("click", (event) => {
  if (event.target.closest("a") && window.innerWidth <= 1023) {
    sidebar.classList.add("nav-closed");
    navToggle.setAttribute("aria-expanded", "false");
  }
});

function route() {
  // Libère les ressources des écrans précédents (contextes audio du
  // vumètre, minuteries du journal) avant de rendre la nouvelle vue.
  screenEl.querySelectorAll("[data-meter]").forEach((node) => node.meterApi?.destroy?.());
  screenEl.querySelectorAll(".journal-panel").forEach((node) => node.journalApi?.dispose?.());
  const rawHash = location.hash.slice(1) || SCREENS[0].id;
  const [id, ...rest] = rawHash.split("/");
  const screen = findScreen(id);
  const params = rest.length ? { episodeId: decodeURIComponent(rest[0]) } : {};
  for (const link of nav.children) {
    const isActive = link.dataset.screen === id
      || (id === "editeur" && link.dataset.screen === "episodes")
      || (id === "export" && link.dataset.screen === "episodes");
    if (isActive) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  titleEl.textContent = screen.label + (params.episodeId ? " — épisode en cours" : "");
  subtitleEl.textContent = screen.subtitle;
  document.title = `${screen.label} — Auto Podcast`;
  renderScreen(screenEl, screen, params);
  screenEl.focus({ preventScroll: true });
  if (window.innerWidth <= 1023) {
    sidebar.classList.add("nav-closed");
    navToggle.setAttribute("aria-expanded", "false");
  }
}

async function checkEngine() {
  const dot = document.getElementById("engine-dot");
  const label = document.getElementById("engine-label");
  const version = document.getElementById("engine-version");
  try {
    const health = await getHealth();
    dot.className = "dot dot-ok";
    label.textContent = "Moteur connecté";
    version.textContent = `v${health.version}`;
  } catch {
    dot.className = "dot dot-error";
    label.textContent = "Moteur injoignable";
    version.textContent = "";
  }
}

buildNav();
window.addEventListener("hashchange", route);
route();
checkEngine();
setInterval(checkEngine, 15000);
