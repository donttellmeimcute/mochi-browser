// WKWebView test code, injected only in the temporary simulator project.
// No page text, account identifiers, screenshots or stream URLs leave the view.
return (() => {
  const host = location.hostname.toLowerCase();
  const isYT = service === "youtube";
  const page = document.body?.innerText?.slice(0, 9000) || "";
  const visible = el => {
    if (!el) return false;
    const r = el.getBoundingClientRect();
    const s = getComputedStyle(el);
    return r.width > 0 && r.height > 0 && r.top < innerHeight && r.bottom > 0 &&
      r.left < innerWidth && r.right > 0 && s.display !== "none" &&
      s.visibility !== "hidden" && s.opacity !== "0";
  };
  const any = css => Array.from(document.querySelectorAll(css)).some(visible);
  const blank = outcome => ({outcome, time:0, duration:0, frames:0, decoded:0, width:0, ended:false, live:false,
    indefinite:false, edge:-1, currentBroadcast:false, presented:0});
  if (["consent.youtube.com","consent.google.com"].includes(host)) return blank("consent");
  if (["accounts.google.com", "id.twitch.tv"].includes(host)) return blank("authentication");
  const target = isYT ?
    ["www.youtube.com", "m.youtube.com", "youtube.com"].includes(host) &&
      location.pathname === "/watch" && new URL(location.href).searchParams.get("v") === key :
    ["www.twitch.tv", "twitch.tv", "m.twitch.tv"].includes(host) &&
    location.pathname.toLowerCase().replace(/\/$/, "") === "/" + key;
  if (!target) return blank("navigation");
  // Inspect visible dialogs separately. Long feeds can place a late message
  // beyond the body sample. Return only the category to the test harness.
  const dialogs = Array.from(document.querySelectorAll(
    '[role="dialog"],[role="alertdialog"],dialog[open],ytd-enforcement-message-view-model,ytm-enforcement-message-view-model'
  )).filter(visible).slice(0,4).map(el => el.innerText?.slice(0,1500) || "").join("\n");
  const body = page + "\n" + dialogs;
  if (/confirm you.re not a bot|unusual traffic|(?:verifica|demuestra|confirmar?) que no eres un (?:robot|bot)|verify you are human/i.test(body) ||
      any('iframe[src*="recaptcha"],iframe[src*="hcaptcha"]')) return blank("verification");
  if (/before you continue to youtube|antes de (continuar|ir) (a|en) youtube/i.test(body)) return blank("consent");
  const notice = body.replace(/\s+/g," ");
  if (/ad blockers (?:are not allowed|aren.t allowed|violate)|disable your ad blocker|desactiva (tu |el )?bloqueador|bloqueadores de anuncios (no están|infringen)|no se permiten (?:los )?bloqueadores de anuncios/i.test(notice) ||
      /(?:video )?player (?:will be|is) blocked (?:after|in) (?:[1-9]|one|two|three) (?:more )?videos?\b/i.test(notice) ||
      /reproductor(?: de v[ií]deos?)? (?:se bloqueará|quedará bloqueado) (?:después de|tras|en) (?:ver )?(?:[1-9]|un|dos|tres) v[ií]deos?\b/i.test(notice))
    return blank("warning");
  if (any(isYT ?
    ".ad-showing,.ad-interrupting,.ytp-ad-player-overlay,.ytp-ad-skip-button-container,.ytp-ad-preview-container,.ytp-ad-badge,.ytp-ad-text,.ytp-ad-skip-button,.ytp-skip-ad-button,ytm-ad-player-overlay-renderer" :
    '[data-a-target="video-ad-label"],[data-a-target="player-overlay-ad-countdown"],[data-test-selector="ad-countdown"],[data-a-target="video-ad-countdown"],[data-a-target="ad-countdown"],[data-a-target="video-ad-pod-countdown"],[data-test-selector="ad-banner-default-text"],[data-test-selector="ad-timer-default-text"],.ad-break-in-progress') ||
    (!isYT && /despu[eé]s de (?:esta|la) pausa publicitaria|right after this ad break|\b(?:ad|anuncio|publicidad|advertisement)\s*\(\s*\d{1,2}:\d{2}\s*\)/i.test(body.replace(/\s+/g," "))) ||
    /\b(?:ad|anuncio|publicidad)\s+\(?[1-9]\s+(?:of|de)\s+[1-9]|commercial break in progress|pausa publicitaria en curso/i.test(body) ||
    /^(?:advertisement|ad|anuncio|publicidad)\s*[·•\-–:]?\s*\(?\d{1,2}:\d{2}\)?\s*$/im.test(body))
    return blank("ad");
  if (/this channel is (currently )?offline|este canal está desconectado|stream has ended|transmisión ha finalizado/i.test(body))
    return blank("offline");
  if (/this video is unavailable|video unavailable|este video no está disponible|error #\d{3,5}|your browser is not currently supported/i.test(body))
    return blank("unavailable");
  const videos = Array.from(document.querySelectorAll("video")).filter(visible);
  const v = videos.sort((a,b) => b.clientWidth * b.clientHeight - a.clientWidth * a.clientHeight)[0];
  if (!v || (!v.currentSrc && !v.src && !v.readyState)) return blank("noPlayer");
  if (v.error) return blank("mediaError");
  if (start && v.paused && !v.ended) {
    // One ordinary muted play request. Do not change the timeline, ad controls
    // or browser playback settings, or retry a refused request.
    v.muted = true;
    v.play().catch(() => {});
  }
  const live = !isYT && (any('[data-a-target="live-indicator"],[data-a-target="player-overlay-live-indicator"],[data-test-selector="live-indicator"]') ||
    /^(LIVE|EN VIVO|EN DIRECTO)\s*$/im.test(body.slice(0,1500)));
  // Track one frame per observation at most. This WeakMap lives in WKWebView's
  // isolated test world and never contains source URLs or frame contents.
  let presented = 0;
  if (typeof v.requestVideoFrameCallback === "function") {
    const frames = globalThis.mochiTestFrames ??= new WeakMap();
    if (!frames.has(v)) frames.set(v, {count:0, pending:false});
    const state = frames.get(v);
    presented = state.count;
    if (!state.pending && !v.ended) {
      state.pending = true;
      v.requestVideoFrameCallback(() => { state.pending = false; state.count++; });
    }
  }
  // A live HLS stream can have infinite duration. NaN, zero and finite
  // on-demand durations must never be counted as that signal.
  const indefinite = !isYT && v.duration === Infinity;
  let edge = -1, currentBroadcast = false;
  if (indefinite) {
    const ranges = v.seekable;
    if (ranges?.length) {
      const end = ranges.end(ranges.length - 1);
      if (Number.isFinite(end) && end > 0) edge = end;
    }
    if (typeof v.getStartDate === "function") {
      try {
        const date = v.getStartDate()?.getTime();
        const latency = Date.now() - date - 1000 * v.currentTime;
        currentBroadcast = latency >= -5000 && latency <= 120000;
      } catch { /* Some media providers have no broadcast timestamp. */ }
    }
  }
  return {outcome:"player", time:Number.isFinite(v.currentTime) ? v.currentTime : 0,
    duration:Number.isFinite(v.duration) ? v.duration : 0, width:v.videoWidth,
    frames:v.getVideoPlaybackQuality?.().totalVideoFrames || 0,
    decoded:v.webkitDecodedFrameCount || 0,
    ended:v.ended, live, indefinite, edge, currentBroadcast, presented};
})();
