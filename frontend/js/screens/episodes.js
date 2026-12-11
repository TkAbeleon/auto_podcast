// Écran Épisodes : liste, filtres, assistant de création en 4 étapes,
// gestion (renommer, supprimer), voix off nettoyée (écoute + téléchargement)
// et accès à l'éditeur.

import {
  listEpisodes, createEpisode, deleteEpisode, renameEpisode,
  listMedia, importMedia, deleteMedia, setMediaOrder,
  startAnalysis, startSegmentation, waitForTask, getAnalysis, getEpisode,
  audioUrl, downloadUrl, audioAvailable,
} from "../api.js";
import {
  el, formatDate, formatDuration, formatSize, statusBadge,
  errorBox, infoBox, ROLE_LABELS,
} from "../format.js";
import { icon } from "../icons.js";
import { toast, confirmDialog, iconButton, setBusy } from "../ui.js";

export function renderEpisodes(container, params = {}) {
  clearScreen(container);
  const layout = el("div", { className: "episodes-layout" });
  const listPane = el("div", { className: "episodes-list-pane" });
  const wizardPane = el("div", { className: "episodes-wizard-pane" });
  layout.append(listPane, wizardPane);
  container.append(layout);

  renderListPane(listPane);
  renderWizard(wizardPane, params);
}

// ---------------------------------------------------------------------------
// Liste des épisodes
// ---------------------------------------------------------------------------

function renderListPane(pane) {
  const header = el("div", { className: "pane-header" },
    el("h2", {}, icon("podcasts", { size: 20 }), "Épisodes"),
    el("button", { className: "btn btn-primary", type: "button" },
      icon("plus", { size: 16 }), "Créer un épisode"),
  );
  const searchInput = el("input", {
    type: "search", placeholder: "Rechercher un épisode…", "aria-label": "Rechercher un épisode",
  });
  const filterProfile = el("select", { "aria-label": "Filtrer par profil" },
    el("option", { value: "" }, "Tous les profils"));
  const filterStatus = el("select", { "aria-label": "Filtrer par statut" },
    el("option", { value: "" }, "Tous les statuts"));
  const filters = el("div", { className: "filters" }, searchInput, filterProfile, filterStatus);
  const list = el("div", { className: "list episodes-list" });
  pane.append(header, filters, list);

  header.querySelector("button").addEventListener("click", () => {
    wizardPane.dataset.open = "create";
    wizardPane.scrollIntoView({ behavior: "smooth", block: "start" });
    wizardPane.dispatchEvent(new CustomEvent("wizard:open"));
  });

  let episodes = [];
  const applyFilters = () => {
    const query = searchInput.value.trim().toLowerCase();
    const profile = filterProfile.value;
    const status = filterStatus.value;
    const visible = episodes.filter((episode) =>
      (!query || episode.title.toLowerCase().includes(query))
      && (!profile || episode.profile_id === profile)
      && (!status || episode.status === status));
    drawRows(list, visible);
  };
  searchInput.addEventListener("input", applyFilters);
  filterProfile.addEventListener("change", applyFilters);
  filterStatus.addEventListener("change", applyFilters);

  refresh().catch((error) => list.replaceChildren(errorBox(`Chargement impossible : ${error.message}`)));

  async function refresh() {
    list.replaceChildren(el("p", { className: "muted" }, "Chargement…"));
    episodes = await listEpisodes();
    filterProfile.replaceChildren(el("option", { value: "" }, "Tous les profils"));
    for (const profile of new Set(episodes.map((e) => e.profile_id))) {
      filterProfile.append(el("option", { value: profile }, profile));
    }
    filterStatus.replaceChildren(el("option", { value: "" }, "Tous les statuts"));
    for (const status of new Set(episodes.map((e) => e.status))) {
      filterStatus.append(el("option", { value: status }, status));
    }
    applyFilters();
  }

  function drawRows(listNode, rows) {
    listNode.replaceChildren();
    if (rows.length === 0) {
      listNode.append(el("p", { className: "muted" }, "Aucun épisode ne correspond à ces critères."));
      return;
    }
    for (const episode of rows) {
      listNode.append(episodeRow(episode, refresh));
    }
  }
}

