// Écran Bibliothèque audio : import de fichiers dans un épisode, onglets par
// rôle, recherche, tri, aperçu audio avec vumètre temps réel, téléchargement
// par fichier et envoi vers l'éditeur.

import {
  listEpisodes, listMedia, importMedia, deleteMedia, getAnalysis, audioUrl,
  downloadUrl, audioAvailable,
} from "../api.js";
import {
  el, formatDate, formatDuration, formatSize, formatDb,
  ROLE_LABELS, errorBox, infoBox,
} from "../format.js";
import { icon } from "../icons.js";
import { toast, confirmDialog, iconButton } from "../ui.js";
import { createLevelMeter } from "../audio/level-meter.js";

const ACCEPT = ".wav,.flac,.mp3,.ogg";
const MAX_HINT = "5 Go maximum par fichier (WAV, FLAC, MP3, OGG).";

const ROLE_ICONS = {
  voice_off: "mic",
  opening_jingle: "wave",
  ending_jingle: "wave",
  song: "music",
  dedicated_bed: "music",
};

// Onglets : regroupement par famille de rôle.
const TABS = [
  { id: "all", label: "Tous", roles: null, iconName: "library" },
  { id: "voice", label: "Voix", roles: ["voice_off"], iconName: "mic" },
  { id: "jingle", label: "Génériques", roles: ["opening_jingle", "ending_jingle"], iconName: "wave" },
  { id: "song", label: "Chants", roles: ["song"], iconName: "music" },
  { id: "bed", label: "Fonds dédiés", roles: ["dedicated_bed"], iconName: "music" },
];

