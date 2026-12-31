const fs = require("node:fs");
const path = require("node:path");
const assert = require("node:assert/strict");
const source = fs.readFileSync(path.join(__dirname, "probe.js"), "utf8");
const fixture = fs.readFileSync(path.join(__dirname, "local.js"), "utf8");
const policy = ["privacy.js", "placements.js", "video.js"].map(file =>
  fs.readFileSync(path.join(__dirname,"../../desktop",file),"utf8")).join("\n")
  .replace("__SESSION_WORDS__","1,2,3,4")
  .replace("__VIDEO_HOSTS__",'["m.youtube.com"]')
  .replace("__COSMETIC_HOSTS__",'["m.youtube.com","m.twitch.tv"]');
// Only loopback pages may run the local fixture. Verify parsing and the guard.
const local = new Function("window","caseName","isTwitch",
  fixture.replace("/* MOCHI_OBSERVE */",()=>source).replace("/* MOCHI_POLICY */",()=>policy));
assert.equal(local({location:new URL("https://example.invalid/player")},"matching",false),"notLocal");
assert.equal(local({location:new URL("http://127.0.0.1:18756/home")},"matching",false),"notLocal");
const observe = new Function("location", "service", "key", "start", "document",
  "innerWidth", "innerHeight", "getComputedStyle", source);
const clip = "https://m.youtube.com/watch?v=example";
const live = "https://m.twitch.tv/wildlife";
const box = {width: 350, height: 220, left: 10, top: 10, right: 360, bottom: 230};
let starts = 0;
const player = {getBoundingClientRect: () => box, clientWidth:350, clientHeight:220,
  videoWidth:1280, currentSrc:"local-fixture", currentTime:6.7, duration:20.8,
  paused:true, ended:false, muted:false, play:async()=>{ starts++; },
  getVideoPlaybackQuality:()=>({totalVideoFrames:174})};
function sample(address, text="", selector="", start=false, current=player, dialog=null) {
  const youtube = !address.includes("twitch.tv");
  const doc = {
    body:{innerText:text},
    querySelectorAll: css => dialog && css.includes('[role="dialog"]') ? [dialog]
      : css === "video" && current ? [current]
      : selector && css.includes(selector) ? [player] : []
  };
  return observe(new URL(address), youtube ? "youtube" : "twitch",
    youtube ? "example" : "wildlife", start, doc, 390, 812, () => ({opacity:"1"}));
}
for (const [url, text, selector, status] of [
  [clip, "Sign in to confirm you’re not a bot", "", "verification"],
  [clip, "Before you continue to YouTube", "", "consent"],
  [clip, "Ad blockers are not allowed", "", "warning"],
  [clip, "Video player will be blocked after 3 videos", "", "warning"],
  [clip, "El reproductor de vídeo se bloqueará después de 3 vídeos", "", "warning"],
  [clip, "El reproductor se bloqueará tras ver 2 videos", "", "warning"],
  [clip, "El reproductor quedará bloqueado después de un vídeo", "", "warning"],
  [clip, "Ad blockers violate YouTube’s Terms of Service", "", "warning"],
  [clip, "No se permiten bloqueadores de anuncios en YouTube", "", "warning"],
  [clip, "Inicia sesión para confirmar que no eres un bot", "", "verification"],
  [clip, "", ".ytp-ad-badge", "ad"],
  [clip, "", ".ytp-skip-ad-button", "ad"],
  [clip, "", ".ad-showing", "ad"],
  [clip, "Anuncio 2 de 3", "", "ad"],
  [clip, "Video unavailable", "", "unavailable"],
  [live, "", "player-overlay-ad-countdown", "ad"],
  [live, "Commercial break in progress", "", "ad"],
  [live, "Advertisement · 0:15", "", "ad"],
  [live, "Anuncio (1 de 3)", "", "ad"],
  [live, "", "video-ad-countdown", "ad"],
  [live, "This channel is currently offline", "", "offline"],
  [clip.replace("example","other"), "", "", "navigation"],
  ["https://accounts.google.com/", "", "", "authentication"],
  ["https://consent.youtube.com/", "", "", "consent"]
]) assert.equal(sample(url,text,selector,true).outcome,status);
// A visible dialog can be appended after a long list of video suggestions.
const popup = {innerText:"Video player will be blocked after\n3 videos",getBoundingClientRect:()=>box};
assert.equal(sample(clip,"x".repeat(12000),"",true,player,popup).outcome,"warning");
assert.equal(sample(clip,"","",false,player,{...popup,getBoundingClientRect:()=>({...box,width:0})}).outcome,"player");
for (const ordinary of ["3 vídeos nuevos","Siguiente video · 1 de 3","Unidad 1 de 3",
                         "We upload 1 of 3 clips","YouTube · 3 videos", "Mi lista de anuncios favoritos"]) {
  assert.equal(sample(clip,ordinary).outcome,"player");
}
assert.equal(sample(clip,"","",true,null).outcome,"noPlayer");
assert.equal(sample(clip,"","",true,{...player,error:true}).outcome,"mediaError");
assert.equal(starts,0);
assert.equal(sample(live,"EN DIRECTO").live,true);
assert.equal(sample(live,"Recent highlights").live,false);
assert.equal(sample(live + "/videos").outcome,"navigation");
const counters = sample(live,"","",false,{...player,webkitDecodedFrameCount:249});
assert.equal(counters.frames,174);
assert.equal(counters.decoded,249);
for (const duration of [NaN,0,60]) {
  const vod = sample(live,"","",false,{...player,duration,seekable:{length:1,end:()=>200}});
  assert.equal(vod.indefinite,false);
  assert.equal(vod.edge,-1);
  assert.equal(vod.currentBroadcast,false);
}
const stream = {...player,duration:Infinity,seekable:{length:2,end:i=>i===1?119:75},
  requestVideoFrameCallback:fn=>fn(),getStartDate:()=>new Date(Date.now()-12000)};
const first = sample(live,"","",false,stream);
assert.equal(first.indefinite,true);
assert.equal(first.edge,119);
assert.equal(first.currentBroadcast,true);
assert.equal(first.presented,0);
assert.equal(sample(live,"","",false,stream).presented,1);
assert.equal(sample(live,"","",false,{...stream,getStartDate:()=>new Date(0)}).currentBroadcast,false);
assert.equal(sample(clip,"","",false,stream).indefinite,false);
for (const text of [
    "Podrás ver a este canal justo después de esta pausa publicitaria. Anuncio (0:17)",
    "Podrás ver el directo justo después de esta\npausa publicitaria",
    "Quédate para apoyar su stream. Anuncio (0:17)",
    "You can watch this stream right after this ad break",
    "Ad (0:09) Learn more"
]) assert.equal(sample(live,text,"",false,stream).outcome,"ad");
const before = player.currentTime;
const data = sample(clip,"","",true);
assert.equal(data.time,before);
assert.equal(data.frames,174);
assert.equal(data.outcome,"player");
assert.equal(starts,1);
assert.equal(player.muted,true);
sample(clip);
assert.equal(starts,1);
assert.equal(player.currentTime,before);
console.log("PASS player, ads, warnings, gates, offline, live label, unchanged timeline");
