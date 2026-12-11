// Écran Profils de podcast : présentation du profil 01 et de ses contraintes.

import { listProfiles, getProfile } from "../api.js";
import { el, errorBox } from "../format.js";
import { icon } from "../icons.js";

export async function renderProfiles(container) {
  clearScreen(container);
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
    el("h2", {}, icon("tune", { size: 20 }), profile.name),
    el("span", { className: "badge badge-completed" }, icon("check", { size: 13 }), "Spécifié"),
  );
  try {
    const detail = await getProfile(profile.id);
    card.append(el("p", { className: "profile-description" }, detail.description));

    const mediaTitle = el("h3", {}, icon("library", { size: 16 }), "Médias attendus");
    card.append(mediaTitle);
    for (const media of detail.expected_media ?? []) {
      const iconMap = { voice_off: "mic", song: "music", opening_jingle: "wave", ending_jingle: "wave", dedicated_bed: "music" };
      card.append(el("div", { className: "profile-media" },
        el("div", { className: "profile-media-head" },
          el("strong", { className: "slot-label" },
            icon(iconMap[media.role] ?? "music", { size: 15 }), media.label),
          el("span", { className: `badge ${media.required === "oui" ? "badge-warning" : ""}` },
            media.required === "oui" ? "Obligatoire" : media.required),
        ),
        el("p", { className: "muted" }, media.detail),
      ));
    }

    const constraintsTitle = el("h3", {}, icon("check", { size: 16 }), "Contraintes de montage");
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

function clearScreen(container) {
  container.replaceChildren();
}
