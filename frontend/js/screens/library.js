// Écran Bibliothèque audio : médias d'un épisode, filtres par rôle, aperçu
// audio et métadonnées mesurées par l'analyse.

import { listEpisodes, listMedia, getAnalysis, audioUrl, deleteMedia } from "../api.js";
import {
  el, clear, formatDate, formatDuration, formatSize, formatDb,
  ROLE_LABELS, errorBox, infoBox,
} from "../format.js";

export async function renderLibrary(container) {
  clear(container);
  let episodes;
  try {
    episodes = await listEpisodes();
  } catch (error) {
    container.append(errorBox(`Chargement impossible : ${error.message}`));
    return;
  }

  const card = el("section", { className: "card library-card" });
  card.append(el("h2", {}, "Médias de l'épisode"));
  if (episodes.length === 0) {
    card.append(infoBox("Aucun épisode : les médias importés apparaîtront ici."));
    container.append(card);
    return;
  }

  const selector = el("select", { "aria-label": "Épisode" });
  for (const episode of episodes) {
    selector.append(el("option", { value: episode.id }, episode.title));
  }
  const roleFilter = el("select", { "aria-label": "Filtrer par rôle" });
  roleFilter.append(el("option", { value: "" }, "Tous les rôles"));
  for (const [role, label] of Object.entries(ROLE_LABELS)) {
    roleFilter.append(el("option", { value: role }, label));
  }
  const message = el("p", { className: "muted", role: "status" });
  const list = el("div", { className: "list library-list" });
  card.append(
    el("div", { className: "filters" }, selector, roleFilter),
    message, list,
  );
  container.append(card);

  selector.addEventListener("change", () => load());
  roleFilter.addEventListener("change", () => draw());
  load();

  async function load() {
    const episodeId = selector.value;
    message.textContent = "";
    list.replaceChildren(el("p", { className: "muted" }, "Chargement…"));
    try {
      const [media, analysis] = await Promise.all([
        listMedia(episodeId),
        getAnalysis(episodeId).catch(() => null),
      ]);
      state.media = media;
      state.analysis = new Map((analysis?.items ?? []).map((item) => [item.media_id, item]));
      draw();
    } catch (error) {
      list.replaceChildren(errorBox(error.message));
    }
  }

  const state = { media: [], analysis: new Map() };

  function draw() {
    const role = roleFilter.value;
    const items = state.media.filter((item) => !role || item.role === role);
    list.replaceChildren();
    if (items.length === 0) {
      list.append(infoBox("Aucun média pour ce rôle."));
      return;
    }
    for (const item of items) {
      const analysis = state.analysis.get(item.id);
      const row = el("div", { className: "row library-row" });
      const head = el("div", { className: "row-main" },
        el("strong", {}, item.original_filename),
        el("span", { className: "muted" },
          `${ROLE_LABELS[item.role] ?? item.role}${item.role === "song" && item.order_index ? ` n°${item.order_index}` : ""}`
          + ` · ${item.format.toUpperCase()} · ${formatSize(item.size_bytes)} · ajouté le ${formatDate(item.created_at)}`),
      );
      if (analysis && !analysis.error) {
        head.append(el("span", { className: "muted" },
          `Analyse : ${formatDuration(analysis.duration_ms)} · ${analysis.sample_rate} Hz`
          + ` · ${analysis.channels} canal(aux) · crête ${formatDb(analysis.peak_dbfs)}`));
      } else if (analysis?.error) {
        head.append(el("span", { className: "badge badge-failed" }, "Illisible"));
      } else {
        head.append(el("span", { className: "muted" }, "Non analysé : lancez l'analyse depuis l'assistant."));
      }
      row.append(head);
      const controls = el("div", { className: "row-actions" });
      const player = el("audio", { controls: true, preload: "none", src: audioUrl.media(item.episode_id, item.id) });
      controls.append(player);
      const remove = el("button", { className: "btn btn-ghost btn-danger", type: "button" }, "Supprimer");
      remove.addEventListener("click", async () => {
        if (!window.confirm(`Supprimer « ${item.original_filename} » de cet épisode ?`)) return;
        try {
          await deleteMedia(item.episode_id, item.id);
          await load();
        } catch (error) {
          message.textContent = error.message;
        }
      });
      controls.append(remove);
      row.append(controls);
      list.append(row);
    }
  }
}
