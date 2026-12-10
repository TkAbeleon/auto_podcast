// Journal des traitements : historique des tâches d'un épisode avec
// horodatage, niveau de gravité, étape, fichier concerné et message.
//
// Les entrées proviennent du journal réellement écrit par le backend
// (Task.logs) : rien n'est simulé. Les détails techniques d'erreur sont
// consultables via un bloc repliable.

import { listEpisodeTasks } from "./api.js";
import { el, formatDate, statusBadge } from "./format.js";
import { icon, LEVEL_ICONS } from "./icons.js";

export const TASK_KIND_LABELS = {
  media_analysis: "Analyse des médias",
  voice_off_segmentation: "Segmentation de la voix off",
  montage_render: "Génération du montage",
};

export const TASK_KIND_ICONS = {
  media_analysis: "search",
  voice_off_segmentation: "scissors",
  montage_render: "wave",
};

export function renderJournalPanel(episodeId, { autoRefresh = true } = {}) {
  const panel = el("section", { className: "card journal-panel" });
  const head = el("div", { className: "pane-header" },
    el("h2", {}, icon("journal", { size: 20 }), "Journal des traitements"));
  const refreshButton = el("button", {
    className: "btn btn-ghost btn-icon", type: "button",
    title: "Rafraîchir le journal", "aria-label": "Rafraîchir le journal",
  }, icon("refresh", { size: 16 }));
  head.append(refreshButton);
  const list = el("div", { className: "journal-list" });
  panel.append(head, list);

  let timer = null;
  let disposed = false;

  async function refresh() {
    try {
      const tasks = await listEpisodeTasks(episodeId);
      if (disposed) return;
      draw(tasks);
      const hasActive = tasks.some((task) => task.status === "queued" || task.status === "running");
      if (autoRefresh && hasActive && !timer) {
        timer = window.setInterval(refresh, 2000);
      } else if (!hasActive && timer) {
        window.clearInterval(timer);
        timer = null;
      }
    } catch (error) {
      if (!disposed) {
        list.replaceChildren(el("div", { className: "notice notice-error", role: "alert" },
          `Journal indisponible : ${error.message}`));
      }
    }
  }

  function draw(tasks) {
    list.replaceChildren();
    if (tasks.length === 0) {
      list.append(el("p", { className: "muted" },
        "Aucun traitement lancé pour cet épisode : le journal se remplira à la première analyse, segmentation ou génération."));
      return;
    }
    for (const task of tasks.slice(0, 12)) {
      list.append(taskCard(task));
    }
  }

  refreshButton.addEventListener("click", refresh);
  refresh();
  panel.journalApi = {
    refresh,
    dispose() {
      disposed = true;
      if (timer) window.clearInterval(timer);
    },
  };
  return panel;
}

function taskCard(task) {
  const kindLabel = TASK_KIND_LABELS[task.kind] ?? task.kind;
  const card = el("div", { className: `journal-task journal-task-${task.status}` });
  const head = el("div", { className: "journal-task-head" },
    el("strong", {}, icon(TASK_KIND_ICONS[task.kind] ?? "task", { size: 16 }), kindLabel),
    statusBadge(task.status),
    el("span", { className: "muted mono journal-task-date" }, formatDate(task.created_at)),
  );

  if (task.status === "queued" || task.status === "running") {
    const progress = el("div", { className: "progress journal-progress" },
      el("div", { className: "progress-bar", style: { width: `${Math.round(task.progress * 100)}%` } }));
    head.append(progress);
    if (task.message) {
      head.append(el("span", { className: "muted" }, `${task.message} (${Math.round(task.progress * 100)} %)`));
    }
  }

  if (task.error) {
    const details = el("details", { className: "journal-error-details" },
      el("summary", {}, "Détails techniques"),
      el("pre", { className: "mono" }, `${task.error.code} — ${task.error.message}`));
    head.append(details);
  }

  card.append(head);
  const logs = el("div", { className: "journal-entries" });
  for (const entry of task.logs ?? []) {
    logs.append(logEntry(entry));
  }
  if ((task.logs ?? []).length === 0) {
    logs.append(el("p", { className: "muted" }, "Aucune entrée enregistrée pour cette tâche."));
  }
  card.append(logs);
  return card;
}

function logEntry(entry) {
  const row = el("div", { className: `journal-entry journal-${entry.level}` });
  const time = new Date(entry.timestamp);
  row.append(
    el("span", { className: "mono journal-entry-time" },
      Number.isNaN(time.getTime()) ? entry.timestamp
        : time.toLocaleTimeString("fr-FR", { hour12: false })),
    icon(LEVEL_ICONS[entry.level] ?? "info", { size: 14 }),
    el("span", { className: "journal-entry-message" }, entry.message),
  );
  return row;
}
