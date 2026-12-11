// Écran Tableau de bord : état du moteur, statistiques réelles, épisodes
// récents, actions rapides.

import { getHealth, listEpisodes } from "../api.js";
import { el, formatDate, statusBadge, errorBox, infoBox } from "../format.js";
import { icon } from "../icons.js";
import { toast } from "../ui.js";

export async function renderDashboard(container) {
  clearScreen(container);

  const actions = el("div", { className: "dashboard-actions" });
  actions.append(
    el("a", { className: "btn btn-primary", href: "#episodes" },
      icon("plus", { size: 16 }), "Nouvel épisode"),
    el("a", { className: "btn btn-secondary", href: "#bibliotheque" },
      icon("upload", { size: 16 }), "Importer des fichiers"),
    el("a", { className: "btn btn-secondary", href: "#profils" },
      icon("tune", { size: 16 }), "Voir les profils"),
  );
  container.append(actions);

  const statsRow = el("div", { className: "dashboard-stats" });
  statsRow.append(statCard("podcasts", "Épisodes", "…"));
  statsRow.append(statCard("check", "Terminés", "…"));
  statsRow.append(statCard("warning", "À corriger", "…"));
  statsRow.append(statCard("wave", "Rendus prêts", "…"));
  container.append(statsRow);
  loadStats(statsRow);

  const healthCard = el("section", { className: "card dashboard-health", "aria-label": "État du moteur" });
  container.append(healthCard);
  loadHealth(healthCard);

  const episodesCard = el("section", { className: "card", "aria-label": "Épisodes récents" });
  episodesCard.append(el("h2", {}, icon("clock", { size: 20 }), "Épisodes récents"));
  const list = el("div", { className: "list" });
  episodesCard.append(list);
  container.append(episodesCard);
  loadEpisodes(list);
}

function statCard(iconName, label, value) {
  const card = el("div", { className: "stat-card" });
  card.append(
    el("span", { className: "stat-label" },
      el("span", { className: "stat-icon" }, icon(iconName, { size: 16 })), label),
    el("span", { className: "stat-value", dataset: { role: "value" } }, value),
  );
  return card;
}

async function loadStats(row) {
  try {
    const episodes = await listEpisodes();
    const completed = episodes.filter((e) => e.status === "completed").length;
    const conflicts = episodes.filter((e) => e.status === "conflict_detected" || e.status === "failed").length;
    const rendered = episodes.filter((e) => e.status === "completed" || e.status === "ready_to_check").length;
    const values = row.querySelectorAll('[data-role="value"]');
    values[0].textContent = String(episodes.length);
    values[1].textContent = String(completed);
    values[2].textContent = String(conflicts);
    values[3].textContent = String(rendered);
  } catch {
    for (const value of row.querySelectorAll('[data-role="value"]')) value.textContent = "—";
  }
}

async function loadHealth(card) {
  card.replaceChildren(el("h2", {}, icon("engine", { size: 20 }), "État du moteur"));
  try {
    const health = await getHealth();
    card.append(
      el("p", { className: "engine-line" },
        el("span", { className: "badge badge-completed" }, icon("check", { size: 13 }), "Connecté"),
        el("span", { className: "muted" }, `Backend ${health.service} — version ${health.version}`),
      ),
      el("p", { className: "muted" },
        "Traitement audio déterministe (DSP) : segmentation des silences, planification de la timeline "
        + "et mixage par blocs exécutés localement, sans service externe."),
    );
  } catch (error) {
    card.append(
      el("p", { className: "engine-line" },
        el("span", { className: "badge badge-failed" }, icon("error", { size: 13 }), "Injoignable"),
        el("span", { className: "muted" }, String(error.message)),
      ),
      el("p", { className: "muted" },
        "Démarrez le backend (./start.sh) puis rechargez la page."),
    );
  }
}

async function loadEpisodes(list) {
  list.append(el("p", { className: "muted" }, "Chargement…"));
  try {
    const episodes = await listEpisodes();
    list.replaceChildren();
    if (episodes.length === 0) {
      list.append(infoBox("Aucun épisode pour le moment : créez votre premier épisode pour préparer voix, chants et génériques."));
      return;
    }
    for (const episode of episodes.slice(0, 8)) {
      list.append(el("div", { className: "row row-horizontal" },
        el("div", { className: "row-main" },
          el("strong", {}, icon("podcasts", { size: 14 }), episode.title),
          el("span", { className: "muted" },
            `Profil ${episode.profile_id} · modifié le ${formatDate(episode.updated_at)}`),
        ),
        statusBadge(episode.status),
        el("a", { className: "btn btn-secondary", href: `#editeur/${episode.id}` },
          icon("timeline", { size: 16 }), "Ouvrir"),
      ));
    }
  } catch (error) {
    list.replaceChildren(errorBox(`Chargement des épisodes impossible : ${error.message}`));
    toast(error.message, { kind: "error" });
  }
}

function clearScreen(container) {
  container.replaceChildren();
}
