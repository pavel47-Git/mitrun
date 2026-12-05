/**
 * MITRUN — point d'entrée JavaScript (modules natifs, sans framework).
 * Chargé avec le jeton CSP de la page.
 */

import { initBackButton } from "./modules/back.js";
import { initBannerShades } from "./modules/banner-shade.js";
import { initBackoffice } from "./modules/backoffice.js";
import { initBooking } from "./modules/booking.js";
import { initCarousels } from "./modules/carousels.js";
import { initCart, openCartDrawer } from "./modules/cart.js";
import { initViz } from "./modules/charts.js";
import { initChat } from "./modules/chat.js";
import { initCheckout } from "./modules/checkout.js";
import { initComposer } from "./modules/composer.js";
import { initContact } from "./modules/contact.js";
import { initCroppers } from "./modules/cropper.js";
import { initEventStacks } from "./modules/event-stack.js";
import { initFeed, initFeedEvents } from "./modules/feed.js";
import { initMembers, openLogin } from "./modules/members.js";
import { closeModal, initModals, openModal, openRemote } from "./modules/modal.js";
import { initCounters, initReveal, initSvgMotion } from "./modules/motion.js";
import { initNav } from "./modules/nav.js";
import { initNotifications } from "./modules/notifications.js";
import { initOfferForm } from "./modules/offer-form.js";
import { initPasswords } from "./modules/password.js";
import { initPayRings } from "./modules/pay-ring.js";
import { initProApply } from "./modules/pro-apply.js";
import { initDisciplinePickers } from "./modules/disciplines.js";
import { initProStats } from "./modules/pro-stats.js";
import { initProducts } from "./modules/products.js";
import { initQuickDock } from "./modules/quick-dock.js";
import { initSearch } from "./modules/search.js";
import { initSelects } from "./modules/select.js";
import { initStories } from "./modules/stories.js";
import { initStoryEditor } from "./modules/story-editor.js";
import { applyTheme, currentTheme, initTheme } from "./modules/theme.js";
import { initToasts, toast } from "./modules/toast.js";

// Les animations d'apparition ne s'appliquent que si le JavaScript tourne.
document.documentElement.classList.add("js");

/** Active les composants d'un fragment de page (page entière ou contenu d'une fenêtre). */
function enhance(root = document) {
  initSelects(root);
  initPasswords(root);
  initCroppers(root);
  initProApply(root);
  initDisciplinePickers(root);
  initCheckout(root);
  initBooking(root);
  initOfferForm(root);
  initProducts(root);
  initFeed(root);
  initCarousels(root);
  initEventStacks(root);
  initPayRings(root);
  initComposer(root);
  initReveal(root);
  initCounters(root);
  initSvgMotion(root);
  initBannerShades(root);
}

window.Mitrun = Object.assign(window.Mitrun || {}, {
  toast,
  openModal,
  closeModal,
  openRemote,
  openLogin,
  openCartDrawer,
  enhance,
  theme: { current: currentTheme, apply: applyTheme },
});

initTheme();
initNav();
initToasts();
initModals({ onContent: enhance });
initMembers();
initNotifications();
initQuickDock();
initCart();
initFeedEvents({ onFragment: enhance });
initStories();
initStoryEditor();
initChat();
initSearch({ onFragment: enhance });
initContact();
initProStats();
initBackoffice();
initViz();
initBackButton();
enhance(document);
