// Écran Profils de podcast : présentation du profil 01 et de ses contraintes.

import { listProfiles, getProfile } from "../api.js";
import { el, clear, errorBox } from "../format.js";

export async function renderProfiles(container) {
  clear(container);
  const grid = el("div", { className: "profiles-grid" });
  container.append(grid);
  try {
    const profiles = await listProfiles();
    for (const profile of profiles) {
      grid.append(await profileCard(profile));
    }
  } catch (error) {
    container.append(errorBox(`Chargement impossible : ${error.message}`));
  }
}

async function profileCard(profile) {
  const card = el("section", { className: "card profile-card" });
  card.append(
    el("h2", {}, profile.name),
    el("span", { className: "badge badge-completed" }, "Spécifié"),
  );
  try {
    const detail = await getProfile(profile.id);
    card.append(el("p", { className: "profile-description" }, detail.description));

    const mediaTitle = el("h3", {}, "Médias attendus");
    card.append(mediaTitle);
    for (const media of detail.expected_media ?? []) {
      card.append(el("div", { className: "profile-media" },
        el("strong", {}, media.label),
        el("span", { className: "badge badge-warning" }, media.required === "oui" ? "Obligatoire" : media.required),
        el("p", { className: "muted" }, media.detail),
      ));
    }

    const constraintsTitle = el("h3", {}, "Contraintes de montage");
    card.append(constraintsTitle);
    const list = el("ul", { className: "profile-constraints" });
    for (const constraint of detail.constraints ?? []) {
      list.append(el("li", {}, constraint));
    }
    card.append(list);
  } catch (error) {
    card.append(errorBox(error.message));
  }
  return card;
}