function episodeRow(episode, onChange) {
  const row = el("div", { className: "row row-horizontal" });
  const main = el("div", { className: "row-main" },
    el("strong", {}, icon("podcasts", { size: 14 }), episode.title),
    el("span", { className: "muted" },
      `Profil ${episode.profile_id} · modifié le ${formatDate(episode.updated_at)}`),
  );
  row.append(main, statusBadge(episode.status));

  const actions = el("div", { className: "row-actions" });
  actions.append(el("a", { className: "btn btn-secondary", href: `#editeur/${episode.id}` },
    icon("timeline", { size: 16 }), "Ouvrir"));
  actions.append(el("a", { className: "btn btn-secondary", href: `#export/${episode.id}` },
    icon("download", { size: 16 }), "Export"));

  const renameButton = iconButton("edit", null, { className: "btn btn-ghost btn-icon", tooltip: `Renommer ${episode.title}` });
  renameButton.addEventListener("click", async () => {
    const title = window.prompt("Nouveau titre de l'épisode :", episode.title);
    if (!title) return;
    try {
      await renameEpisode(episode.id, title);
      toast("Épisode renommé", { kind: "success" });
      await onChange();
    } catch (error) {
      toast(error.message, { kind: "error" });
    }
  });
  const deleteButton = iconButton("delete", null, { className: "btn btn-ghost btn-danger btn-icon", tooltip: `Supprimer ${episode.title}` });
  deleteButton.addEventListener("click", async () => {
    const confirmed = await confirmDialog({
      title: "Supprimer l'épisode",
      message: `Supprimer définitivement « ${episode.title} » et tous ses fichiers (sources, travail, rendus) ?`,
      confirmLabel: "Supprimer définitivement", danger: true,
    });
    if (!confirmed) return;
    try {
      await deleteEpisode(episode.id);
      toast("Épisode supprimé", { kind: "success" });
      await onChange();
    } catch (error) {
      toast(error.message, { kind: "error" });
    }
  });
  actions.append(renameButton, deleteButton);
  row.append(actions);
  return row;
}

// ---------------------------------------------------------------------------
// Assistant de création (4 étapes : informations, import, vérification, éditeur)
// ---------------------------------------------------------------------------

const IMPORT_SLOTS = [
  { role: "voice_off", label: "Voix off (source unique)", hint: "Un seul fichier : même narrateur, silences d'au moins 20 s entre interventions.", iconName: "mic" },
  { role: "opening_jingle", label: "Générique d'ouverture", hint: "Élément protégé, placé tel quel en début d'émission.", iconName: "wave" },
  { role: "ending_jingle", label: "Générique de fin", hint: "Élément protégé, placé tel quel en fin d'émission.", iconName: "wave" },
  { role: "dedicated_bed", label: "Fond dédié", hint: "Accompagne la première et la dernière voix ; marge de 5 s maximum.", iconName: "music" },
];

function renderWizard(pane, params) {
  const card = el("section", { className: "card wizard" });
  const title = el("h2", {}, icon("plus", { size: 20 }), "Nouvel épisode");
  card.append(title);
  pane.append(card);

  const state = { episode: null, media: [] };

  // Étape 1 — informations
  const step1 = el("div", { className: "wizard-step" });
  const profileSelect = el("select", { required: true, "aria-label": "Profil de podcast" });
  const titleInput = el("input", {
    required: true, maxLength: 120, placeholder: "Titre de l'épisode", "aria-label": "Titre de l'épisode",
  });
  const createMessage = el("p", { className: "muted", role: "status" });
  const createForm = el("form", { className: "form" },
    el("label", {}, "Titre de l'épisode", titleInput),
    el("label", {}, "Profil de podcast", profileSelect),
    el("button", { className: "btn btn-primary", type: "submit" },
      icon("plus", { size: 16 }), "Créer le brouillon"),
    createMessage,
  );
  step1.append(stepHeading(1, "Informations"), createForm);
  card.append(step1);

  // Étapes suivantes : affichées après création du brouillon.
  const step2 = el("div", { className: "wizard-step", hidden: true });
  const step3 = el("div", { className: "wizard-step", hidden: true });
  const step4 = el("div", { className: "wizard-step", hidden: true });
  card.append(step2, step3, step4);

  // Les écrans des étapes exposent leur rafraîchissement ; le wizard les
  // orchestre après la création du brouillon et après chaque modification.
  const refreshStep2 = buildStep2(step2, state);
  const refreshStep3 = buildStep3(step3, state);
  buildStep4(step4, state);

  async function refreshMedia() {
    if (!state.episode) return;
    state.media = await listMedia(state.episode.id);
    await refreshStep2();
    await refreshStep3();
  }

  createForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    createMessage.textContent = "";
    try {
      state.episode = await createEpisode(titleInput.value, profileSelect.value);
      titleInput.value = "";
      await refreshMedia();
      revealSteps();
      toast("Brouillon créé : importez vos médias", { kind: "success" });
      document.dispatchEvent(new CustomEvent("ap:episode-created", { detail: state.episode }));
    } catch (error) {
      createMessage.textContent = error.message;
      toast(error.message, { kind: "error" });
    }
  });

  (async () => {
    try {
      const profiles = await (await import("../api.js")).listProfiles();
      for (const profile of profiles) {
        profileSelect.append(el("option", { value: profile.id }, profile.name));
      }
    } catch (error) {
      createMessage.textContent = `Chargement des profils impossible : ${error.message}`;
    }
  })();

  function revealSteps() {
    step2.hidden = false;
    step3.hidden = false;
    step4.hidden = false;
    title.replaceChildren(
      icon("plus", { size: 20 }),
      document.createTextNode("Nouvel épisode"),
      el("span", { className: "wizard-episode-title muted" }, ` — ${state.episode.title}`),
    );
  }
}

