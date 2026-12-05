/**
 * Fenêtre « Publier » ([data-composer]) : photos et vidéos par glisser-déposer
 * ou sélection, aperçu immédiat, retrait d'un fichier, 10 au maximum ; choix
 * « Offre pro » qui affiche la liste des produits, espaces et forfaits.
 *
 * Formulaire de story ([data-story-form]) : aperçu de la photo, de la vidéo
 * (30 s au maximum, contrôlé aussi par le serveur) ou du texte sur son fond.
 */

import { toast } from "./toast.js";

const MAX_FILES = 10;
const MAX_IMAGE = 5 * 1024 * 1024;
const MAX_VIDEO = 30 * 1024 * 1024;
const MAX_STORY_SECONDS = 30.5;
const TEXT_MAX = 3000;

function acceptable(file) {
  if (file.type.startsWith("image/")) {
    if (file.size > MAX_IMAGE) return `« ${file.name} » dépasse 5 Mo.`;
    return "";
  }
  if (file.type.startsWith("video/")) {
    if (file.size > MAX_VIDEO) return `« ${file.name} » dépasse 30 Mo.`;
    return "";
  }
  return `« ${file.name} » n'est ni une photo ni une vidéo.`;
}

function setupComposer(form) {
  if (form.dataset.composerReady) return;
  form.dataset.composerReady = "1";
  const input = form.querySelector("input[data-composer-input]");
  const drop = form.querySelector("[data-composer-drop]");
  const previews = form.querySelector("[data-composer-previews]");
  const textarea = form.querySelector("textarea");
  const counter = form.querySelector("[data-composer-count]");
  const link = form.querySelector("[data-composer-link]");
  let files = [];

  const sync = () => {
    const transfer = new DataTransfer();
    files.forEach((file) => transfer.items.add(file));
    input.files = transfer.files;
    previews.querySelectorAll("img, video").forEach((node) => URL.revokeObjectURL(node.src));
    previews.innerHTML = "";
    files.forEach((file, index) => {
      const item = document.createElement("li");
      item.className = "composer__preview";
      const isVideo = file.type.startsWith("video/");
      const media = document.createElement(isVideo ? "video" : "img");
      media.src = URL.createObjectURL(file);
      if (isVideo) {
        media.muted = true;
        media.playsInline = true;
        media.preload = "metadata";
      } else {
        media.alt = file.name;
      }
      const remove = document.createElement("button");
      remove.type = "button";
      remove.className = "icon-btn composer__preview-remove";
      remove.setAttribute("aria-label", `Retirer ${file.name}`);
      remove.textContent = "×";
      remove.addEventListener("click", () => {
        files.splice(index, 1);
        sync();
      });
      item.append(media, remove);
      if (isVideo) {
        const badge = document.createElement("span");
        badge.className = "composer__preview-badge";
        badge.textContent = "Vidéo";
        item.append(badge);
      }
      previews.append(item);
    });
  };

  const add = (list) => {
    for (const file of list) {
      const problem = acceptable(file);
      if (problem) {
        toast(problem, "error");
        continue;
      }
      if (files.length >= MAX_FILES) {
        toast(`${MAX_FILES} photos ou vidéos au maximum.`, "error");
        break;
      }
      files.push(file);
    }
    sync();
  };

  if (input && drop) {
    input.addEventListener("change", () => add([...input.files]));
    ["dragenter", "dragover"].forEach((type) =>
      drop.addEventListener(type, (event) => {
        event.preventDefault();
        drop.classList.add("is-over");
      }),
    );
    ["dragleave", "drop"].forEach((type) =>
      drop.addEventListener(type, (event) => {
        event.preventDefault();
        drop.classList.remove("is-over");
      }),
    );
    drop.addEventListener("drop", (event) => add([...(event.dataTransfer?.files || [])]));
  }

  if (textarea && counter) {
    const count = () => {
      counter.textContent = String(textarea.value.length);
      counter.parentElement.classList.toggle("is-over", textarea.value.length > TEXT_MAX);
    };
    textarea.addEventListener("input", count);
    count();
  }

  if (link) {
    const toggle = () => {
      const kind = form.querySelector('input[name="kind"]:checked');
      link.hidden = !kind || kind.value !== "offer";
    };
    form.querySelectorAll('input[name="kind"]').forEach((radio) => radio.addEventListener("change", toggle));
    toggle();
  }
}

