// Écran Export : récapitulatif du montage rendu, écoute avec vumètre,
// téléchargement réel du résultat final et journal des traitements.

import {
  getEpisode, getMontageStatus, getSettings, getTimeline, audioUrl, downloadUrl,
  audioAvailable,
} from "../api.js";
import {
  el, formatDuration, formatSize, formatDb,
  statusBadge, errorBox, infoBox,
} from "../format.js";
import { icon } from "../icons.js";
import { toast } from "../ui.js";
import { createLevelMeter } from "../audio/level-meter.js";
import { renderJournalPanel } from "../journal.js";
import { suggestFilename } from "./editor.js";

export async function renderExport(container, params = {}) {
  clearScreen(container);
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
    el("h2", {}, icon("download", { size: 20 }), `Export de « ${episode.title} »`),
    el("div", { className: "editor-meta" },
      statusBadge(episode.status),
      el("span", { className: "muted" }, `Profil : ${episode.profile_id}`),
    ),
  );
  container.append(card);

  const journal = renderJournalPanel(episode.id);
  container.append(journal);

  try {
    const [montage, settings, timeline] = await Promise.all([
      getMontageStatus(episode.id),
      getSettings(episode.id),
      getTimeline(episode.id).catch(() => null),
    ]);
    const render = montage.render;
    if (!montage.has_render) {
      card.append(infoBox(
        "Le montage final n'est pas encore généré : ouvrez l'éditeur et lancez la génération du montage.",
      ));
      if (timeline && timeline.has_blocking_conflicts) {
        card.append(errorBox("Des conflits bloquants ont été détectés : corrigez-les dans l'éditeur."));
      }
      card.append(el("a", { className: "btn btn-secondary", href: `#editeur/${episode.id}` },
        icon("timeline", { size: 16 }), "Ouvrir l'éditeur"));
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

    card.append(el("h3", {}, icon("headphones", { size: 18 }), "Écouter le résultat"));
    const player = el("audio", {
      controls: true,
      src: audioUrl.montage(episode.id),
      className: "export-player",
    });
    card.append(player);
    const meter = createLevelMeter(player, { label: "Vumètre du résultat en lecture" });
    card.append(meter);

    // Téléchargement réel : vérification de l'existence du fichier côté
    // serveur (HEAD) avant d'afficher le bouton, puis lien « attachment »
    // avec le nom de fichier souhaité. Aucune réponse d'erreur ne peut être
    // enregistrée par erreur comme un fichier audio.
    const filename = suggestFilename(episode.title, render.duration_ms);
    const available = await audioAvailable(audioUrl.montage(episode.id));
    const actions = el("div", { className: "export-actions" });
    if (available) {
      const download = el("a", {
        className: "btn btn-primary",
        href: downloadUrl.montage(episode.id, filename),
        download: filename,
      }, icon("download", { size: 16 }), "Télécharger le montage (WAV)");
      const listen = el("a", {
        className: "btn btn-secondary",
        href: audioUrl.montage(episode.id), target: "_blank", rel: "noopener",
      }, icon("open", { size: 16 }), "Ouvrir dans un onglet");
      actions.append(download, listen);
      card.append(actions,
        el("p", { className: "muted export-download-note" },
          `Le fichier enregistré s'appellera « ${filename} » (${formatSize(render.size_bytes)}).`));
    } else {
      card.append(errorBox(
        "Le fichier du rendu est introuvable sur le serveur : relancez la génération depuis l'éditeur.",
      ));
    }
  } catch (error) {
    card.append(errorBox(error.message));
    toast(error.message, { kind: "error" });
  }
}

function clearScreen(container) {
  container.querySelectorAll("[data-meter]").forEach((node) => node.meterApi?.destroy?.());
  container.querySelectorAll(".journal-panel").forEach((node) => node.journalApi?.dispose?.());
  container.replaceChildren();
}
