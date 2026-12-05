// Écran Éditeur de montage : timeline multipiste, barre de lecture, panneau
// d'inspection, zone de validation, réglages et génération du montage.

import {
  getEpisode, getProfile, getTimeline, getSettings, putSettings, startMontage,
  getMontageStatus, listEpisodeTasks, getTask, waitForTask, audioUrl,
  startSegmentation, listMedia,
} from "../api.js";
import {
  el, clear, formatDuration, formatClock, formatSize, formatDb,
  statusBadge, CHECK_STATE_LABELS, errorBox, infoBox,
} from "../format.js";
import { TimelineView, timelineLegend } from "../timeline.js";

export async function renderEditor(container, params = {}) {
  clear(container);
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
    pollTimer: null,
  };

  // --- En-tête -------------------------------------------------------------
  const header = el("header", { className: "editor-header" });
  const titleBlock = el("div", { className: "editor-title" });
  header.append(titleBlock);
  const actions = el("div", { className: "editor-actions" });
  const generateButton = el("button", { className: "btn btn-primary", type: "button" }, "Générer le montage");
  const settingsToggle = el("button", { className: "btn btn-secondary", type: "button" }, "Réglages de montage");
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
  const validationCard = el("section", { className: "card editor-validation" });
  mainPane.append(timelineCard, playBar, validationCard);

  const inspectorCard = el("section", { className: "card editor-inspector" });
  const settingsCard = el("section", { className: "card editor-settings", hidden: true });
  sidePane.append(inspectorCard, settingsCard);

  drawHeader();
  drawTimelineCard();
  drawPlayBar();
  drawValidation();
  drawInspector();
  buildSettingsForm();

  generateButton.addEventListener("click", () => runMontage());
  settingsToggle.addEventListener("click", () => {
    settingsCard.hidden = !settingsCard.hidden;
  });

  refreshData().catch(showError);
  startTaskWatcher();

  // ------------------------------------------------------------------------
  function showError(error) {
    container.prepend(errorBox(error.message));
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

    const playButton = el("button", { className: "btn btn-secondary play-toggle", type: "button", disabled: true }, "Lecture");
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
    state.playRefs = { playButton, position, notice };
  }

  function setPlayState(playing) {
    state.playRefs.playButton.textContent = playing ? "Pause" : "Lecture";
  }

  function updatePlayhead(seconds) {
    state.playRefs.position.textContent = formatClock(seconds);
    state.timelineView?.setPlayheadSeconds(seconds);
  }

  function drawValidation() {
    validationCard.append(el("h2", {}, "Validation des contraintes du profil"));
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
    inspectorCard.replaceChildren(el("h2", {}, "Inspecteur"));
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
    settingsCard.append(el("h2", {}, "Réglages de montage"));
    const form = el("form", { className: "form settings-form" });
    const saveButton = el("button", { className: "btn btn-primary", type: "submit" }, "Enregistrer les réglages");
    const message = el("p", { className: "muted", role: "status" });
    const fields = [
      ["silence_threshold_dbfs", "Seuil des silences-marqueurs (dBFS)", -120, 0, 1],
      ["song_entry_delay_s", "Entrée du chant N après le début de la voix N (s)", 0.1, 600, 0.1],
      ["bed_lead_in_s", "Fond dédié : avance avant la voix (s, max 5)", 0, 5, 0.1],
      ["bed_tail_out_s", "Fond dédié : prolongation après la voix (s, max 5)", 0, 5, 0.1],
      ["bed_attenuation_db", "Fond dédié : atténuation (dB)", -60, -0.1, 0.5],
      ["song_duck_attenuation_db", "Chant sous une voix : atténuation (dB)", -60, -0.1, 0.5],
      ["duck_attack_s", "Ducking : attaque (s)", 0.01, 10, 0.05],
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
      } catch (error) {
        message.textContent = error.message;
      }
    });

    fillSettingsForm();
  }

  function fillSettingsForm() {
    const form = settingsCard.querySelector("form");
    const settings = state.settings;
    if (!settings || !form) return;
    for (const [name] of [["silence_threshold_dbfs"], ["song_entry_delay_s"], ["bed_lead_in_s"],
      ["bed_tail_out_s"], ["bed_attenuation_db"], ["song_duck_attenuation_db"], ["duck_attack_s"],
      ["duck_release_s"], ["target_duration_min_s"], ["target_duration_max_s"]]) {
      form.elements[name].value = settings[name];
    }
    form.elements.sample_rate.value = String(settings.sample_rate);
    form.elements.output_format.value = settings.output_format;
  }

  // --- Chargement et tâches ------------------------------------------------

  async function refreshData() {
    const [timeline, settings, montage, profile] = await Promise.all([
      getTimeline(state.episode.id).catch(() => null),
      getSettings(state.episode.id),
      getMontageStatus(state.episode.id),
      getProfile(state.episode.profile_id).catch(() => null),
    ]);
    state.timeline = timeline;
    state.settings = settings;
    state.renderInfo = montage.render;
    state.profile = profile;
    fillSettingsForm();
    setComputedDuration();
    if (timeline) {
      state.timelineView.setData(timeline);
      drawChecks(timeline.checks);
    }
    updateAudioSource();
    state.episode = await getEpisode(state.episode.id);
    titleBlock.querySelector(".badge")?.replaceWith(statusBadge(state.episode.status));
    setComputedDuration();
  }

  function updateAudioSource() {
    if (!state.renderInfo) return;
    if (!state.audio.src.endsWith(audioUrl.montage(state.episode.id))) {
      state.audio.src = audioUrl.montage(state.episode.id);
      state.playRefs.notice.textContent = "";
    }
  }

  async function runMontage() {
    const generateButton = header.querySelector(".editor-actions .btn-primary");
    generateButton.disabled = true;
    try {
      const task = await startMontage(state.episode.id);
      await pollTask(task.id);
    } catch (error) {
      showError(error);
    } finally {
      generateButton.disabled = false;
    }
  }

  async function pollTask(taskId) {
    progressZone.hidden = false;
    try {
      const finished = await waitForTask(taskId, (tick) => {
        progressZone.querySelector(".progress-bar").style.width = `${Math.round(tick.progress * 100)}%`;
        progressZone.querySelector(".task-progress-label").textContent =
          `${tick.message ?? "Traitement en cours…"} (${Math.round(tick.progress * 100)} %)`;
      });
      if (finished.status === "failed") {
        showError(new Error(finished.error.message));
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