export async function renderLibrary(container, params = {}) {
  clearScreen(container);
  let episodes;
  try {
    episodes = await listEpisodes();
  } catch (error) {
    container.append(errorBox(`Chargement impossible : ${error.message}`));
    return;
  }

  const state = {
    episodes,
    media: [],
    analysis: new Map(),
    tab: "all",
    search: "",
    sort: "date_desc",
    selected: null,
    episodeId: null,
  };

  if (episodes.length === 0) {
    const card = el("section", { className: "card library-card" },
      el("h2", {}, icon("library", { size: 20 }), "Bibliothèque audio"),
      infoBox("Aucun épisode pour le moment : créez-en un depuis l'écran Épisodes."),
      el("p", {}, el("a", { className: "btn btn-primary", href: "#episodes" },
        icon("podcasts", { size: 16 }), "Aller aux épisodes")),
    );
    container.append(card);
    return;
  }

  // --- Barre supérieure : épisode cible + import ---------------------------
  const bar = el("div", { className: "library-bar" });
  const episodeSelect = el("select", { "aria-label": "Épisode de la bibliothèque" });
  const wanted = params.episodeId && episodes.some((e) => e.id === params.episodeId)
    ? params.episodeId
    : episodes[0].id;
  for (const episode of episodes) {
    episodeSelect.append(el("option", { value: episode.id }, episode.title));
  }
  episodeSelect.value = wanted;
  const importToggle = el("button", { className: "btn btn-primary", type: "button" },
    icon("upload", { size: 16 }), "Importer des fichiers");
  bar.append(
    el("label", { className: "library-episode-picker" }, "Épisode", episodeSelect),
    importToggle,
  );
  container.append(bar);

  // --- Formulaire d'import --------------------------------------------------
  const importCard = el("section", { className: "card library-import", hidden: true });
  const roleSelect = el("select", { "aria-label": "Rôle des fichiers importés" });
  for (const [role, label] of Object.entries(ROLE_LABELS)) {
    roleSelect.append(el("option", { value: role }, label));
  }
  const fileInput = el("input", {
    type: "file", accept: ACCEPT, multiple: true, "aria-label": "Fichiers audio à importer",
  });
  const importMessage = el("p", { className: "muted", role: "status" });
  const importResults = el("div", { className: "import-results" });
  const importForm = el("form", { className: "form" },
    el("label", {}, "Rôle des fichiers", roleSelect),
    el("label", {}, "Fichiers audio", fileInput),
    el("p", { className: "muted" },
      "Astuce : sélection multiple possible (pratique pour plusieurs chants). Les rôles uniques "
      + "(voix off, génériques, fond dédié) refusent un second fichier : remplacez l'existant "
      + "après suppression."),
    el("button", { className: "btn btn-primary", type: "submit" },
      icon("upload", { size: 16 }), "Importer"),
    importMessage, importResults,
  );
  importCard.append(el("h2", {}, icon("upload", { size: 20 }), "Importer des fichiers"),
    el("p", { className: "muted" }, MAX_HINT), importForm);
  container.append(importCard);

  importToggle.addEventListener("click", () => {
    importCard.hidden = !importCard.hidden;
    if (!importCard.hidden) importCard.scrollIntoView({ behavior: "smooth", block: "start" });
  });

  importForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const files = [...fileInput.files];
    if (files.length === 0) {
      importMessage.textContent = "Choisissez au moins un fichier audio.";
      return;
    }
    const role = roleSelect.value;
    importMessage.textContent = "Import en cours…";
    importResults.replaceChildren();
    let imported = 0;
    for (const file of files) {
      const line = el("p", { className: "muted" }, `${file.name} :…`);
      importResults.append(line);
      try {
        await importMedia(state.episodeId, role, file);
        line.textContent = `${file.name} : importé.`;
        line.classList.replace("muted", "ok-text");
        imported += 1;
      } catch (error) {
        line.textContent = `${file.name} : refusé (${error.message})`;
        line.classList.add("error-text");
      }
    }
    importMessage.textContent = imported === files.length
      ? `Import terminé : ${imported} fichier(s).`
      : `Import terminé : ${imported}/${files.length} fichier(s) accepté(s).`;
    toast(imported === files.length
      ? `Import terminé : ${imported} fichier(s)`
      : `Import : ${imported}/${files.length} fichier(s) accepté(s)`,
      { kind: imported === files.length ? "success" : "warning" });
    fileInput.value = "";
    await load();
  });

  // --- Filtres : onglets par rôle, recherche, tri ----------------------------
  const filtersCard = el("section", { className: "card library-filters" });
  const tabsRow = el("div", { className: "library-tabs", role: "tablist", "aria-label": "Filtrer par rôle" });
  const searchInput = el("input", {
    type: "search", placeholder: "Rechercher un fichier audio…",
    "aria-label": "Rechercher un fichier audio",
  });
  const sortSelect = el("select", { "aria-label": "Trier les fichiers" },
    el("option", { value: "date_desc" }, "Trier par date d'ajout (récent d'abord)"),
    el("option", { value: "name_asc" }, "Trier par nom"),
    el("option", { value: "type" }, "Trier par type"),
    el("option", { value: "duration" }, "Trier par durée"),
  );
  filtersCard.append(tabsRow, el("div", { className: "filters library-filters-row" }, searchInput, sortSelect));
  container.append(filtersCard);

  searchInput.addEventListener("input", () => {
    state.search = searchInput.value.trim().toLowerCase();
    draw();
  });
  sortSelect.addEventListener("change", () => {
    state.sort = sortSelect.value;
    draw();
  });

  // --- Corps : liste + aperçu ------------------------------------------------
  const body = el("div", { className: "library-body" });
  const listCard = el("section", { className: "card library-list-card" });
  const list = el("div", { className: "list library-list" });
  listCard.append(el("h2", {}, icon("music", { size: 20 }), "Fichiers audio"), list);
  const previewCard = el("aside", { className: "card library-preview", "aria-label": "Aperçu du média" });
  body.append(listCard, previewCard);
  container.append(body);

  episodeSelect.addEventListener("change", () => load());
  load();

  async function load() {
    state.episodeId = episodeSelect.value;
    state.selected = null;
    list.replaceChildren(el("p", { className: "muted" }, "Chargement…"));
    previewCard.replaceChildren(el("h2", {}, icon("headphones", { size: 18 }), "Aperçu du média"),
      el("p", { className: "muted" }, "Sélectionnez un fichier pour l'aperçu."));
    try {
      const [media, analysis] = await Promise.all([
        listMedia(state.episodeId),
        getAnalysis(state.episodeId).catch(() => null),
      ]);
      state.media = media;
      state.analysis = new Map((analysis?.items ?? []).map((item) => [item.media_id, item]));
      draw();
    } catch (error) {
      list.replaceChildren(errorBox(error.message));
    }
  }

  function filtered() {
    const tab = TABS.find((t) => t.id === state.tab) ?? TABS[0];
    let items = state.media.filter((item) =>
      (!tab.roles || tab.roles.includes(item.role))
      && (!state.search || item.original_filename.toLowerCase().includes(state.search)));
    const duration = (item) => state.analysis.get(item.id)?.duration_ms ?? null;
    const roleRank = (role) => Object.keys(ROLE_LABELS).indexOf(role);
    const sorters = {
      date_desc: (a, b) => new Date(b.created_at) - new Date(a.created_at),
      name_asc: (a, b) => a.original_filename.localeCompare(b.original_filename, "fr"),
      type: (a, b) => roleRank(a.role) - roleRank(b.role)
        || (a.order_index ?? 0) - (b.order_index ?? 0)
        || a.original_filename.localeCompare(b.original_filename, "fr"),
      duration: (a, b) => (duration(a) ?? Infinity) - (duration(b) ?? Infinity),
    };
    items = [...items].sort(sorters[state.sort] ?? sorters.date_desc);
    return items;
  }

  function draw() {
    // Onglets avec compteurs recalculés à chaque affichage.
    tabsRow.replaceChildren();
    for (const tab of TABS) {
      const count = state.media.filter((item) =>
        !tab.roles || tab.roles.includes(item.role)).length;
      const button = el("button", {
        className: "library-tab", type: "button", role: "tab",
        "aria-selected": String(state.tab === tab.id),
        dataset: { tab: tab.id },
      }, icon(tab.iconName, { size: 15 }), `${tab.label} (${count})`);
      button.addEventListener("click", () => {
        state.tab = tab.id;
        draw();
      });
      tabsRow.append(button);
    }

    const items = filtered();
    list.replaceChildren();
    if (items.length === 0) {
      list.append(infoBox(state.media.length === 0
        ? "Aucun média importé pour cet épisode : utilisez « Importer des fichiers »."
        : "Aucun fichier ne correspond à ces critères."));
      return;
    }
    if (state.selected && !items.some((item) => item.id === state.selected)) {
      state.selected = null;
    }
    for (const item of items) {
      list.append(mediaRow(item));
    }
    drawPreview();
  }

  function mediaRow(item) {
    const analysis = state.analysis.get(item.id);
    const roleLabel = ROLE_LABELS[item.role] ?? item.role;
    const meta = [
      `${roleLabel}${item.role === "song" && item.order_index ? ` n°${item.order_index}` : ""}`,
      item.format.toUpperCase(),
      formatSize(item.size_bytes),
      `ajouté le ${formatDate(item.created_at)}`,
    ];
    const selected = state.selected === item.id;
    const row = el("button", {
      className: `library-row${selected ? " is-selected" : ""}`,
      type: "button", "aria-pressed": String(selected),
    },
      el("span", { className: "library-row-title" },
        icon(ROLE_ICONS[item.role] ?? "music", { size: 15 }), item.original_filename),
      el("span", { className: "muted" }, meta.join(" · ")),
      analysis && !analysis.error
        ? el("span", { className: "muted" },
            `Analyse : ${formatDuration(analysis.duration_ms)} · ${analysis.sample_rate} Hz · crête ${formatDb(analysis.peak_dbfs)}`)
        : analysis?.error
          ? el("span", { className: "badge badge-failed" }, "Illisible")
          : el("span", { className: "muted" }, "Non analysé"),
    );
    row.addEventListener("click", () => {
      state.selected = item.id;
      draw();
    });
    return row;
  }

  function drawPreview() {
    // Libère le contexte audio du vumètre de l'aperçu précédent.
    previewCard.querySelectorAll("[data-meter]").forEach((node) => node.meterApi?.destroy?.());
    previewCard.replaceChildren(el("h2", {}, icon("headphones", { size: 18 }), "Aperçu du média"));
    const item = state.media.find((m) => m.id === state.selected);
    if (!item) {
      previewCard.append(el("p", { className: "muted" }, "Sélectionnez un fichier dans la liste."));
      return;
    }
    const analysis = state.analysis.get(item.id);
    const roleLabel = ROLE_LABELS[item.role] ?? item.role;
    previewCard.append(
      el("div", { className: "library-preview-head" },
        el("span", { className: "badge" }, icon(ROLE_ICONS[item.role] ?? "music", { size: 13 }), roleLabel),
        el("strong", { className: "library-preview-title" }, item.original_filename),
      ),
    );
    const player = el("audio", {
      controls: true, preload: "metadata", className: "library-preview-player",
      src: audioUrl.media(item.episode_id, item.id),
    });
    previewCard.append(player);
    // Vumètre du flux réellement lu (Web Audio API, mono et stéréo).
    previewCard.append(createLevelMeter(player, { label: "Vumètre de l'aperçu" }));
    previewCard.append(metadataTable(item, analysis));
    const actions = el("div", { className: "row-actions library-preview-actions" },
      el("a", { className: "btn btn-primary", href: `#editeur/${item.episode_id}` },
        icon("timeline", { size: 16 }), "Ouvrir dans l'éditeur"),
      el("a", {
        className: "btn btn-secondary",
        href: downloadUrl.media(item.episode_id, item.id, item.original_filename),
        download: item.original_filename,
      }, icon("download", { size: 16 }), "Télécharger"),
      deleteButton(item),
    );
    previewCard.append(actions);
  }

  function metadataTable(item, analysis) {
    const rows = [
      ["Format", item.format.toUpperCase()],
      ["Taille", formatSize(item.size_bytes)],
      ["Ajouté le", formatDate(item.created_at)],
    ];
    if (analysis && !analysis.error) {
      rows.push(
        ["Durée", formatDuration(analysis.duration_ms)],
        ["Échantillonnage", `${analysis.sample_rate} Hz · ${analysis.channels} canal(aux)`],
        ["Crête", formatDb(analysis.peak_dbfs)],
      );
    } else if (analysis?.error) {
      rows.push(["Analyse", "Fichier illisible"]);
    } else {
      rows.push(["Analyse", "Non analysé (lancez l'analyse depuis l'assistant)"]);
    }
    const table = el("dl", { className: "inspector-table" });
    for (const [label, value] of rows) {
      table.append(el("div", { className: "inspector-row" },
        el("dt", {}, label), el("dd", {}, String(value))));
    }
    return table;
  }

  function deleteButton(item) {
    const button = iconButton("delete", null, {
      className: "btn btn-ghost btn-danger btn-icon",
      tooltip: `Supprimer ${item.original_filename}`,
    });
    button.addEventListener("click", async () => {
      const confirmed = await confirmDialog({
        title: "Supprimer le média",
        message: `Supprimer « ${item.original_filename} » de cet épisode ? L'analyse et la timeline seront invalidées.`,
        confirmLabel: "Supprimer", danger: true,
      });
      if (!confirmed) return;
      try {
        await deleteMedia(item.episode_id, item.id);
        state.selected = null;
        toast("Média supprimé", { kind: "success" });
        await load();
      } catch (error) {
        previewCard.prepend(errorBox(error.message));
        toast(error.message, { kind: "error" });
      }
    });
    return button;
  }
}

function clearScreen(container) {
  container.querySelectorAll("[data-meter]").forEach((node) => node.meterApi?.destroy?.());
  container.replaceChildren();
}
