// Cosmetic rules for the main document and a reversible audiovisual cover
// for labeled Twitch breaks. No transport, playlist, playback clock or license changes.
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
    ".stream-display-ad__wrapper", ".stream-display-ad__wrapper_squeezeback",
    '[data-test-selector="sda-wrapper"]', '[data-test-selector="sda-iframe"]',
    '[data-a-target="browse-banner-ad-slot"]',
    '[data-a-target="stream-display-ad"]'
  ] : [];
  if (!selectors.length) return;
  function apply() {
    if (!document.head) return false;
    const rules = document.createElement("style");
    // A browser without :has() would otherwise drop every selector in the group.
    rules.textContent = selectors.map(s=>s+"{display:none!important}").join("\n");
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
  if (!matches("twitch.tv")) return;
  // Server-inserted breaks can use the same media and playlist as the live
  // broadcast. Leave the transport and playhead alone. Only cover the marked
  // player and mute its media for the lifetime of a confirmed break.
  const players = '[data-a-target="video-player"],[data-test-selector="video-player"],.video-player,.persistent-player';
  const labels = [
    '[data-a-target="video-ad-countdown"]', '[data-a-target="video-ad-label"]',
    '[data-a-target="video-ad-pod-countdown"]', '[data-a-target="player-overlay-ad-countdown"]',
    '[data-a-target="ad-countdown"]', '[data-test-selector="ad-countdown"]',
    '[data-test-selector="ad-banner-default-text"]', '[data-test-selector="ad-timer-default-text"]',
    'button[aria-label^="Pause Ad" i]', 'button[aria-label^="Unmute Ad" i]',
    'button[aria-label^="Pausar anuncio" i]', 'button[aria-label^="Silenciar anuncio" i]',
    '.ad-break-in-progress'
  ].join(",");
  const message = /\b(?:anuncio|publicidad|ad|advertisement)\s*(?:\(\s*\d{1,2}:[0-5]\d\s*\)|\d+\s+(?:de|of)\s+\d+\b)|\b(?:(?:despu[eé]s de (?:esta|la)|durante la) pausa publicitaria|pausa publicitaria en curso|right after this ad break|commercial break in progress)\b/i;
  const gate = '[role="dialog"],[data-a-target="player-overlay-content-gate"],[data-a-target="player-error-message"]';
  let active = null, bypass = null, frame = 0, checkTimer = 0, suspended = false;
  function rendered(el, root) {
    if (!el || !el.isConnected || !el.getClientRects().length) return false;
    for (let node = el; node && node !== root; node = node.parentElement) {
      const s = getComputedStyle(node);
      if (s.visibility === "hidden" || s.display === "none" || s.opacity === "0") return false;
    }
    return true;
  }
  function evidence(root) {
    // The common case is a normal stream. Reject it before a forced layout.
    if (!root.querySelector(labels) && !message.test(root.textContent || "")) return null;
    if (!rendered(root) || root.querySelector('[data-a-target="chat-scroller"]') ||
        [...root.querySelectorAll(gate)].some(el => rendered(el,root))) return null;
    const label = [...root.querySelectorAll(labels)].find(el => rendered(el,root));
    // Avoid channel descriptions, chat, document titles and hidden ad templates.
    const text = (root.innerText || "").replace(/\s+/g," ");
    if (!label && !message.test(text)) return null;
    const pod = text.match(/\b(?:anuncio|publicidad|ad|advertisement)\s+(\d{1,2})\s+(?:de|of)\s+(\d{1,2})\b/i);
    const clock = label?.innerText?.match(/\b\d{1,2}:[0-5]\d\b/) ||
      text.match(/(?:anuncio|publicidad|ad|advertisement)(?:\s+\d+\s+(?:de|of)\s+\d+)?\s*\(\s*(\d{1,2}:[0-5]\d)\s*\)/i);
    return {timer: clock?.[1] || clock?.[0] || "", pod: pod ? pod[1]+" de "+pod[2] : "",
      more: !!pod && Number(pod[1])<Number(pod[2])};
  }
  // Twitch sometimes keeps the actual live picture above chat, already
  // muted. Enlarge that same element while the main player shows an ad.
  // No extra connection, copying of pixels or change to either media source.
  const companion = ".pbyp-player-instance";
  function returnPicture() {
    const picture = active?.picture;
    if (!picture) return;
    active.picture = null;
    const {video,rules} = picture;
    if (video.getAttribute("popover") === "manual") video.removeAttribute("popover");
    video.removeAttribute("data-mochi-live");
    rules.remove();
    active.cover.removeAttribute("data-picture");
    window.removeEventListener("resize",schedule);
    document.removeEventListener("scroll",schedule,true);
  }
  function showPicture() {
    const {root,cover,picture} = active;
    const video = [...document.querySelectorAll(companion+" video,video"+companion)].find(v=>
      v.showPopover && !root.contains(v) && (v.muted || v.volume===0) && !v.paused && !v.ended &&
      v.readyState>=2 && v.videoWidth && rendered(v) && document.pictureInPictureElement !== v &&
      document.fullscreenElement !== v && (v===picture?.video || !v.hasAttribute("popover")));
    if (picture && picture.video !== video) returnPicture();
    if (!video) return false;
    const {left,top,width,height,right,bottom} = cover.getBoundingClientRect();
    if (width < 340 || height < 175 || left < -1 || top < -1 ||
        right > innerWidth+1 || bottom > innerHeight+1 ||
        document.elementFromPoint(left+width/2,top+height/2) !== cover) {
      returnPicture();
      return false;
    }
    if (!active.picture) {
      const rules = document.createElement("style");
      active.picture = {video,rules};
      document.head.appendChild(rules);
      window.addEventListener("resize",schedule);
      document.addEventListener("scroll",schedule,true);
      video.setAttribute("data-mochi-live","");
      video.setAttribute("popover","manual");
    }
    const css = "video[data-mochi-live]:popover-open{position:fixed!important;inset:auto!important;" +
      "margin:0!important;padding:0!important;border:0!important;transform:none!important;" +
      "pointer-events:none!important;object-fit:contain!important;background:#100c10!important;" +
      "max-width:none!important;max-height:none!important;left:"+left+"px!important;top:"+top+"px!important;" +
      "width:"+width+"px!important;height:"+(height-46)+"px!important}";
    const rules = active.picture.rules;
    if (rules.textContent !== css) rules.textContent = css;
    try {
      if (!video.matches(":popover-open")) video.showPopover();
      const actual = video.getBoundingClientRect();
      if (Math.abs(actual.left-left)<2 && Math.abs(actual.top-top)<2 &&
          Math.abs(actual.width-width)<2 && Math.abs(actual.height-height+46)<2) {
        cover.setAttribute("data-picture","");
        return true;
      }
    } catch { /* A browser or page may refuse a popover. Keep the normal cover. */ }
    returnPicture();
    return false;
  }
  function unmask() {
    if (!active) return;
    returnPicture();
    const {root,cover,mutes,position} = active;
    active = null;
    cover.remove();
    if (position && root.style.position === "relative") {
      if (position.value) root.style.setProperty("position",position.value,position.priority);
      else root.style.removeProperty("position");
    }
    for (const [media,wasMuted] of mutes) {
      if (media.muted && !wasMuted) media.muted = false;
    }
    mutes.clear();
  }
  function mute(media) {
    if (!active || !active.root.contains(media)) return;
    if (!active.mutes.has(media)) active.mutes.set(media,media.muted);
    if (!media.muted) media.muted = true;
  }
  function mask(root) {
    const cover = document.createElement("div");
    cover.setAttribute("data-mochi-break","twitch");
    cover.setAttribute("role","group");
    cover.setAttribute("aria-label","Pausa de Twitch");
    // WebView 83 silently ignores the CSS inset shorthand and would put the
    // notice below the player. Pin every edge explicitly on every platform.
    cover.style.cssText = "all:initial;position:absolute!important;top:0!important;right:0!important;bottom:0!important;left:0!important;z-index:2147483647!important;display:grid!important;place-items:center;overflow:hidden;background:#261725!important;pointer-events:auto!important";
    const box = cover.attachShadow({mode:"open"});
    const style = document.createElement("style");
    style.textContent = ":host([data-picture]) div{display:flex!important;justify-content:center;align-items:center;align-self:end;height:46px!important;font-size:13px!important}:host([data-picture]) span[aria-hidden]{display:none}";
    const pane = document.createElement("div");
    pane.style.cssText = "display:grid;place-items:center;align-content:center;gap:clamp(4px,1.5vh,14px);font:600 16px/1.3 system-ui,sans-serif;background:radial-gradient(ellipse at center,#542b46,#261725 74%);width:100%;height:100%;text-align:center;color:#fff3fa";
    const heart = document.createElement("span");
    heart.setAttribute("aria-hidden","true");
    heart.style.cssText = "color:#ffabc9;font:32px/1 system-ui";
    heart.textContent = "♥";
    const status = document.createElement("span");
    const show = document.createElement("button");
    show.type = "button";
    show.style.cssText = "font:500 13px system-ui;color:#ffd7e8;background:#361a2b;border:1px solid #99627a;border-radius:24px;padding:6px 14px;cursor:pointer";
    show.textContent = "Mostrar reproductor";
    show.addEventListener("click", e => {
      if (!e.isTrusted || active?.cover !== cover) return;
      bypass = {root,path:location.pathname};
      unmask();
    });
    for (const type of ["click","mousedown","mouseup","pointerdown","pointerup","dblclick"])
      cover.addEventListener(type,e=>e.stopPropagation());
    pane.append(heart,status,show);
    box.append(style,pane);
    let position = null;
    if (getComputedStyle(root).position === "static") {
      position = {value:root.style.position,priority:root.style.getPropertyPriority("position")};
      root.style.setProperty("position","relative","important");
    }
    active = {root,cover,status,position,mutes:new Map(),path:location.pathname,until:0};
    root.appendChild(cover);
  }
  function check() {
    if (frame) cancelAnimationFrame(frame);
    frame = 0;
    if (suspended) return;
    clearTimeout(checkTimer);
    const seen = new Set();
    let target = null, ad = null;
    for (const media of document.querySelectorAll("video")) {
      if (media.closest(companion)) continue;
      // A banner may be a sibling of the inner video container.
      for (let root = media.closest(players); root && !seen.has(root); root = root.parentElement?.closest(players)) {
        seen.add(root);
        const hint = evidence(root);
        if (hint && media.getClientRects().length) { target = root; ad = hint; break; }
      }
      if (target) break;
    }
    // Between ads the player can replace the countdown over multiple frames.
    // Bridge that gap only on the same playing media in a known ad pod.
    // Never delay a dialog, an error, a channel switch or a user's override.
    if (active && !target && active.more && active.cover.isConnected &&
        active.path === location.pathname && rendered(active.root) &&
        [...active.mutes.keys()].some(m=>m.localName==="video" && !m.paused && active.root.contains(m)) &&
        ![...active.root.querySelectorAll(gate)].some(el=>rendered(el,active.root))) {
      const now = performance.now();
      if (!active.until) active.until = now+180;
      if (now<active.until) {
        checkTimer = setTimeout(check,Math.ceil(active.until-now));
        return;
      }
    }
    if (active && (active.root !== target || !active.cover.isConnected || active.path !== location.pathname)) unmask();
    if (bypass && (bypass.root !== target || bypass.path !== location.pathname)) bypass = null;
    if (target && !bypass) {
      if (!active) mask(target);
      active.until = 0;
      active.more = ad.more;
      target.querySelectorAll("video,audio").forEach(mute);
      const clock = ad.timer ? " · " + ad.timer : "";
      const line = showPicture() ? "Directo sin audio" + clock :
        ad.pod ? "Pausa " + ad.pod + clock :
          "Volvemos al directo" + (ad.timer ? " en " + ad.timer : " en cuanto termine la pausa");
      if (active.status.textContent !== line) active.status.textContent = line;
    }
    // Also notice a badge hidden by an ancestor's CSS rather than removed.
    checkTimer = setTimeout(check,active || bypass ? 250 : 1300);
  }
  function schedule() {
    if (frame || suspended) return;
    // Batch DOM changes before paint. Limit rechecks even if the page repeatedly
    // replaces its controls. A hidden tab may not get animation frames.
    clearTimeout(checkTimer);
    frame = requestAnimationFrame(check);
    checkTimer = setTimeout(check,120);
  }
  const watch = new MutationObserver(records => {
    for (const change of records) {
      const el = change.target.nodeType === 1 ? change.target : change.target.parentElement;
      if (el?.closest(players) || (active && !active.root.isConnected)) { schedule(); return; }
      for (const node of change.addedNodes) {
        if (node.nodeType === 1 && (node.localName === "video" || node.querySelector("video"))) {
          schedule(); return;
        }
      }
    }
  });
  function start() {
    suspended = false;
    watch.observe(document,{childList:true,subtree:true,characterData:true,attributes:true,
      attributeFilter:["hidden","aria-hidden","aria-label","data-a-target","data-test-selector"]});
    schedule();
  }
  document.addEventListener("volumechange",e => {
    if (active && (e.target instanceof HTMLMediaElement)) mute(e.target);
  },true);
  document.addEventListener("playing",schedule,true);
  document.addEventListener("fullscreenchange",schedule);
  window.addEventListener("pagehide",() => {
    suspended = true;
    if (frame) cancelAnimationFrame(frame);
    frame = 0;
    clearTimeout(checkTimer); watch.disconnect(); unmask(); bypass = null;
  });
  window.addEventListener("pageshow",start);
  start();
})();
