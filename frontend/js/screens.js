import { renderEpisodes } from "./episodes.js";

// Écrans de la navigation. Aucune donnée fictive : tant qu'un contrat API n'existe pas,
// l'écran l'indique honnêtement (voir CLAUDE.md, sections 7 et 9).
export const SCREENS = [
  { id: "tableau-de-bord", label: "Tableau de bord", subtitle: "Préparez, organisez et automatisez vos productions audio." },
  { id: "episodes", label: "Épisodes", subtitle: "Liste des projets d'épisodes." },
  { id: "bibliotheque", label: "Bibliothèque audio", subtitle: "Génériques, voix, chants et fonds dédiés." },
  { id: "profils", label: "Profils de podcast", subtitle: "Profils et règles de montage." },
  { id: "parametres", label: "Paramètres", subtitle: "Préférences de l'application." },
];

export function renderScreen(container, screen) {
  if (screen.id === "episodes") {
    renderEpisodes(container);
    return;
  }
  container.replaceChildren();
  const card = document.createElement("div");
  card.className = "card";
  const title = document.createElement("h2");
  title.textContent = screen.label;
  const text = document.createElement("p");
  text.textContent = "Cet écran sera connecté au backend lorsque son contrat API aura été défini.";
  card.append(title, text);
  container.append(card);
}
