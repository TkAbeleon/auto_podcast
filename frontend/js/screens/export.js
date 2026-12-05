// Écran Export : récapitulatif du montage rendu, écoute et téléchargement.

import { getEpisode, getMontageStatus, getSettings, getTimeline, audioUrl } from "../api.js";
import {
  el, clear, formatDuration, formatSize, formatDb, formatDate,
  statusBadge, errorBox, infoBox,
} from "../format.js";

export async function renderExport(container, params = {}) {
  clear(container);
  if (!params.episodeId) {
    container.append(errorBox("Aucun épisode sélectionné : choisissez un épisode dans la liste."));
    return;
  }
  let episode;
  try {
    [episode] = await Promise.all([getEpisode(params.episodeId)]);
  } catch (error) {
    container.append(errorBox(`Épisode indisponible : ${error.message}`));
    return;
  }

  const card = el("section", { className: "card export-card" });
  card.append(
    el("h2", {}, `Export de « ${episode.title} »`),
    el("div", { className: "editor-meta" },
      statusBadge(episode.status),
      el("span", { className: "muted" }, `Profil : ${episode.profile_id}`),
    ),
  );
  container.append(card);

  try {
    const [montage, settings, timeline] = await Promise.all([
      getMontageStatus(episode.id),
      getSettings(episode.id),
      getTimeline(episode.id).catch(() => null),
    ]);
    const render = montage.render;
    if (Array.isArray(render?.outputs)) {
      card.append(el("h3", {}, `${render.outputs.length} podcast(s) généré(s)`));
      for (const output of render.outputs) {
        const row = el("div", { className: "row row-horizontal" },
          el("div", { className: "row-main" },
            el("strong", {}, output.filename),
            el("span", { className: "muted" }, `${formatDuration(output.duration_ms)} · ${formatSize(output.size_bytes)}`),
          ),
          el("a", {
            className: "btn btn-primary",
            href: audioUrl.generatedOutput(episode.id, output.filename),
            download: output.filename,
          }, "Télécharger"),
        );
        card.append(row);
      }
      return;
    }
    if (!montage.has_render) {
      card.append(infoBox(
        "Le montage final n'est pas encore généré : ouvrez l'éditeur et lancez la génération du montage.",
      ));
      if (timeline && timeline.has_blocking_conflicts) {
        card.append(errorBox("Des conflits bloquants ont été détectés : corrigez-les dans l'éditeur."));
      }
      card.append(el("a", { className: "btn btn-secondary", href: `#editeur/${episode.id}` }, "Ouvrir l'éditeur"));
      return;
    }

    const table = el("dl", { className: "inspector-table" });
    for (const [label, value] of [
      ["Durée finale", formatDuration(render.duration_ms)],
      ["Crête", formatDb(render.peak_dbfs)],
      ["Fréquence d'échantillonnage", `${render.sample_rate} Hz`],
      ["Canaux", render.channels === 2 ? "Stéréo" : `${render.channels}`],
      ["Taille du fichier", formatSize(render.size_bytes)],
      ["Format", settings.output_format === "wav_float" ? "WAV float 32 bits"
        : settings.output_format === "wav_24" ? "WAV 24 bits" : "WAV 16 bits"],
      ["Segments de timeline", timeline ? String(timeline.segments.length) : "—"],
    ]) {
      table.append(el("div", { className: "inspector-row" }, el("dt", {}, label), el("dd", {}, value)));
    }
    card.append(table);

    const player = el("audio", {
      controls: true,
      src: audioUrl.montage(episode.id),
      className: "export-player",
    });
    card.append(el("h3", {}, "Écouter le résultat"), player);
    const download = el("a", {
      className: "btn btn-primary",
      href: audioUrl.montage(episode.id),
      download: `${episode.title.replace(/[^\w-]+/g, "_")}.wav`,
    }, "Télécharger le montage (WAV)");
    card.append(download);
  } catch (error) {
    card.append(errorBox(error.message));
  }
}
