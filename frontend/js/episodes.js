import { createEpisode, listEpisodes, listProfiles } from "./api.js";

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
      list.append(el("div", { className: "row" },
        el("strong", {}, e.title),
        el("span", { className: "muted" }, `Brouillon · modifié le ${new Date(e.updated_at).toLocaleString("fr-FR")}`)));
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
