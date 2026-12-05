// Écran Tableau de bord : état du moteur, épisodes récents, actions rapides.

import { getHealth, listEpisodes } from "../api.js";
import { el, clear, formatDate, statusBadge, errorBox, infoBox } from "../format.js";

export async function renderDashboard(container) {
  clear(container);
  const actions = el("div", { className: "dashboard-actions" });
  actions.append(el("a", { className: "btn btn-primary", href: "#episodes" }, "Nouvel épisode"));
  container.append(actions);

  const healthCard = el("section", { className: "card dashboard-health", "aria-label": "État du moteur" });
  container.append(healthCard);
  loadHealth(healthCard);

  const episodesCard = el("section", { className: "card", "aria-label": "Épisodes récents" });
  episodesCard.append(el("h2", {}, "Épisodes récents"));
  const list = el("div", { className: "list" });
  episodesCard.append(list);
  container.append(episodesCard);
  loadEpisodes(list);
}

async function loadHealth(card) {
  card.replaceChildren(el("h2", {}, "État du moteur"));
  try {
    const health = await getHealth();
    card.append(
      el("p", { className: "engine-line" },
        el("span", { className: "badge badge-completed" }, "Connecté"),
        el("span", { className: "muted" }, `Backend ${health.service} — version ${health.version}`),
      ),
    );
  } catch (error) {
    card.append(
      el("p", { className: "engine-line" },
        el("span", { className: "badge badge-failed" }, "Injoignable"),
        el("span", { className: "muted" }, String(error.message)),
      ),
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
          el("strong", {}, episode.title),
          el("span", { className: "muted" },
            `Profil ${episode.profile_id} · modifié le ${formatDate(episode.updated_at)}`),
        ),
        statusBadge(episode.status),
        el("a", { className: "btn btn-secondary", href: `#editeur/${episode.id}` }, "Ouvrir"),
      ));
    }
  } catch (error) {
    list.replaceChildren(errorBox(`Chargement des épisodes impossible : ${error.message}`));
  }
}
