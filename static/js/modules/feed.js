/**
 * Fil et publications :
 * - [data-infinite="url"] : la page suivante se charge à l'approche du bas ;
 * - form[data-like] : j'aime d'une publication ou d'un commentaire, sans recharger ;
 * - [data-comments-toggle="url"] : ouvre les commentaires sous la carte ;
 * - form[data-comment-form] : commentaire ou réponse ciblée ([data-reply]) ;
 * - form[data-comment-delete] : suppression après confirmation ;
 * - [data-profile-tabs] : onglets du profil chargés sans recharger la page ;
 * - textarea[data-autogrow] : hauteur ajustée au texte.
 */

import { fetchJSON, request } from "./http.js";
import { openRemote } from "./modal.js";
import { toast } from "./toast.js";

let observer = null;
let enhanceFragment = () => {};

function withFragment(url) {
  return url + (url.includes("?") ? "&" : "?") + "fragment=1";
}

async function loadMore(sentinel) {
  if (sentinel.dataset.loading) return;
  sentinel.dataset.loading = "1";
  sentinel.classList.add("is-loading");
  try {
    const response = await request(withFragment(sentinel.dataset.infinite));
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const html = await response.text();
    const holder = document.createElement("div");
    holder.innerHTML = html;
    const parent = sentinel.parentElement;
    const nodes = [...holder.childNodes];
    sentinel.replaceWith(...nodes);
    nodes.forEach((node) => {
      if (node.nodeType === Node.ELEMENT_NODE) enhanceFragment(node);
    });
    observeSentinels(parent);
  } catch {
    sentinel.classList.remove("is-loading");
    delete sentinel.dataset.loading;
  }
}

function observeSentinels(root = document) {
  const sentinels = root.querySelectorAll ? root.querySelectorAll("[data-infinite]") : [];
  if (!("IntersectionObserver" in window)) return;
  if (!observer) {
    observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            observer.unobserve(entry.target);
            loadMore(entry.target);
          }
        });
      },
      { rootMargin: "600px 0px" },
    );
  }
  sentinels.forEach((sentinel) => {
    if (!sentinel.dataset.observed) {
      sentinel.dataset.observed = "1";
      observer.observe(sentinel);
    }
  });
}

function autogrow(textarea) {
  textarea.style.height = "auto";
  textarea.style.height = `${Math.min(textarea.scrollHeight, 320)}px`;
}

function setLike(form, liked, count) {
  const button = form.querySelector("button");
  button.classList.toggle("is-on", liked);
  button.setAttribute("aria-pressed", String(liked));
  const counter = form.querySelector("[data-like-count]");
  if (counter) {
    counter.textContent = String(count);
    if (form.hasAttribute("data-like-small")) counter.hidden = count <= 0;
  }
}

async function submitLike(form) {
  const button = form.querySelector("button");
  if (button.disabled) return;
  const wasLiked = button.getAttribute("aria-pressed") === "true";
  const counter = form.querySelector("[data-like-count]");
  const before = Number(counter ? counter.textContent : 0) || 0;
  setLike(form, !wasLiked, Math.max(0, before + (wasLiked ? -1 : 1)));
  button.disabled = true;
  try {
    const { ok, status, data } = await fetchJSON(form.action, { method: "POST", body: new FormData(form) });
    if (status === 401 && data && data.login_url) {
      setLike(form, wasLiked, before);
      openRemote(data.login_url);
      return;
    }
    if (!ok || !data) throw new Error("refus");
    setLike(form, data.liked, data.count);
  } catch {
    setLike(form, wasLiked, before);
    toast("Action impossible pour le moment.", "error");
  } finally {
    button.disabled = false;
  }
}

function updateCommentCounts(scope, count) {
  const area = scope.closest(".post-card") || document;
  area.querySelectorAll("[data-comment-count]").forEach((node) => (node.textContent = String(count)));
  if (area !== document && document.querySelector(".post-page")) {
    document.querySelectorAll("[data-comment-count]").forEach((node) => (node.textContent = String(count)));
  }
}

async function toggleComments(button) {
  const card = button.closest(".post-card");
  const panel = card && card.querySelector("[data-comments-panel]");
  if (!panel) return;
  const open = panel.hidden;
  panel.hidden = !open;
  button.setAttribute("aria-expanded", String(open));
  if (!open || panel.dataset.loaded) {
    if (open) panel.querySelector("textarea")?.focus();
    return;
  }
  panel.innerHTML = '<div class="feed-more is-loading"></div>';
  try {
    const response = await request(button.dataset.commentsToggle);
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    panel.innerHTML = await response.text();
    panel.dataset.loaded = "1";
    enhanceFragment(panel);
    panel.querySelector("textarea")?.focus();
  } catch {
    panel.innerHTML = '<p class="comments__empty">Impossible de charger les commentaires.</p>';
  }
}

function resetReply(form) {
  const input = form.querySelector("[data-reply-input]");
  const banner = form.querySelector("[data-reply-banner]");
  if (input) input.value = "";
  if (banner) banner.hidden = true;
}

