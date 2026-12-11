// Écran Paramètres : informations honnêtes sur l'application et le moteur.
// Les réglages de montage par épisode vivent dans l'éditeur (conception,
// section 5.9 : les paramètres d'un profil restent dans sa configuration).

import { getHealth, getApiInfo } from "../api.js";
import { el, errorBox } from "../format.js";
import { icon } from "../icons.js";

export async function renderSettings(container) {
  clearScreen(container);
  const card = el("section", { className: "card" });
  card.append(el("h2", {}, icon("engine", { size: 20 }), "À propos de l'application"));
  container.append(card);

  try {
    const [health, info] = await Promise.all([getHealth(), getApiInfo()]);
    const table = el("dl", { className: "inspector-table" });
    for (const [label, value] of [
      ["Service", health.service],
      ["Version du backend", health.version],
      ["Version de l'API", info.api_version],
      ["Routes exposées", String(info.endpoints.length)],
      ["Interface", "Application Web HTML/CSS/JavaScript servie par le backend"],
      ["Stockage", "Fichiers locaux du backend (sources, travail, sorties) ; aucune donnée envoyée à un service externe"],
      ["Traitement audio", "DSP déterministe (SoundFile, NumPy, SciPy) — sans IA ni apprentissage automatique"],
      ["Téléchargements", "Fichiers servis en flux continu (mémoire constante), nom conservé, plages Range gérées pour la lecture"],
    ]) {
      table.append(el("div", { className: "inspector-row" }, el("dt", {}, label), el("dd", {}, value)));
    }
    card.append(table);
  } catch (error) {
    card.append(errorBox(`Moteur injoignable : ${error.message}`));
  }

  const note = el("section", { className: "card" });
  note.append(
    el("h2", {}, icon("tune", { size: 20 }), "Réglages de montage"),
    el("p", { className: "muted" },
      "Les réglages propres au profil (marges du fond dédié, ducking, seuil des silences-marqueurs, "
      + "fréquence et format de sortie) sont configurés par épisode, dans l'éditeur de montage. "
      + "Ils respectent les bornes définies par les règles du profil."),
  );
  container.append(note);
}

function clearScreen(container) {
  container.replaceChildren();
}