function stepHeading(number, text) {
  return el("h3", {},
    el("span", { className: "step-number", "aria-hidden": "true" }, String(number)),
    text);
}

function buildStep2(step, state) {
  step.append(stepHeading(2, "Import des médias"));
  const message = el("p", { className: "muted", role: "status" });
  const slots = el("div", { className: "import-slots" });
  const songsBox = el("div", { className: "import-songs" });
  step.append(message, slots, el("h4", {}, "Chants (dans l'ordre éditorial)"), songsBox);

  for (const slot of IMPORT_SLOTS) {
    slots.append(importSlot(slot, state, refresh, message));
  }
  songsBox.append(songImporter(state, refresh, message), el("div", { className: "list songs-list" }));

  async function refresh() {
    if (!state.episode) return;
    state.media = await listMedia(state.episode.id);
    drawSlots();
    drawSongs();
  }

  function drawSlots() {
    for (const slotNode of slots.children) {
      const role = slotNode.dataset.role;
      const current = state.media.find((m) => m.role === role);
      const status = slotNode.querySelector(".slot-status");
      const button = slotNode.querySelector("button");
      const preview = slotNode.querySelector("audio");
      if (current) {
        status.textContent = `${current.original_filename} (${formatSize(current.size_bytes)})`;
        button.hidden = true;
        preview.src = `/api/v1/episodes/${state.episode.id}/audio/media/${current.id}`;
        preview.hidden = false;
      } else {
        status.textContent = "Aucun fichier importé.";
        button.hidden = false;
        preview.hidden = true;
      }
    }
  }

  function drawSongs() {
    const songs = state.media.filter((m) => m.role === "song")
      .sort((a, b) => (a.order_index ?? 0) - (b.order_index ?? 0));
    const list = songsBox.querySelector(".songs-list");
    list.replaceChildren();
    if (songs.length === 0) {
      list.append(el("p", { className: "muted" }, "Aucun chant importé : les espaces musicaux seront signalés à la génération."));
      return;
    }
    songs.forEach((song, index) => {
      const row = el("div", { className: "row row-horizontal" },
        el("div", { className: "row-main" },
          el("strong", {}, icon("music", { size: 14 }), `Chant ${index + 1}`),
          el("span", { className: "muted" }, `${song.original_filename} (${formatSize(song.size_bytes)})`),
        ),
      );
      const actions = el("div", { className: "row-actions" });
      const up = iconButton("arrowUp", null, { className: "btn btn-ghost btn-icon", tooltip: "Monter le chant" });
      const down = iconButton("arrowDown", null, { className: "btn btn-ghost btn-icon", tooltip: "Descendre le chant" });
      const remove = iconButton("delete", null, { className: "btn btn-ghost btn-danger btn-icon", tooltip: `Supprimer ${song.original_filename}` });
      up.disabled = index === 0;
      down.disabled = index === songs.length - 1;
      up.addEventListener("click", () => reorder(song, songs[index - 1], refresh, message));
      down.addEventListener("click", () => reorder(song, songs[index + 1], refresh, message));
      remove.addEventListener("click", async () => {
        const confirmed = await confirmDialog({
          title: "Supprimer le chant",
          message: `Supprimer « ${song.original_filename} » ?`,
          confirmLabel: "Supprimer", danger: true,
        });
        if (!confirmed) return;
        try {
          await deleteMedia(state.episode.id, song.id);
          await refresh();
        } catch (error) { message.textContent = error.message; }
      });
      actions.append(up, down, remove);
      row.append(actions);
      list.append(row);
    });
  }

  return refresh;
}

