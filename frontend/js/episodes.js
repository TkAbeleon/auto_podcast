import { createEpisode, listEpisodes, listMedia, getTask, listProfiles, startSegmentation, uploadVoiceOff } from "./api.js";

function formatSize(bytes) {
  return bytes >= 1048576 ? `${(bytes / 1048576).toFixed(1)} Mo` : `${Math.max(1, Math.round(bytes / 1024))} Ko`;
}

function formatDuration(ms) {
  const total = Math.round(ms / 1000);
  return `${Math.floor(total / 60)} min ${String(total % 60).padStart(2, "0")} s`;
}

async function runSegmentation(episodeId, output, button) {
  button.disabled = true;
  output.textContent = "Segmentation en cours…";
  try {
    let task = await startSegmentation(episodeId);
    while (task.status === "queued" || task.status === "running") {
      await new Promise((resolve) => setTimeout(resolve, 700));
      task = await getTask(task.id);
    }
    if (task.status === "failed") throw new Error(task.error.message);
    const r = task.result;
    output.textContent = `${r.segments.length} intervention(s), ${r.marker_silences_ms.length} marqueur(s) retiré(s), durée ${formatDuration(r.cleaned_duration_ms)} (seuil ${r.threshold_dbfs} dBFS).`;
  } catch (error) {
    output.textContent = error.message;
  } finally {
    button.disabled = false;
  }
}

function el(tag, props = {}, ...children) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children);
  return node;
}

export async function renderEpisodes(container) {
  container.replaceChildren();
  const message = el("p", { role: "status" });
  const list = el("div", { className: "list" });
  const select = el("select", { id: "ep-profile", required: true });
  const input = el("input", { id: "ep-title", required: true, maxLength: 120, placeholder: "Titre de l'épisode" });
  const form = el("form", { className: "card form" },
    el("h2", {}, "Nouvel épisode"),
    el("label", { htmlFor: "ep-title" }, "Titre"), input,
    el("label", { htmlFor: "ep-profile" }, "Profil de podcast"), select,
    el("button", { type: "submit", className: "btn" }, "Créer le brouillon"),
    message,
  );
  container.append(form, el("h2", { className: "section-title" }, "Épisodes"), list);

  async function refresh() {
    const episodes = await listEpisodes();
    list.replaceChildren();
    if (episodes.length === 0) {
      list.append(el("p", { className: "muted" }, "Aucun épisode pour le moment."));
      return;
    }
    for (const e of episodes) {
      const voiceStatus = el("span", { className: "muted", role: "status" }, "Voix off : vérification…");
      const picker = el("input", { type: "file", accept: ".wav,.flac,.mp3,.ogg", hidden: true });
      const button = el("button", { type: "button", className: "btn" }, "Importer la voix off");
      const segOutput = el("span", { className: "muted", role: "status" });
      const segButton = el("button", { type: "button", className: "btn", hidden: true }, "Segmenter la voix off");
      segButton.addEventListener("click", () => runSegmentation(e.id, segOutput, segButton));
      button.addEventListener("click", () => picker.click());
      picker.addEventListener("change", async () => {
        if (!picker.files[0]) return;
        voiceStatus.textContent = "Import en cours…";
        try {
          const media = await uploadVoiceOff(e.id, picker.files[0]);
          voiceStatus.textContent = `Voix off : ${media.original_filename} (${formatSize(media.size_bytes)})`;
          button.hidden = true;
          segButton.hidden = false;
        } catch (error) {
          voiceStatus.textContent = error.message;
        }
        picker.value = "";
      });
      listMedia(e.id).then((items) => {
        const voice = items.find((m) => m.role === "voice_off");
        voiceStatus.textContent = voice
          ? `Voix off : ${voice.original_filename} (${formatSize(voice.size_bytes)})`
          : "Aucune voix off importée.";
        button.hidden = Boolean(voice);
        segButton.hidden = !voice;
      }).catch(() => { voiceStatus.textContent = "Médias indisponibles."; });
      list.append(el("div", { className: "row" },
        el("strong", {}, e.title),
        el("span", { className: "muted" }, `Brouillon · modifié le ${new Date(e.updated_at).toLocaleString("fr-FR")}`),
        voiceStatus, button, picker, segButton, segOutput));
    }
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    message.textContent = "";
    try {
      await createEpisode(input.value, select.value);
      input.value = "";
      await refresh();
    } catch (error) {
      message.textContent = error.message;
    }
  });

  try {
    for (const p of await listProfiles()) select.append(el("option", { value: p.id }, p.name));
    await refresh();
  } catch (error) {
    message.textContent = `Chargement impossible : ${error.message}`;
  }
}
