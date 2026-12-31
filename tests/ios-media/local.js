// Isolated WKContentWorld, a loopback page and a silent two-second MP4.
// URL instances below are inputs to pure site checks. Never navigate to them.
if (window.location.origin !== "http://127.0.0.1:18756" || window.location.pathname !== "/player")
  return "notLocal";
const video = document.getElementById("test");
const compare = (location, service, key) => {
  const start = false;
  /* MOCHI_OBSERVE */
};
const applyBundle = location => {
  /* MOCHI_POLICY */
};
const sample = "fixture";
const yt = new URL("https://m.youtube.com/watch?v=" + sample);
const live = new URL("https://m.twitch.tv/" + sample);
const read = () => compare(isTwitch ? live : yt, isTwitch ? "twitch" : "youtube", sample);
const message = (tag,text) => {
  const item = document.createElement(tag);
  item.textContent = text;
  item.style.cssText = "position:fixed;display:block;z-index:10;top:10px;left:10px;width:210px;background:white";
  document.body.appendChild(item);
  return item;
};
if (!video || read().outcome !== "player") return "noPlayer";
const before = [video.src,video.currentTime,video.paused];
const ad = message(isTwitch ? "aside" : "ytm-ad-slot-renderer","Promoción local");
if (isTwitch) ad.setAttribute("data-a-target","stream-display-ad");
if (!ad.getBoundingClientRect().width) return "controlMissing";
const dialog = message("div",isTwitch ? "Pausa publicitaria en curso" :
  "El reproductor de vídeo se bloqueará después de 3 vídeos");
dialog.setAttribute("role","dialog");
const entry = {
  videoDetails:{videoId:caseName === "different" ? "other" : sample},
  playabilityStatus:{status:caseName === "restricted" ? "LOGIN_REQUIRED" : "OK"},
  streamingData:{formats:[{itag:1}]}, captions:{available:true},
  adPlacements:[{}], playerAds:[{}], adSlots:[{}]
};
globalThis.ytInitialPlayerResponse = entry;
applyBundle(isTwitch ? live : yt);
if (getComputedStyle(ad).display !== "none") return "slotVisible";
const matching = caseName === "matching";
for (const field of ["adPlacements","playerAds","adSlots"]) {
  if (entry[field].length !== (matching ? 0 : 1)) return "slotMismatch";
}
if (entry.streamingData.formats[0]?.itag !== 1 || !entry.captions.available)
  return "mediaChanged";
if (read().outcome !== (isTwitch ? "ad" : "warning") ||
    !dialog.getBoundingClientRect().width) return "messageLost";
// Remove only the synthetic fixture created above. There is no external page.
dialog.remove();
if (read().outcome !== "player") return "falsePositive";
if (video.src !== before[0] || video.currentTime !== before[1] || video.paused !== before[2])
  return "timelineChanged";
return "ok";
