// A content filter for explicit advertising slots in the first watch-page
// document. It never edits media, network replies, player state, consent,
// authentication, warnings, playback events or analytics.
(() => {
  "use strict";
  if (window !== window.top || location.pathname !== "/watch") return;
  const host = location.hostname.toLowerCase().replace(/\.$/, "");
  if (!__VIDEO_HOSTS__.includes(host)) return;
  const id = new URL(location.href).searchParams.get("v");
  if (!id) return;
  function filterSlots() {
    const entry = globalThis.ytInitialPlayerResponse;
    if (!entry || entry.videoDetails?.videoId !== id) return false;
    if (entry.playabilityStatus?.status !== "OK") return true;
    for (const key of ["adPlacements", "playerAds", "adSlots"]) {
      const list = entry[key];
      if (Array.isArray(list) && !Object.isFrozen(list)) list.length = 0;
    }
    return true;
  }
  if (filterSlots()) return;
  const observer = new MutationObserver(() => {
    if (filterSlots()) observer.disconnect();
  });
  observer.observe(document, {subtree: true, childList: true});
  document.addEventListener("DOMContentLoaded", () => {
    observer.disconnect();
    filterSlots();
  }, {once:true});
})();