function startReply(button) {
  const scope = button.closest("[data-comments]") || document;
  const form = scope.querySelector("form[data-comment-form]");
  if (!form) return;
  form.querySelector("[data-reply-input]").value = button.dataset.reply;
  const banner = form.querySelector("[data-reply-banner]");
  banner.querySelector("[data-reply-name]").textContent = `@${button.dataset.replyAuthor}`;
  banner.hidden = false;
  const textarea = form.querySelector("textarea");
  const mention = `@${button.dataset.replyAuthor} `;
  if (!textarea.value.startsWith(mention)) textarea.value = mention + textarea.value;
  textarea.focus();
  textarea.setSelectionRange(textarea.value.length, textarea.value.length);
  autogrow(textarea);
}

async function submitComment(form) {
  const button = form.querySelector('[type="submit"]');
  const textarea = form.querySelector("textarea");
  if (!textarea.value.trim()) {
    textarea.focus();
    return;
  }
  button.disabled = true;
  try {
    const { ok, status, data } = await fetchJSON(form.action, { method: "POST", body: new FormData(form) });
    if (status === 401 && data && data.login_url) {
      openRemote(data.login_url);
      return;
    }
    if (!ok || !data) {
      toast((data && data.error) || "Commentaire impossible pour le moment.", "error");
      return;
    }
    const scope = form.closest("[data-comments]");
    const holder = document.createElement("div");
    holder.innerHTML = data.html.trim();
    const comment = holder.firstElementChild;
    const target = data.parent
      ? scope.querySelector(`[data-replies="${data.parent}"]`)
      : scope.querySelector("[data-comment-list]");
    scope.querySelector("[data-comments-empty]")?.remove();
    target.append(comment);
    enhanceFragment(comment);
    comment.scrollIntoView({ block: "nearest", behavior: "smooth" });
    textarea.value = "";
    autogrow(textarea);
    resetReply(form);
    updateCommentCounts(form, data.count);
  } catch {
    toast("Connexion impossible. Vérifie ton réseau.", "error");
  } finally {
    button.disabled = false;
  }
}

async function deleteComment(form) {
  if (!window.confirm("Supprimer ce commentaire ? Ses réponses seront aussi supprimées.")) return;
  try {
    const { ok, data } = await fetchJSON(form.action, { method: "POST", body: new FormData(form) });
    if (!ok || !data) {
      toast((data && data.error) || "Suppression impossible.", "error");
      return;
    }
    const comment = form.closest(".comment");
    updateCommentCounts(form, data.count);
    comment.remove();
    toast("Commentaire supprimé.", "info");
  } catch {
    toast("Connexion impossible. Vérifie ton réseau.", "error");
  }
}

async function switchProfileTab(link) {
  const nav = link.closest("[data-profile-tabs]");
  const panel = nav.parentElement.querySelector("[data-profile-panel]");
  nav.querySelectorAll("a").forEach((item) => {
    item.classList.toggle("is-active", item === link);
    if (item === link) item.setAttribute("aria-current", "page");
    else item.removeAttribute("aria-current");
  });
  panel.classList.add("is-loading");
  try {
    const response = await request(link.dataset.tabUrl);
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    panel.innerHTML = await response.text();
    enhanceFragment(panel);
    const url = new URL(link.href, window.location.href);
    window.history.replaceState({}, "", url.pathname + url.search + "#publications");
  } catch {
    window.location.assign(link.href);
  } finally {
    panel.classList.remove("is-loading");
  }
}

export function initFeed(root = document) {
  observeSentinels(root);
  root.querySelectorAll?.("textarea[data-autogrow]").forEach((textarea) => {
    if (textarea.dataset.autogrowReady) return;
    textarea.dataset.autogrowReady = "1";
    textarea.addEventListener("input", () => autogrow(textarea));
  });
}

export function initFeedEvents({ onFragment } = {}) {
  if (typeof onFragment === "function") enhanceFragment = onFragment;

  document.addEventListener("submit", (event) => {
    const form = event.target;
    if (!(form instanceof HTMLFormElement)) return;
    if (form.matches("[data-like]")) {
      event.preventDefault();
      if (document.body.dataset.auth === "1") submitLike(form);
    } else if (form.matches("[data-comment-form]")) {
      event.preventDefault();
      submitComment(form);
    } else if (form.matches("[data-comment-delete]")) {
      event.preventDefault();
      deleteComment(form);
    }
  });

  document.addEventListener("click", (event) => {
    const toggle = event.target.closest("[data-comments-toggle]");
    if (toggle) {
      event.preventDefault();
      toggleComments(toggle);
      return;
    }
    const reply = event.target.closest("[data-reply]");
    if (reply && document.body.dataset.auth === "1") {
      event.preventDefault();
      startReply(reply);
      return;
    }
    const cancel = event.target.closest("[data-reply-cancel]");
    if (cancel) {
      resetReply(cancel.closest("form"));
      return;
    }
    const more = event.target.closest("[data-clamp-toggle]");
    if (more) {
      more.previousElementSibling?.classList.remove("is-clamped");
      more.remove();
      return;
    }
    const tab = event.target.closest("[data-profile-tabs] a[data-tab-url]");
    if (tab && !event.metaKey && !event.ctrlKey) {
      event.preventDefault();
      switchProfileTab(tab);
    }
  });

  document.addEventListener("keydown", (event) => {
    const textarea = event.target.closest?.("form[data-comment-form] textarea");
    if (textarea && event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      textarea.form.requestSubmit();
    }
  });
}
