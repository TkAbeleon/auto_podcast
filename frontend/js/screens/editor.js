// Écran Éditeur de montage : timeline multipiste, barre de lecture avec
// vumètre temps réel, téléchargement du résultat final, voix off nettoyée
// (découpage par silences), panneau d'inspection, validation, réglages,
// médias et journal des traitements.

import {
  getEpisode, getProfile, getTimeline, getSettings, putSettings, startMontage,
  getMontageStatus, listEpisodeTasks, waitForTask, audioUrl, downloadUrl,
  audioAvailable, startSegmentation, listMedia, importMedia, deleteMedia,
} from "../api.js";
import {
  el, formatDuration, formatClock, formatSize, formatDb,
  statusBadge, CHECK_STATE_LABELS, errorBox, infoBox, ROLE_LABELS,
} from "../format.js";
import { icon } from "../icons.js";
import { toast, confirmDialog, iconButton, setBusy } from "../ui.js";
import { createLevelMeter } from "../audio/level-meter.js";
import { TimelineView, timelineLegend } from "../timeline.js";
import { renderJournalPanel } from "../journal.js";

export async function renderEditor(container, params = {}) {
  clearScreen(container);
  if (!params.episodeId) {
    container.append(errorBox("Aucun épisode sélectionné : ouvrez un épisode depuis la liste."));
    return;
  }

  let episode;
  try {
    episode = await getEpisode(params.episodeId);
  } catch (error) {
    container.append(errorBox(`Épisode indisponible : ${error.message}`));
    return;
  }

  const state = {
    episode,
    timeline: null,
    settings: null,
    audio: null,
    renderInfo: null,
    selected: null,
    media: [],
  };

  // --- En-tête -------------------------------------------------------------
  const header = el("header", { className: "editor-header" });
  const titleBlock = el("div", { className: "editor-title" });
  header.append(titleBlock);
  const actions = el("div", { className: "editor-actions" });
  const generateButton = el("button", { className: "btn btn-primary", type: "button" },
    icon("wave", { size: 16 }), "Générer le montage");
  const settingsToggle = el("button", { className: "btn btn-secondary", type: "button" },
    icon("tune", { size: 16 }), "Réglages de montage");
  actions.append(generateButton, settingsToggle);
  header.append(actions);
  container.append(header);

  const progressZone = el("div", { className: "task-progress", hidden: true },
    el("div", { className: "progress" }, el("div", { className: "progress-bar" })),
    el("span", { className: "task-progress-label muted" }),
  );
  container.append(progressZone);

  // --- Grille : timeline + panneau latéral ---------------------------------
  const grid = el("div", { className: "editor-grid" });
  const mainPane = el("div", { className: "editor-main" });
  const sidePane = el("div", { className: "editor-side" });
  grid.append(mainPane, sidePane);
  container.append(grid);

  const timelineCard = el("section", { className: "card editor-timeline" });
  const playBar = el("div", { className: "play-bar" });
  const downloadCard = el("section", { className: "card export-card" });
  const cleanedCard = el("section", { className: "card" });
  const validationCard = el("section", { className: "card editor-validation" });
  const journalPanel = renderJournalPanel(state.episode.id);
  mainPane.append(timelineCard, playBar, downloadCard, cleanedCard, validationCard, journalPanel);

  const inspectorCard = el("section", { className: "card editor-inspector" });
  const settingsCard = el("section", { className: "card editor-settings", hidden: true });
  const mediaCard = el("section", { className: "card editor-media" });
  sidePane.append(mediaCard, inspectorCard, settingsCard);

  drawHeader();
  drawTimelineCard();
  drawPlayBar();
  drawDownloadCard();
  drawCleanedCard();
  drawValidation();
  drawInspector();
  buildSettingsForm();
  buildMediaPanel();

  generateButton.addEventListener("click", () => runMontage());
  settingsToggle.addEventListener("click", () => {
    settingsCard.hidden = !settingsCard.hidden;
  });

  refreshData().catch(showError);
  startTaskWatcher();

  // ------------------------------------------------------------------------
  function showError(error) {
    toast(error.message, { kind: "error" });
  }

  function buildMediaPanel() {
    mediaCard.append(
      el("div", { className: "editor-media-head" },
        el("h2", {}, icon("library", { size: 18 }), "Médias de l'épisode"),
        el("a", { className: "btn btn-ghost", href: `#bibliotheque/${state.episode.id}` },
          icon("open", { size: 16 }), "Bibliothèque"),
      ),
    );

    const importForm = el("form", { className: "form editor-media-import" });
    const roleSelect = el("select", { "aria-label": "Rôle du média importé" });
    for (const [role, label] of Object.entries(ROLE_LABELS)) {
      roleSelect.append(el("option", { value: role }, label));
    }
    const fileInput = el("input", {
      type: "file", accept: ".wav,.flac,.mp3,.ogg", multiple: true,
      "aria-label": "Fichiers audio à importer",
    });
    const message = el("p", { className: "muted", role: "status" });
    state.mediaMessage = message;
    importForm.append(
      el("label", {}, "Rôle", roleSelect),
      el("label", {}, "Fichiers (WAV, FLAC, MP3, OGG — 5 Go max)", fileInput),
      el("button", { className: "btn btn-secondary", type: "submit" },
        icon("upload", { size: 16 }), "Importer dans l'épisode"),
      message,
    );
    mediaCard.append(importForm);
    state.mediaList = el("div", { className: "list editor-media-list" });
    mediaCard.append(state.mediaList);

    importForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      const files = [...fileInput.files];
      if (files.length === 0) {
        message.textContent = "Choisissez au moins un fichier audio.";
        return;
      }
      const role = roleSelect.value;
      message.textContent = "Import en cours…";
      let imported = 0;
      for (const file of files) {
        try {
          await importMedia(state.episode.id, role, file);
          imported += 1;
        } catch (error) {
          message.textContent = `${file.name} : ${error.message}`;
          toast(`${file.name} : import refusé`, { kind: "error" });
          break;
        }
      }
      if (imported > 0) {
        message.textContent = `${imported} fichier(s) importé(s) : analyse et timeline invalidées.`;
        toast(`${imported} fichier(s) importé(s)`, { kind: "success" });
        fileInput.value = "";
        await refreshData().catch(showError);
      } else {
        message.textContent = "Aucun fichier importé.";
      }
    });

    drawMediaList();
  }

  function drawMediaList() {
    const list = state.mediaList;
    list.replaceChildren();
    if (state.media.length === 0) {
      list.append(el("p", { className: "muted" },
        "Aucun média : importez la voix off, les génériques et les chants."));
      return;
    }
    const sorted = [...state.media].sort((a, b) =>
      (a.role === b.role ? (a.order_index ?? 0) - (b.order_index ?? 0) : a.role.localeCompare(b.role)));
    for (const item of sorted) {
      const roleLabel = ROLE_LABELS[item.role] ?? item.role;
      const row = el("div", { className: "row editor-media-row" },
        el("div", { className: "row-main" },
          el("strong", {},
            icon(item.role === "voice_off" ? "mic" : item.role === "song" ? "music" : "wave", { size: 14 }),
            `${roleLabel}${item.role === "song" && item.order_index ? ` n°${item.order_index}` : ""}`),
          el("span", { className: "muted" },
            `${item.original_filename} · ${formatSize(item.size_bytes)}`),
        ),
      );
      const actions = el("div", { className: "row-actions" });
      actions.append(el("audio", {
        controls: true, preload: "none", className: "editor-media-player",
        src: audioUrl.media(item.episode_id, item.id),
      }));
      const remove = iconButton("delete", null, {
        className: "btn btn-ghost btn-danger btn-icon",
        tooltip: `Supprimer ${item.original_filename}`,
      });
      remove.addEventListener("click", async () => {
        const confirmed = await confirmDialog({
          title: "Supprimer le média",
          message: `Supprimer « ${item.original_filename} » ? L'analyse et la timeline seront invalidées.`,
          confirmLabel: "Supprimer", danger: true,
        });
        if (!confirmed) return;
        try {
          await deleteMedia(item.episode_id, item.id);
          state.mediaMessage.textContent = "Média supprimé : analyse et timeline invalidées.";
          toast("Média supprimé", { kind: "success" });
          await refreshData().catch(showError);
        } catch (error) {
          showError(error);
        }
      });
      actions.append(remove);
      row.append(actions);
      list.append(row);
    }
  }

  function drawHeader() {
    titleBlock.replaceChildren(
      el("h2", {}, state.episode.title),
      el("div", { className: "editor-meta" },
        statusBadge(state.episode.status),
        el("span", { className: "muted" }, `Profil : ${state.episode.profile_id}`),
        el("span", { className: "muted", dataset: { role: "duration" } }),
      ),
    );
  }

  function setComputedDuration() {
    const slot = titleBlock.querySelector('[data-role="duration"]');
    if (state.timeline && !state.timeline.has_blocking_conflicts) {
      slot.textContent = `Durée calculée : ${formatDuration(state.timeline.total_duration_ms)}`;
    } else if (state.timeline) {
      slot.textContent = "Durée calculée : conflits à corriger";
    } else {
      slot.textContent = "Durée calculée : non générée";
    }
  }

  function drawTimelineCard() {
    timelineCard.append(
      el("div", { className: "timeline-toolbar" },
        el("label", { className: "muted" }, "Zoom",
          el("input", { type: "range", min: 3, max: 120, value: 12, "aria-label": "Zoom de la timeline" })),
        timelineLegend(),
      ),
    );
    const viewport = el("div", { className: "timeline-viewport" });
    timelineCard.append(viewport);
    state.timelineView = new TimelineView(viewport, {
      onSegmentClick: (segment) => {
        state.selected = segment;
        drawInspector();
        state.timelineView.setSelected(segment.label);
      },
      onSeek: (seconds) => {
        if (state.audio) state.audio.currentTime = seconds;
        updatePlayhead(seconds);
      },
    });
    const zoomInput = timelineCard.querySelector('input[type="range"]');
    zoomInput.addEventListener("input", () => {
      state.timelineView.setZoom(Number(zoomInput.value));
      if (state.audio) updatePlayhead(state.audio.currentTime);
    });
  }

  function drawPlayBar() {
    state.audio = new Audio();
    state.audio.preload = "metadata";
    state.audio.addEventListener("timeupdate", () => updatePlayhead(state.audio.currentTime));
    state.audio.addEventListener("play", () => setPlayState(true));
    state.audio.addEventListener("pause", () => setPlayState(false));
    state.audio.addEventListener("ended", () => setPlayState(false));

    const playButton = el("button", { className: "btn btn-secondary", type: "button", disabled: true, title: "Lecture / pause" });
    const setIcon = (playing) => {
      playButton.replaceChildren(icon(playing ? "pause" : "play", { size: 16 }), playing ? "Pause" : "Lecture");
    };
    setIcon(false);
    const position = el("span", { className: "mono muted" }, "0:00");
    const total = el("span", { className: "mono muted" }, "/ —");
    const notice = el("span", { className: "muted" }, "Le rendu sera disponible après la génération du montage.");
    playButton.addEventListener("click", () => {
      if (state.audio.paused) state.audio.play();
      else state.audio.pause();
    });
    state.audio.addEventListener("loadedmetadata", () => {
      total.textContent = `/ ${formatClock(state.audio.duration)}`;
      playButton.disabled = false;
    });
    playBar.append(playButton, position, total, notice);
    state.playRefs = { playButton, position, notice, setIcon };

    // Vumètre temps réel : mesure le flux réellement lu (Web Audio API).
    const meter = createLevelMeter(state.audio, { label: "Vumètre du montage en lecture" });
    playBar.append(meter);
  }

  function setPlayState(playing) {
    state.playRefs.setIcon(playing);
  }

  function updatePlayhead(seconds) {
    state.playRefs.position.textContent = formatClock(seconds);
    state.timelineView?.setPlayheadSeconds(seconds);
  }

  // --- Téléchargement du montage final (anomalie 01:30 corrigée) -----------
  function drawDownloadCard() {
    downloadCard.replaceChildren();
    downloadCard.append(
      el("h2", {}, icon("download", { size: 20 }), "Résultat final"),
      el("p", { className: "muted" },
        "Les fichiers sont servis en flux continu par le moteur : le téléchargement fonctionne pour les rendus longs."),
    );
    const body = el("div", { className: "export-actions" });
    const download = el("a", { className: "btn btn-primary", href: "#", hidden: true },
      icon("download", { size: 16 }), "Télécharger le montage (WAV)");
    const listen = el("a", { className: "btn btn-secondary", href: "#", hidden: true },
      icon("headphones", { size: 16 }), "Ouvrir dans un onglet");
    const outputsList = el("div", { className: "list" });
    const unavailable = el("p", { className: "muted export-download-note", role: "status" },
      "Aucun rendu disponible : générez le montage pour activer le téléchargement.");
    body.append(download, listen);
    downloadCard.append(body, outputsList, unavailable);
    state.downloadRefs = { download, listen, unavailable, outputsList };
    updateDownloadCard();
  }

  async function updateDownloadCard() {
    const refs = state.downloadRefs;
    const render = state.renderInfo;
    if (!render) {
      refs.download.hidden = true;
      refs.listen.hidden = true;
      refs.outputsList.replaceChildren();
      refs.unavailable.hidden = false;
      refs.unavailable.textContent = "Aucun rendu disponible : générez le montage pour activer le téléchargement.";
      return;
    }
    // Profil sessions (02) : plusieurs podcasts autonomes générés.
    if (Array.isArray(render.outputs) && render.outputs.length > 0) {
      refs.download.hidden = true;
      refs.listen.hidden = true;
      refs.unavailable.hidden = true;
      refs.outputsList.replaceChildren();
      for (const output of render.outputs) {
        refs.outputsList.append(el("div", { className: "row row-horizontal" },
          el("div", { className: "row-main" },
            el("strong", {}, icon("podcasts", { size: 14 }), `Podcast ${output.index}`),
            el("span", { className: "muted" },
              `${output.filename} · ${formatDuration(output.duration_ms)} · ${formatSize(output.size_bytes)} · crête ${formatDb(output.peak_dbfs)}`),
          ),
          el("a", {
            className: "btn btn-primary",
            href: downloadUrl.output(state.episode.id, output.filename, output.filename),
            download: output.filename,
          }, icon("download", { size: 16 }), "Télécharger"),
        ));
      }
      return;
    }
    const url = audioUrl.montage(state.episode.id);
    const available = await audioAvailable(url);
    if (!available) {
      // montage.json présent mais fichier absent : état honnête, pas de
      // bouton qui enregistrerait une réponse d'erreur.
      refs.download.hidden = true;
      refs.listen.hidden = true;
      refs.outputsList.replaceChildren();
      refs.unavailable.hidden = false;
      refs.unavailable.textContent = "Le fichier du rendu est introuvable sur le serveur : relancez la génération.";
      return;
    }
    refs.outputsList.replaceChildren();
    const filename = suggestFilename(state.episode.title, render.duration_ms);
    refs.download.href = downloadUrl.montage(state.episode.id, filename);
    refs.download.setAttribute("download", filename);
    refs.listen.href = url;
    refs.listen.target = "_blank";
    refs.listen.rel = "noopener";
    refs.download.hidden = false;
    refs.listen.hidden = false;
    refs.unavailable.hidden = true;
    refs.unavailable.textContent =
      `Prêt : ${formatDuration(render.duration_ms)} · ${formatSize(render.size_bytes)} · crête ${formatDb(render.peak_dbfs)} — le fichier enregistré s'appellera « ${filename} ».`;
  }

  // --- Voix off nettoyée (profil de découpage par silences) -----------------
  function drawCleanedCard() {
    cleanedCard.replaceChildren();
    cleanedCard.append(
      el("h2", {}, icon("scissors", { size: 20 }), "Voix off nettoyée"),
      el("p", { className: "muted" },
        "Résultat du découpage automatique par silences : interventions conservées, marqueurs de 20 s retirés."),
    );
    const body = el("div", { className: "export-actions" });
    const segmentButton = el("button", { className: "btn btn-secondary", type: "button" },
      icon("scissors", { size: 16 }), "Segmenter maintenant");
    const download = el("a", { className: "btn btn-primary", href: "#", hidden: true },
      icon("download", { size: 16 }), "Télécharger la piste nettoyée");
    const listen = el("a", { className: "btn btn-secondary", href: "#", hidden: true },
      icon("headphones", { size: 16 }), "Écouter");
    const note = el("p", { className: "muted export-download-note", role: "status" });
    body.append(segmentButton, listen, download);
    cleanedCard.append(body, note);
    state.cleanedRefs = { segmentButton, download, listen, note };
    segmentButton.addEventListener("click", () => runSegmentation());
    updateCleanedCard();
  }

  async function updateCleanedCard() {
    const refs = state.cleanedRefs;
    const url = audioUrl.voiceOffClean(state.episode.id);
    const available = await audioAvailable(url);
    if (available) {
      refs.download.href = downloadUrl.voiceOffClean(state.episode.id, "voix_off_nettoyee.wav");
      refs.download.setAttribute("download", "voix_off_nettoyee.wav");
      refs.listen.href = url;
      refs.listen.target = "_blank";
      refs.listen.rel = "noopener";
      refs.listen.hidden = false;
      refs.download.hidden = false;
      refs.note.hidden = true;
    } else {
      refs.listen.hidden = true;
      refs.download.hidden = true;
      refs.note.hidden = false;
      refs.note.textContent = "Piste non générée : lancez « Segmenter maintenant » ou la génération du montage.";
    }
  }

  async function runSegmentation() {
    setBusy(state.cleanedRefs.segmentButton, "Segmentation en cours…", true);
    try {
      const task = await startSegmentation(state.episode.id);
      await pollTask(task.id, state.cleanedRefs.segmentButton);
      toast("Segmentation terminée", { kind: "success" });
    } catch (error) {
      showError(error);
    } finally {
      setBusy(state.cleanedRefs.segmentButton, "", false);
    }
  }

  // --- Validation ------------------------------------------------------------
  function drawValidation() {
    validationCard.append(el("h2", {}, icon("check", { size: 20 }), "Validation des contraintes du profil"));
    state.validationList = el("div", { className: "validation-list" });
    validationCard.append(state.validationList);
    drawValidationIdle();
  }

  function drawValidationIdle() {
    state.validationList.replaceChildren(
      infoBox("Lancez la génération du montage pour calculer la timeline et vérifier les contraintes."),
    );
  }

  function drawChecks(checks) {
    state.validationList.replaceChildren();
    if (!checks || checks.length === 0) {
      state.validationList.append(infoBox("Aucun contrôle disponible."));
      return;
    }
    for (const check of checks) {
      state.validationList.append(el("div", { className: `check-row check-${check.state}` },
        el("span", { className: `badge badge-check badge-check-${check.state}` }, CHECK_STATE_LABELS[check.state] ?? check.state),
        el("div", { className: "check-body" },
          el("strong", {}, check.label),
          el("p", { className: "muted" }, check.detail),
        ),
      ));
    }
  }

  function drawInspector() {
    inspectorCard.replaceChildren(el("h2", {}, icon("search", { size: 18 }), "Inspecteur"));
    const segment = state.selected;
    if (!segment) {
      inspectorCard.append(el("p", { className: "muted" },
        "Sélectionnez un bloc dans la timeline pour afficher ses informations."));
      return;
    }
    const rows = [
      ["Nom", segment.label],
      ["Type", typeLabel(segment.kind)],
      ["Position", `${formatClock(segment.start_ms / 1000)} → ${formatClock(segment.end_ms / 1000)}`],
      ["Durée", formatDuration(segment.duration_ms)],
      ["Niveau", segment.kind === "bed" ? formatDb(segment.gain_db) : "0.0 dBFS (référence)"],
    ];
    if (segment.kind === "song") {
      rows.push(["Niveau sous une voix", formatDb(segment.duck_gain_db)]);
      rows.push(["Sous une voix pendant",
        (segment.duck_intervals_ms ?? []).map(([a, b]) => `${formatClock(a / 1000)}–${formatClock(b / 1000)}`).join(", ") || "jamais"]);
    }
    if (segment.kind === "voice") {
      rows.push(["Source", "Piste de voix off nettoyée (segmentation)"]);
    }
    if (segment.protected) {
      rows.push(["Protection", "Élément protégé : aucun montage interne"]);
    }
    const table = el("dl", { className: "inspector-table" });
    for (const [label, value] of rows) {
      table.append(el("div", { className: "inspector-row" },
        el("dt", {}, label), el("dd", {}, String(value))));
    }
    inspectorCard.append(table);
  }

  function typeLabel(kind) {
    return {
      jingle_in: "Générique d'ouverture (protégé)",
      jingle_out: "Générique de fin (protégé)",
      voice: "Intervention vocale",
      song: "Chant intégral",
      bed: "Fond dédié",
    }[kind] ?? kind;
  }

  function buildSettingsForm() {
    settingsCard.append(el("h2", {}, icon("tune", { size: 18 }), "Réglages de montage"));
    const form = el("form", { className: "form settings-form" });
    const saveButton = el("button", { className: "btn btn-primary", type: "submit" },
      icon("check", { size: 16 }), "Enregistrer les réglages");
    const message = el("p", { className: "muted", role: "status" });
    const fields = [
      ["silence_threshold_dbfs", "Seuil des silences-marqueurs (dBFS)", -120, 0, 1],
      ["song_entry_delay_s", "Entrée du chant N après le début de la voix N (s)", 0.1, 600, 0.1],
      ["bed_lead_in_s", "Fond dédié : avance avant la voix (s, max 5)", 0, 5, 0.1],
      ["bed_tail_out_s", "Fond dédié : prolongation après la voix (s, max 5)", 0, 5, 0.1],
      ["bed_attenuation_db", "Fond dédié : gain de secours si mesure absente (dB)", -60, -0.1, 0.5],
      ["song_duck_attenuation_db", "Chant sous une voix : gain de secours si mesure absente (dB)", -60, -0.1, 0.5],
      ["voice_background_margin_db", "Écart voix / fond (dB ; plus élevé = fond plus discret)", 1, 40, 0.5],
      ["duck_attack_s", "Ducking : attaque progressive (s)", 0.01, 10, 0.05],
      ["duck_release_s", "Ducking : relâchement (s)", 0.01, 10, 0.05],
      ["target_duration_min_s", "Durée cible minimale (s)", 0, 36000, 60],
      ["target_duration_max_s", "Durée cible maximale (s)", 0, 36000, 60],
    ];
    for (const [name, label, min, max, step] of fields) {
      const input = el("input", { type: "number", min, max, step, name, "aria-label": label });
      form.append(el("label", {}, label, input));
    }
    const rateSelect = el("select", { name: "sample_rate", "aria-label": "Fréquence d'échantillonnage" },
      el("option", { value: "44100" }, "44 100 Hz"),
      el("option", { value: "48000" }, "48 000 Hz"));
    form.append(el("label", {}, "Fréquence d'échantillonnage", rateSelect));
    const formatSelect = el("select", { name: "output_format", "aria-label": "Format de sortie" },
      el("option", { value: "wav_16" }, "WAV 16 bits"),
      el("option", { value: "wav_24" }, "WAV 24 bits"),
      el("option", { value: "wav_float" }, "WAV float 32 bits"));
    form.append(el("label", {}, "Format de sortie", formatSelect));
    form.append(el("p", { className: "muted" },
      "Préréglage voix prioritaire : fonds ciblés à 20 dB sous la voix ; réduction limitée à 30 dB pour conserver une présence musicale."));
    form.append(saveButton, message);
    settingsCard.append(form);

    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const payload = {};
      for (const [name] of fields) {
        payload[name] = Number(form.elements[name].value);
      }
      payload.sample_rate = Number(form.elements.sample_rate.value);
      payload.output_format = form.elements.output_format.value;
      try {
        state.settings = await putSettings(state.episode.id, payload);
        message.textContent = "Réglages enregistrés : relancez la génération pour les appliquer.";
        toast("Réglages enregistrés", { kind: "success" });
      } catch (error) {
        message.textContent = error.message;
        toast(error.message, { kind: "error" });
      }
    });

    fillSettingsForm();
  }

  function fillSettingsForm() {
    const form = settingsCard.querySelector("form");
    const settings = state.settings;
    if (!settings || !form) return;
    for (const [name] of [["silence_threshold_dbfs"], ["song_entry_delay_s"], ["bed_lead_in_s"],
      ["bed_tail_out_s"], ["bed_attenuation_db"], ["song_duck_attenuation_db"], ["voice_background_margin_db"], ["duck_attack_s"],
      ["duck_release_s"], ["target_duration_min_s"], ["target_duration_max_s"]]) {
      form.elements[name].value = settings[name];
    }
    form.elements.sample_rate.value = String(settings.sample_rate);
    form.elements.output_format.value = settings.output_format;
  }

  // --- Chargement et tâches ------------------------------------------------

  async function refreshData() {
    const [timeline, settings, montage, profile, media] = await Promise.all([
      getTimeline(state.episode.id).catch(() => null),
      getSettings(state.episode.id),
      getMontageStatus(state.episode.id),
      getProfile(state.episode.profile_id).catch(() => null),
      listMedia(state.episode.id),
    ]);
    state.timeline = timeline;
    state.settings = settings;
    state.renderInfo = montage.render;
    state.profile = profile;
    state.media = media;
    fillSettingsForm();
    drawMediaList();
    setComputedDuration();
    if (timeline) {
      state.timelineView.setData(timeline);
      drawChecks(timeline.checks);
    } else {
      // Après modification des médias, la timeline est invalidée côté backend.
      state.timelineView.setData(null);
      drawValidationIdle();
    }
    updateAudioSource();
    state.episode = await getEpisode(state.episode.id);
    titleBlock.querySelector(".badge")?.replaceWith(statusBadge(state.episode.status));
    setComputedDuration();
    updateDownloadCard();
    updateCleanedCard();
  }

  function updateAudioSource() {
    if (!state.renderInfo) return;
    if (!state.audio.src.endsWith(audioUrl.montage(state.episode.id))) {
      state.audio.src = audioUrl.montage(state.episode.id);
      state.playRefs.notice.textContent = "";
    }
  }

  async function runMontage() {
    setBusy(generateButton, "Génération en cours…", true);
    try {
      const task = await startMontage(state.episode.id);
      await pollTask(task.id, generateButton);
    } catch (error) {
      showError(error);
    } finally {
      setBusy(generateButton, "", false);
    }
  }

  async function pollTask(taskId, busyButton = null) {
    progressZone.hidden = false;
    try {
      const finished = await waitForTask(taskId, (tick) => {
        progressZone.querySelector(".progress-bar").style.width = `${Math.round(tick.progress * 100)}%`;
        progressZone.querySelector(".task-progress-label").textContent =
          `${tick.message ?? "Traitement en cours…"} (${Math.round(tick.progress * 100)} %)`;
      });
      if (finished.status === "failed") {
        showError(new Error(finished.error.message));
      } else if (finished.status === "succeeded") {
        toast(finished.result?.rendered === false
          ? "Timeline calculée : des conflits bloquants sont à corriger"
          : "Traitement terminé", { kind: finished.result?.rendered === false ? "warning" : "success" });
      }
    } finally {
      progressZone.hidden = true;
      await refreshData();
    }
  }

  function startTaskWatcher() {
    // Si un traitement est déjà actif pour cet épisode, on le suit.
    (async () => {
      try {
        const tasks = await listEpisodeTasks(state.episode.id);
        const active = tasks.find((t) => t.status === "queued" || t.status === "running");
        if (active) await pollTask(active.id);
      } catch { /* silencieux : le suivi est un confort, pas une exigence */ }
    })();
  }
}

export function suggestFilename(title, durationMs) {
  // Nom lisible pour l'enregistrement : titre + durée réelle du rendu.
  const slug = (title || "montage")
    .normalize("NFKD").replace(/[\u0300-\u036f]/g, "")
    .replace(/[^\w\s.-]+/g, "").trim()
    .replace(/\s+/g, "_") || "montage";
  const seconds = Math.round((durationMs ?? 0) / 1000);
  const hh = String(Math.floor(seconds / 3600)).padStart(2, "0");
  const mm = String(Math.floor((seconds % 3600) / 60)).padStart(2, "0");
  const ss = String(seconds % 60).padStart(2, "0");
  return `${slug}_${hh}h${mm}m${ss}s.wav`;
}

function clearScreen(container) {
  container.querySelectorAll("[data-meter]").forEach((node) => node.meterApi?.destroy?.());
  container.querySelectorAll(".journal-panel").forEach((node) => node.journalApi?.dispose?.());
  container.replaceChildren();
}