function setupStoryForm(form) {
  if (form.dataset.storyReady) return;
  form.dataset.storyReady = "1";
  const preview = form.querySelector("[data-story-preview]");
  const img = form.querySelector("[data-story-preview-img]");
  const video = form.querySelector("[data-story-preview-video]");
  const text = form.querySelector("[data-story-preview-text]");
  const input = form.querySelector("input[data-story-input]");
  const textarea = form.querySelector("textarea[data-story-text]");
  const mediaField = form.querySelector("[data-story-media-field]");
  const textField = form.querySelector("[data-story-text-field]");
  const pickLabel = form.querySelector("[data-story-pick-label]");
  const pickName = form.querySelector("[data-story-pick-name]");
  const pickHelp = pickName ? pickName.textContent : "";
  let hasMedia = false;

  // Le grand bouton dit ce qui est choisi : « Changer… » + nom du fichier.
  const showPicked = (file) => {
    if (pickLabel) pickLabel.textContent = file ? "Changer de photo / vidéo" : "Choisir ou prendre une photo / vidéo";
    if (pickName) pickName.textContent = file ? file.name : pickHelp;
  };

  const setBackground = () => {
    const chosen = form.querySelector('input[name="background"]:checked');
    [...preview.classList].filter((name) => name.startsWith("story-bg--")).forEach((name) => preview.classList.remove(name));
    preview.classList.add(`story-bg--${chosen ? chosen.value : "vert"}`);
  };

  const setKind = () => {
    const kind = form.querySelector('input[name="kind"]:checked')?.value || "photo";
    const isText = kind === "text";
    mediaField.hidden = isText;
    textField.hidden = !isText;
    preview.classList.toggle("is-text", isText);
    preview.classList.toggle("is-media", !isText && hasMedia);
    img.hidden = isText || !hasMedia || !img.src;
    video.hidden = isText || !hasMedia || !video.src;
    if (isText) video.pause();
    else if (!video.hidden) video.play().catch(() => {});
  };

  const clearMedia = () => {
    [img, video].forEach((node) => {
      if (node.src) URL.revokeObjectURL(node.src);
      node.removeAttribute("src");
      node.hidden = true;
    });
    hasMedia = false;
  };

  input?.addEventListener("change", () => {
    clearMedia();
    const file = input.files[0];
    showPicked(null);
    if (!file) {
      setKind();
      return;
    }
    const problem = acceptable(file);
    if (problem) {
      toast(problem, "error");
      input.value = "";
      setKind();
      return;
    }
    showPicked(file);
    const url = URL.createObjectURL(file);
    if (file.type.startsWith("video/")) {
      video.src = url;
      video.addEventListener(
        "loadedmetadata",
        () => {
          if (video.duration > MAX_STORY_SECONDS) {
            toast(`Vidéo trop longue (${Math.round(video.duration)} s) : 30 secondes au maximum.`, "error");
            input.value = "";
            clearMedia();
            showPicked(null);
          }
          setKind();
        },
        { once: true },
      );
    } else {
      img.src = url;
    }
    hasMedia = true;
    setKind();
  });

  textarea?.addEventListener("input", () => {
    text.textContent = textarea.value.trim() || "Ton message ici";
  });
  form.querySelectorAll('input[name="kind"]').forEach((radio) => radio.addEventListener("change", setKind));
  form.querySelectorAll('input[name="background"]').forEach((radio) => radio.addEventListener("change", setBackground));
  setBackground();
  setKind();
}

export function initComposer(root = document) {
  root.querySelectorAll?.("form[data-composer]").forEach(setupComposer);
  root.querySelectorAll?.("form[data-story-form]").forEach(setupStoryForm);
}
