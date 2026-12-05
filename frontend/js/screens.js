// Écrans de la navigation. Chaque écran est connecté aux contrats API réels
// (voir CLAUDE.md, sections 7 et 9) : aucun bouton fictif, aucune donnée
// d'exemple.

import { renderDashboard } from "./screens/dashboard.js";
import { renderEpisodes } from "./screens/episodes.js";
import { renderEditor } from "./screens/editor.js";
import { renderLibrary } from "./screens/library.js";
import { renderProfiles } from "./screens/profiles.js";
import { renderExport } from "./screens/export.js";
import { renderSettings } from "./screens/settings.js";

export const SCREENS = [
  { id: "tableau-de-bord", label: "Tableau de bord", subtitle: "Préparez, organisez et automatisez vos productions audio.", render: renderDashboard },
  { id: "episodes", label: "Épisodes", subtitle: "Liste des projets d'épisodes et création guidée.", render: renderEpisodes },
  { id: "bibliotheque", label: "Bibliothèque audio", subtitle: "Génériques, voix, chants et fonds dédiés.", render: renderLibrary },
  { id: "profils", label: "Profils de podcast", subtitle: "Profils et règles de montage.", render: renderProfiles },
  { id: "export", label: "Export", subtitle: "Résultat final : écoute et téléchargement.", render: renderExport, hidden: true },
  { id: "editeur", label: "Éditeur de montage", subtitle: "Timeline multipiste, validation et génération.", render: renderEditor, hidden: true },
  { id: "parametres", label: "Paramètres", subtitle: "Informations sur l'application et le moteur.", render: renderSettings },
];

export function findScreen(id) {
  return SCREENS.find((screen) => screen.id === id) ?? SCREENS[0];
}

export function renderScreen(container, screen, params) {
  return screen.render(container, params ?? {});
}
