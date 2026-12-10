// Composants d'interface partagés : notifications (toasts), modale de
// confirmation des actions destructrices, boutons avec icône.

import { icon } from "./icons.js";

let toastContainer = null;

function ensureToastContainer() {
  if (!toastContainer) {
    toastContainer = document.createElement("div");
    toastContainer.className = "toasts";
    toastContainer.setAttribute("role", "region");
    toastContainer.setAttribute("aria-label", "Notifications");
    document.body.append(toastContainer);
  }
  return toastContainer;
}

export function toast(message, { kind = "info", durationMs = 4500 } = {}) {
  const container = ensureToastContainer();
  const node = document.createElement("div");
  node.className = `toast toast-${kind}`;
  node.setAttribute("role", kind === "error" ? "alert" : "status");
  node.append(icon(kind === "error" ? "error" : kind === "success" ? "check" : kind === "warning" ? "warning" : "info", { size: 18 }));
  node.append(document.createTextNode(message));
  const close = document.createElement("button");
  close.className = "toast-close";
  close.type = "button";
  close.setAttribute("aria-label", "Fermer la notification");
  close.append(icon("close", { size: 14 }));
  close.addEventListener("click", () => node.remove());
  node.append(close);
  container.append(node);
  requestAnimationFrame(() => node.classList.add("is-visible"));
  window.setTimeout(() => {
    node.classList.remove("is-visible");
    window.setTimeout(() => node.remove(), 300);
  }, durationMs);
  return node;
}

// Confirmation accessible des opérations destructrices (remplace window.confirm).
export function confirmDialog({ title, message, confirmLabel = "Confirmer", danger = false }) {
  return new Promise((resolve) => {
    const overlay = document.createElement("div");
    overlay.className = "modal-overlay";
    const box = document.createElement("div");
    box.className = "modal";
    box.setAttribute("role", "dialog");
    box.setAttribute("aria-modal", "true");
    box.setAttribute("aria-label", title);

    const heading = document.createElement("h2");
    heading.textContent = title;
    const text = document.createElement("p");
    text.textContent = message;

    const actions = document.createElement("div");
    actions.className = "modal-actions";
    const cancel = document.createElement("button");
    cancel.className = "btn btn-secondary";
    cancel.type = "button";
    cancel.append(icon("close", { size: 16 }), "Annuler");
    const confirm = document.createElement("button");
    confirm.className = `btn ${danger ? "btn-danger-solid" : "btn-primary"}`;
    confirm.type = "button";
    confirm.append(icon(danger ? "delete" : "check", { size: 16 }), confirmLabel);
    actions.append(cancel, confirm);

    box.append(heading, text, actions);
    overlay.append(box);
    document.body.append(overlay);

    const close = (result) => {
      overlay.remove();
      document.removeEventListener("keydown", onKey);
      resolve(result);
    };
    const onKey = (event) => {
      if (event.key === "Escape") close(false);
    };
    overlay.addEventListener("click", (event) => {
      if (event.target === overlay) close(false);
    });
    cancel.addEventListener("click", () => close(false));
    confirm.addEventListener("click", () => close(true));
    document.addEventListener("keydown", onKey);
    confirm.focus();
  });
}

// Bouton avec icône cohérente ; libellé toujours visible sauf pour les
// actions évidentes (accepte uniquement les icônes de la bibliothèque).
export function iconButton(name, label, { className = "btn btn-secondary", type = "button", tooltip = null } = {}) {
  const button = document.createElement("button");
  button.type = type;
  button.className = className;
  button.append(icon(name, { size: 16 }));
  if (label) button.append(document.createTextNode(label));
  const tip = tooltip ?? (label ? null : label);
  if (tip) button.setAttribute("title", tip);
  if (!label && !tip) button.setAttribute("aria-label", name);
  return button;
}

// Bouton d'action en cours d'exécution : désactivé avec libellé visible.
export function setBusy(button, busyText, busy = true) {
  if (busy) {
    if (!button.dataset.originalContent) button.dataset.originalContent = button.innerHTML;
    button.replaceChildren(icon("refresh", { size: 16 }), busyText);
    button.classList.add("is-busy");
    button.disabled = true;
  } else {
    if (button.dataset.originalContent) button.innerHTML = button.dataset.originalContent;
    button.classList.remove("is-busy");
    button.disabled = false;
  }
}