async function reorder(song, other, refresh, message) {
  try {
    await setMediaOrder(song.episode_id, song.id, other.order_index ?? 1);
    await refresh();
  } catch (error) {
    message.textContent = error.message;
  }
}

function importSlot(slot, state, refresh, message) {
  const picker = el("input", { type: "file", accept: ".wav,.flac,.mp3,.ogg", hidden: true });
  const button = el("button", { className: "btn btn-secondary", type: "button" },
    icon("upload", { size: 16 }), "Importer…");
  const status = el("span", { className: "slot-status muted" }, "Aucun fichier importé.");
  const preview = el("audio", { controls: true, hidden: true, className: "slot-preview" });
  const node = el("div", { className: "import-slot", dataset: { role: slot.role } },
    el("div", { className: "slot-head" },
      el("strong", { className: "slot-label" }, icon(slot.iconName, { size: 16 }), slot.label),
      status,
    ),
    el("p", { className: "muted slot-hint" }, slot.hint),
    el("div", { className: "slot-controls" }, button, preview),
    picker,
  );
  button.addEventListener("click", () => picker.click());
  picker.addEventListener("change", async () => {
    const file = picker.files[0];
    if (!file) return;
    message.textContent = "Import en cours…";
    try {
      await importMedia(state.episode.id, slot.role, file);
      message.textContent = "";
      toast(`${file.name} importé`, { kind: "success" });
      await refresh();
    } catch (error) {
      message.textContent = error.message;
      toast(error.message, { kind: "error" });
    }
    picker.value = "";
  });
  return node;
}

function songImporter(state, refresh, message) {
  const picker = el("input", { type: "file", accept: ".wav,.flac,.mp3,.ogg", multiple: true, hidden: true });
  const button = el("button", { className: "btn btn-secondary", type: "button" },
    icon("upload", { size: 16 }), "Importer des chants…");
  button.addEventListener("click", () => picker.click());
  picker.addEventListener("change", async () => {
    message.textContent = "Import des chants…";
    try {
      for (const file of picker.files) {
        await importMedia(state.episode.id, "song", file);
      }
      message.textContent = "";
      toast(`${picker.files.length} chant(s) importé(s)`, { kind: "success" });
      await refresh();
    } catch (error) {
      message.textContent = error.message;
      toast(error.message, { kind: "error" });
    }
    picker.value = "";
  });
  const wrapper = el("div", { className: "slot-controls" }, button);
  wrapper.append(picker);
  return wrapper;
}

