// Cosmetic rules only, scoped to the main document. No playback controls,
// playback responses, dialogs, ad timers or site scripts are modified.
(() => {
  "use strict";
  if (window.top !== window) return;
  const domain = location.hostname.toLowerCase().replace(/\.$/, "");
  if (!__COSMETIC_HOSTS__.includes(domain)) return;
  const matches = d => domain === d || domain.endsWith("." + d);
  const selectors = matches("youtube.com") || matches("youtube-nocookie.com") ? [
    "ytd-ad-slot-renderer",
    "ytd-rich-item-renderer:has(> #content > ytd-ad-slot-renderer)",
    "ytd-rich-item-renderer:has(> ytd-ad-slot-renderer)",
    "ytd-promoted-video-renderer",
    "ytd-promoted-sparkles-web-renderer",
    "ytd-in-feed-ad-layout-renderer",
    "ytd-display-ad-renderer",
    "ytd-banner-promo-renderer",
    "ytd-search-pyv-renderer",
    "ytd-companion-slot-renderer",
    "#masthead-ad",
    "ytm-promoted-video-renderer",
    "ytm-ad-slot-renderer",
    "ytm-display-ad-renderer"
  ] : matches("twitch.tv") ? [
    ".stream-display-ad__wrapper",
    '[data-test-selector="sda-wrapper"]',
    '[data-a-target="stream-display-ad"]'
  ] : [];
  if (!selectors.length) return;
  function apply() {
    if (!document.head) return false;
    const rules = document.createElement("style");
    rules.textContent = selectors.join(",\n") + "{display:none!important}";
    document.head.appendChild(rules);
    return true;
  }
  if (!apply()) {
    // The head is usually created just after document creation. Apply before
    // the first layout and let the browser match dynamically inserted slots.
    const watcher = new MutationObserver(() => { if (apply()) watcher.disconnect(); });
    watcher.observe(document, {subtree: true, childList: true});
    document.addEventListener("DOMContentLoaded", () => watcher.disconnect(), {once:true});
  }
})();
