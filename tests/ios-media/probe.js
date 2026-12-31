// WKWebView test code, injected only in the temporary simulator project.
// No page text, account identifiers, screenshots or stream URLs leave the view.
return (() => {
  const host = location.hostname.toLowerCase();
  const isYT = service === "youtube";
  const body = document.body?.innerText.slice(0, 9000) || "";
  const visible = el => {
    if (!el) return false;
    const r = el.getBoundingClientRect();
    const s = getComputedStyle(el);
    return r.width > 0 && r.height > 0 && r.top < innerHeight && r.bottom > 0 &&
      r.left < innerWidth && r.right > 0 && s.display !== "none" &&
      s.visibility !== "hidden" && s.opacity !== "0";
  };
  const any = css => Array.from(document.querySelectorAll(css)).some(visible);
  const blank = outcome => ({outcome, time:0, duration:0, frames:0, width:0, ended:false, live:false});
  if (["consent.youtube.com","consent.google.com"].includes(host)) return blank("consent");
  if (["accounts.google.com", "id.twitch.tv"].includes(host)) return blank("authentication");
  const target = isYT ?
    ["www.youtube.com", "m.youtube.com", "youtube.com"].includes(host) &&
      location.pathname === "/watch" && new URL(location.href).searchParams.get("v") === key :
    ["www.twitch.tv", "twitch.tv", "m.twitch.tv"].includes(host) &&
      location.pathname.split("/")[1].toLowerCase() === key;
  if (!target) return blank("navigation");
  if (/confirm you.re not a bot|unusual traffic|verifica que no eres un robot|verify you are human|demuestra que no eres un robot/i.test(body) ||
      any('iframe[src*="recaptcha"],iframe[src*="hcaptcha"]')) return blank("verification");
  if (/before you continue to youtube|antes de (continuar|ir) (a|en) youtube/i.test(body)) return blank("consent");
  if (/ad blockers (are not|aren.t) allowed|disable your ad blocker|desactiva (tu |el )?bloqueador|bloqueadores de anuncios (no están|infringen)/i.test(body))
    return blank("warning");
  if (any(isYT ?
    ".ad-showing,.ad-interrupting,.ytp-ad-player-overlay,.ytp-ad-skip-button-container,.ytp-ad-preview-container,ytm-ad-player-overlay-renderer" :
    '[data-a-target="video-ad-label"],[data-a-target="player-overlay-ad-countdown"],[data-test-selector="ad-countdown"],.ad-break-in-progress') ||
    /(?:ad|anuncio)\s+[1-9]\s+(?:of|de)\s+[1-9]|commercial break in progress|pausa publicitaria en curso/i.test(body))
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
  return {outcome:"player", time:Number.isFinite(v.currentTime) ? v.currentTime : 0,
    duration:Number.isFinite(v.duration) ? v.duration : 0, width:v.videoWidth,
    frames:v.getVideoPlaybackQuality?.().totalVideoFrames || v.webkitDecodedFrameCount || 0,
    ended:v.ended, live};
})();