function buildStep3(step, state) {
  step.append(stepHeading(3, "Vérification et analyse"));
  const message = el("p", { className: "muted", role: "status" });
  const recap = el("div", { className: "list" });
  const analyzeButton = el("button", { className: "btn btn-primary", type: "button" },
    icon("search", { size: 16 }), "Analyser les médias");
  const progressBar = el("div", { className: "progress", hidden: true },
    el("div", { className: "progress-bar" }));
  const progressLabel = el("p", { className: "muted" });
  const report = el("div", { className: "analysis-report" });
  step.append(message, recap, analyzeButton, progressBar, progressLabel, report);

  analyzeButton.addEventListener("click", async () => {
    if (!state.episode) return;
    setBusy(analyzeButton, "Analyse en cours…", true);
    progressBar.hidden = false;
    try {
      const task = await startAnalysis(state.episode.id);
      const finished = await waitForTask(task.id, (tick) => {
        progressBar.firstElementChild.style.width = `${Math.round(tick.progress * 100)}%`;
        progressLabel.textContent = tick.message ?? "Analyse en cours…";
      });
      if (finished.status === "failed") throw new Error(finished.error.message);
      message.textContent = "Analyse terminée.";
      toast("Analyse terminée", { kind: "success" });
      await showReport();
    } catch (error) {
      message.textContent = error.message;
      toast(error.message, { kind: "error" });
    } finally {
      setBusy(analyzeButton, "", false);
      progressBar.hidden = true;
    }
  });

  async function refresh() {
    if (!state.episode) return;
    recap.replaceChildren();
    for (const media of state.media) {
      recap.append(el("div", { className: "row" },
        el("strong", {}, media.original_filename),
        el("span", { className: "muted" },
          `${ROLE_LABELS[media.role] ?? media.role}${media.role === "song" && media.order_index ? ` n°${media.order_index}` : ""}`),
      ));
    }
    await showReport().catch(() => { report.replaceChildren(); });
    await refreshCleanedBox();
  }

  // Voix off nettoyée : résultat du découpage automatique par silences.
  const cleanedBox = el("div", { className: "import-slot" });
  step.append(cleanedBox);

  async function refreshCleanedBox() {
    cleanedBox.replaceChildren();
    const hasVoice = state.media.some((m) => m.role === "voice_off");
    if (!hasVoice) return;
    cleanedBox.append(
      el("strong", { className: "slot-label" }, icon("scissors", { size: 16 }), "Voix off nettoyée (découpage par silences)"),
      el("p", { className: "muted slot-hint" },
        "Interventions conservées dans l'ordre, marqueurs de 20 s retirés. Le résultat est disponible après segmentation ou génération du montage."),
    );
    const controls = el("div", { className: "slot-controls" });
    const segmentButton = el("button", { className: "btn btn-secondary", type: "button" },
      icon("scissors", { size: 16 }), "Segmenter maintenant");
    const listen = el("a", { className: "btn btn-secondary", href: "#", hidden: true },
      icon("headphones", { size: 16 }), "Écouter");
    const download = el("a", { className: "btn btn-primary", href: "#", hidden: true },
      icon("download", { size: 16 }), "Télécharger");
    controls.append(segmentButton, listen, download);
    cleanedBox.append(controls);

    segmentButton.addEventListener("click", async () => {
      setBusy(segmentButton, "Segmentation en cours…", true);
      try {
        const task = await startSegmentation(state.episode.id);
        const finished = await waitForTask(task.id, (tick) => {
          message.textContent = tick.message ?? "Segmentation en cours…";
        });
        if (finished.status === "failed") throw new Error(finished.error.message);
        message.textContent = "Segmentation terminée.";
        toast("Segmentation terminée", { kind: "success" });
        await refreshCleanedBox();
      } catch (error) {
        message.textContent = error.message;
        toast(error.message, { kind: "error" });
      } finally {
        setBusy(segmentButton, "", false);
      }
    });

    const available = await audioAvailable(audioUrl.voiceOffClean(state.episode.id));
    if (available) {
      listen.href = audioUrl.voiceOffClean(state.episode.id);
      listen.target = "_blank";
      listen.rel = "noopener";
      download.href = downloadUrl.voiceOffClean(state.episode.id, "voix_off_nettoyee.wav");
      download.setAttribute("download", "voix_off_nettoyee.wav");
      listen.hidden = false;
      download.hidden = false;
    } else {
      cleanedBox.append(el("p", { className: "muted slot-hint" },
        "Piste non générée pour le moment."));
    }
  }

  async function showReport() {
    const analysis = await getAnalysis(state.episode.id);
    report.replaceChildren();
    for (const item of analysis.items ?? []) {
      const line = el("div", { className: "row" },
        el("strong", {}, item.original_filename),
        el("span", { className: "muted" },
          `${ROLE_LABELS[item.role] ?? item.role} · ${item.duration_ms ? formatDuration(item.duration_ms) : "durée inconnue"}`
          + `${item.peak_dbfs !== null && item.peak_dbfs !== undefined ? ` · crête ${item.peak_dbfs} dBFS` : ""}`),
      );
      if (item.error) {
        line.append(el("span", { className: "badge badge-failed" }, "Illisible"),
          el("span", { className: "muted" }, item.message ?? "Fichier non décodable."));
      } else {
        line.append(el("span", { className: "badge badge-completed" }, "Lu"));
      }
      report.append(line);
    }
  }

  return refresh;
}

function buildStep4(step, state) {
  step.append(stepHeading(4, "Ouvrir l'éditeur"));
  const message = el("p", { className: "muted" },
    "Une fois les médias analysés, ouvrez l'éditeur : la génération du montage y est lancée.");
  const openLink = el("a", { className: "btn btn-primary" },
    icon("timeline", { size: 16 }), "Ouvrir l'éditeur");
  step.append(message, openLink);
  const sync = () => { openLink.href = state.episode ? `#editeur/${state.episode.id}` : "#editeur"; };
  sync();
  document.addEventListener("ap:episode-created", sync);
}

function clearScreen(container) {
  container.replaceChildren();
}
