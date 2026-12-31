// Explicit opt-in test. Only rendered player status, playback timing and
// aggregate counts are sampled. A separate opt-in can exercise the installed
// filter with a temporary local label after observation. No accounts or chat.
using System;
using System.Collections.Generic;
using System.IO;
using System.Threading.Tasks;
using System.Text.RegularExpressions;

namespace Mochi {
    internal sealed partial class BrowserWindow {
        async Task TestLocalBreak() {
            toolbar.address.Text = site + "/twitch-break";
            toolbar.Submit(toolbar.address);
            await WaitForPage("Pausa local");
            var web = pages[current.active].Web;
            Require(web.Profile.IsInPrivateModeEnabled,"private break test");
            web.IsMuted = true; // Do not send fixture audio to the computer.
            string policy = Resource("video.js").Replace("__COSMETIC_HOSTS__","['www.twitch.tv','m.twitch.tv']");
            string script = "(() => {if (location.href !== " + core.Json.Serialize(site+"/twitch-break") +
                ") return false; window.testBreak(location => {\n" + policy + "\n}, true); return true;})()";
            Require(await web.ExecuteScriptAsync(script) == "true","test the embedded player script");
            await Until(()=>current.Current.title == "Pausa protegida" || current.Current.title == "Error de pausa",
                "wait for the local break",35);
            if (current.Current.title == "Pausa protegida") {
                using (var file = File.Create(Path.Combine(folder,"pausa.png"))) {
                    await web.CapturePreviewAsync(Microsoft.Web.WebView2.Core.CoreWebView2CapturePreviewImageFormat.Png,file);
                }
                await web.ExecuteScriptAsync("window.continueBreak(); true");
                await Until(()=>current.Current.title == "Directo secundario" || current.Current.title == "Error de pausa",
                    "wait for the companion video",25);
                if (current.Current.title == "Directo secundario") {
                    using (var file = File.Create(Path.Combine(folder,"secundario.png"))) {
                        await web.CapturePreviewAsync(Microsoft.Web.WebView2.Core.CoreWebView2CapturePreviewImageFormat.Png,file);
                    }
                    await web.ExecuteScriptAsync("window.continueBreak(); true");
                }
            }
            await Until(()=>current.Current.title == "Directo protegido" || current.Current.title == "Error de pausa",
                "wait for the stream to return",35);
            string report = await web.ExecuteScriptAsync("window.breakReport");
            Log(report);
            File.WriteAllText(Path.Combine(folder,"break.json"),report);
            Require(current.Current.title == "Directo protegido","reversible Twitch break");
            using (var file = File.Create(Path.Combine(folder,"directo.png"))) {
                await web.CapturePreviewAsync(Microsoft.Web.WebView2.Core.CoreWebView2CapturePreviewImageFormat.Png,file);
            }
            Log("TWITCH LOCAL PASSED");
            toolbar.address.Text = site + "/eme";
            toolbar.Submit(toolbar.address);
            await WaitForPage("EME completado");
            string eme = await web.ExecuteScriptAsync("window.emeReport");
            Require(eme != "null" && eme.Contains("\"hardware\"") && eme.Contains("\"standard\""),"EME local report");
            File.WriteAllText(Path.Combine(folder,"eme.json"),eme);
            Log("WebView2 EME "+eme);
        }

        string observedChannel = "";
        bool livePlaylist;
        static bool simulateLabel;
        const string StreamInfo=@"(() => {
            const v=[...document.querySelectorAll('video')].find(x=>!x.closest('.pbyp-player-instance') &&
                x.closest('[data-a-target=video-player],.video-player,[data-test-selector=video-player],.persistent-player')) || document.querySelector('video');
            const player=v?.closest('.persistent-player')||v?.closest('[data-a-target=video-player],[data-test-selector=video-player]')||v?.closest('.video-player');
            const quality=v?.getVideoPlaybackQuality?.();
            const visible=el=>!!(el && el.getBoundingClientRect().width>0 &&
                el.getBoundingClientRect().height>0 && getComputedStyle(el).visibility!=='hidden' &&
                getComputedStyle(el).opacity!=='0');
            const signal=selector=>[...document.querySelectorAll(selector)].some(visible);
            const channel=location.pathname.split('/')[1].toLowerCase();
            const msg=document.querySelector('[data-a-target=player-overlay-content-gate], .player-overlay-content, [data-a-target=player-error-message]');
            const adLabel=signal('[data-a-target=video-ad-countdown],[data-a-target=video-ad-label],[data-a-target=video-ad-pod-countdown],[data-test-selector=ad-banner-default-text],[data-a-target=player-overlay-ad-countdown],[data-test-selector=ad-countdown],[data-a-target=ad-countdown],[data-test-selector=ad-timer-default-text],.ad-break-in-progress');
            const display=signal('.stream-display-ad__wrapper,.stream-display-ad__wrapper_squeezeback,[data-test-selector=sda-wrapper],[data-a-target=stream-display-ad]');
            const adButton=[...(player?.querySelectorAll('button[aria-label]')||[])].some(el=>
                /^(?:(?:Pause|Unmute) Ad|(?:Pausar|Silenciar) anuncio)\b/i.test(el.getAttribute('aria-label')) && visible(el));
            const adText=/commercial break in progress|(?:despu[eé]s de (?:esta|la)|durante la) pausa publicitaria|pausa publicitaria en curso|\b(?:anuncio|publicidad|ad|advertisement)\s*(?:\d+\s+(?:de|of)\s+\d+|\(\s*\d{1,2}:\d{2}\s*\))|right after this ad break/i.test((player?.innerText||'').replace(/\s+/g,' '));
            const seenSignals=Array.from(new Set([...(player||document).querySelectorAll('[data-a-target],[data-test-selector]')]
                .filter(visible).flatMap(n=>[n.getAttribute('data-a-target'),n.getAttribute('data-test-selector')])
                .filter(k=>k && /^[a-z-]{1,64}$/.test(k) && /(^|-)ad(s|-|$)/.test(k)))).slice(0,15);
            const timer=!!document.querySelector('time.live-time,.live-time,[data-a-target=live-time]');
            const audience=!!document.querySelector('[data-a-target=animated-channel-viewers-count],[data-a-target=channel-viewers-count]');
            const badge=[...document.querySelectorAll('main .tw-channel-status-text-indicator, main [data-a-target=live-indicator], main [data-a-target=channel-status-text-indicator], [data-a-target=player-overlay-live-indicator]')]
                .some(el=>/^(live|en vivo|directo|en directo)$/i.test(el.textContent.trim()));
            const offline=signal('[data-a-target=channel-offline-content],[data-a-target=offline-channel-main-content]');
            const cover=document.querySelector('[data-mochi-break=twitch]');
            // Exclude scrollbars and the part of the video outside a
            // scrollport. Clip the video and the mask independently so a
            // clipped mask cannot make an exposed video look protected.
            function visibleBox(el) {
                if(!el) return null;
                const b=el.getBoundingClientRect();
                let left=Math.max(0,b.left),top=Math.max(0,b.top);
                let right=Math.min(document.documentElement.clientWidth,b.right);
                let bottom=Math.min(document.documentElement.clientHeight,b.bottom);
                for(let p=el.parentElement;p && p!==document.documentElement;p=p.parentElement) {
                    const s=getComputedStyle(p);
                    if(s.display==='contents' || s.display==='inline') continue;
                    if(s.opacity==='0' || s.visibility==='hidden' || s.display==='none') return null;
                    const clipX=s.overflowX!=='visible',clipY=s.overflowY!=='visible';
                    if(!clipX && !clipY) continue;
                    const r=p.getBoundingClientRect();
                    if(clipX) {left=Math.max(left,r.left);right=Math.min(right,r.right);}
                    if(clipY) {top=Math.max(top,r.top);bottom=Math.min(bottom,r.bottom);}
                }
                return {left,top,right,bottom};
            }
            const box=cover && visibleBox(v),rect=visibleBox(cover);
            // A site dialog may legitimately sit over the masked video. Inspect
            // what is actually above each point. Never close a consent dialog,
            // and never accept a missing mask, exposed video or ad controls.
            let directHits=0, dialogHits=0;
            const protectedPoint=([x,y])=>{
                const l=Math.max(0,box.left), t=Math.max(0,box.top);
                const w=Math.min(innerWidth,box.right)-l, h=Math.min(innerHeight,box.bottom)-t;
                if(w<=0 || h<=0) return false;
                const layers=document.elementsFromPoint(l+w*x,t+h*y);
                const index=layers.indexOf(cover);
                if(index<0) return false;
                if(index===0) {directHits++;return true;}
                if(!layers.slice(0,index).every(el=>{
                    const dialog=el.closest('[role=dialog],[aria-modal=true]');
                    return dialog && !cover.parentElement.contains(dialog) &&
                        !dialog.querySelector('video,audio,iframe,[data-a-target=video-ad-label],[data-a-target=video-ad-countdown]');
                })) return false;
                dialogHits++;
                return true;
            };
            const covered=!!(box && rect && visible(cover) && getComputedStyle(cover).opacity==='1' &&
                getComputedStyle(cover).backgroundColor==='rgb(38, 23, 37)' && cover.parentElement.contains(v) &&
                rect.left<=box.left+1 && rect.top<=box.top+1 && rect.right>=box.right-1 && rect.bottom>=box.bottom-1 &&
                [[.5,.5],[.03,.03],[.97,.03],[.03,.97],[.97,.97]].every(protectedPoint) && directHits>0);
            const silent=!!(v && v.muted && [...(cover?.parentElement||player||document).querySelectorAll('video,audio')].every(m=>m.muted));
            return {player:!!player, channel, video:visible(v), paused:v?.paused, ready:v?.readyState,
                frames:quality?.totalVideoFrames || 0,dropped:quality?.droppedVideoFrames || 0,
                seconds:v?.currentTime, width:v?.videoWidth, height:v?.videoHeight,
                direct:v?.duration===Infinity, timer, audience, badge, offline,
                adPlaying:adLabel||display||adText||adButton, display, adLabel, adText, adButton, seenSignals,
                mediaMuted:!!v?.muted || v?.volume===0, muted:!!v?.muted, covered, silent, hasCover:!!cover,
                probe:!!player?.querySelector('[data-mochi-test-label]'),directHits,dialogHits,
                area:box && [box.left,box.top,box.right,box.bottom],
                countdown:!!cover?.shadowRoot?.textContent.includes('0:17'),
                errorMessage:visible(msg)?msg.innerText?.trim().slice(0,160):null};
        })()";

        // Exercise the script installed at document start on the real player
        // tree. Only the label is synthetic. Keep the resulting samples out
        // of the measurements of Twitch's own advertising.
        const string ProbeGeometry=@"(() => {
            const mark = document.querySelector('[data-mochi-test-label]');
            const cover = document.querySelector('[data-mochi-break=twitch]');
            function bounds(el) {
                if (!el) return null;
                const r=el.getBoundingClientRect();
                return [r.left,r.top,r.width,r.height].map(n=>Math.round(n*10)/10);
            }
            function layers(m) {
                const box=m.getBoundingClientRect();
                const hit=document.elementsFromPoint(box.x+box.width/2,box.y+box.height/2);
                return hit.slice(0,10).map(el=>{
                    const raw=el.getAttribute('data-a-target') || el.getAttribute('data-test-selector') || '';
                    const role=el.getAttribute('role') || '';
                    return [el.localName,/^[a-z-]{1,60}$/.test(raw)?raw:'',/^[a-z]{1,20}$/.test(role)?role:'',
                        bounds(el),el===cover,!!mark?.parentElement.contains(el),getComputedStyle(el).opacity,
                        getComputedStyle(el).zIndex,!!el.closest('[role=dialog],[aria-modal=true]')];
                });
            }
            const photo=cover?.getBoundingClientRect();
            const top=photo && document.elementFromPoint(photo.x+photo.width/2,photo.y+photo.height/2);
            const dialog=top?.closest('[role=dialog],[aria-modal=true]');
            const note=(dialog?.innerText||'').slice(0,2000);
            const points=photo && [[.5,.5],[.03,.03],[.97,.03],[.03,.97],[.97,.97]].map(([x,y])=>{
                const all=document.elementsFromPoint(photo.left+x*photo.width,
                    photo.top+y*(Math.min(innerHeight,photo.bottom)-photo.top));
                const i=all.indexOf(cover);
                return [i,all.slice(0,Math.max(0,i)).every(el=>!!el.closest('[role=dialog],[aria-modal=true]'))];
            });
            return {viewport:[innerWidth,innerHeight],notice:bounds(mark),root:bounds(mark?.parentElement),
              points,bg:cover && getComputedStyle(cover).backgroundColor,opacity:cover&&getComputedStyle(cover).opacity,
              dialog:bounds(dialog),mediaInside:dialog?.querySelectorAll('video,audio').length,
              labelInside:dialog?.querySelectorAll('[data-a-target=video-ad-label],[data-a-target=video-ad-countdown]').length,
              prompts:{login:/sign up|log in|inicia sesi|reg.strate/i.test(note),
                consent:/consent|cookie|privacidad|privacy/i.test(note),follow:/follow|seguir|sigue/i.test(note),
                notice:/commercial|advertisement|ad break|anuncio|publicidad/i.test(note),
                content:/audiences|mature|madur|contenido|sensitive|content/i.test(note)},
              mask:bounds(cover),topmost:cover?.parentElement===mark?.parentElement,
              gates:[...(mark?.parentElement.querySelectorAll('[role=dialog],[data-a-target=player-error-message],[data-a-target=player-overlay-content-gate]')||[])]
                .slice(0,6).map(bounds),
              media:[...document.querySelectorAll('video,audio')].slice(0,8).map(m=>{
                const r=m.getBoundingClientRect();
                const hit=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);
                return {video:m.localName==='video',box:bounds(m),paused:m.paused,muted:m.muted,ready:m.readyState,
                  underLabel:mark?.parentElement.contains(m),underMask:cover?.parentElement.contains(m),
                  hit:hit===cover,offscreen:!hit,picture:!!m.closest('.pbyp-player-instance'),
                  layers:hit===cover?[]:layers(m)};
              })};
        })()";
        async Task ProbeLabel(Surface page, string channel, int index) {
            var web = page.Web;
            Require(web.Profile.IsInPrivateModeEnabled && web.IsMuted,"private muted label probe");
            var before = core.Json.Deserialize<StreamState>(await web.ExecuteScriptAsync(StreamInfo));
            Require(before!=null && before.channel==channel && before.video && !before.paused &&
                before.ready>=2 && !before.adPlaying && !before.hasCover && !before.probe, "clean live player for probe");
            const string add = @"(() => {
                if (location.origin!=='https://www.twitch.tv' || !/^\/[a-z0-9_]{3,25}\/?$/i.test(location.pathname)
                    || document.querySelector('[data-mochi-test-label],[data-mochi-break]')) return false;
                const v=[...document.querySelectorAll('video')].find(x=>!x.paused && x.videoWidth &&
                    x.getClientRects().length && !x.closest('.pbyp-player-instance'));
                const root=v?.closest('[data-a-target=video-player],[data-test-selector=video-player]') ||
                    v?.closest('.video-player,.persistent-player');
                if (!root) return false;
                const label=document.createElement('span');
                label.setAttribute('data-mochi-test-label','local');
                label.style.cssText='position:absolute;top:4px;left:4px;z-index:5;color:white;background:#16131e;pointer-events:none';
                label.textContent='Prueba local · Podrás ver el directo justo después de esta pausa publicitaria. Anuncio (0:17)';
                root.appendChild(label);
                setTimeout(()=>label.remove(),6000);
                return true;
            })()";
            int checkedSamples=0, directHits=0, dialogHits=0;
            bool progressing=false;
            double firstCover=0;
            var timer=System.Diagnostics.Stopwatch.StartNew();
            Require(await web.ExecuteScriptAsync(add)=="true","insert local label, no media changes");
            Task<string> cleanup;
            try {
                for(int i=0;i<20;i++) {
                    await Task.Delay(100);
                    var s=core.Json.Deserialize<StreamState>(await web.ExecuteScriptAsync(StreamInfo));
                    Require(s!=null && s.channel==channel && s.probe && s.adPlaying, "local label present in live player");
                    if (checkedSamples==0 && !s.hasCover && timer.ElapsedMilliseconds<400) continue;
                    if (!s.covered || !s.silent || !s.countdown || !s.muted) {
                        Log("Label flags "+core.Json.Serialize(new {s.covered,s.silent,s.countdown,s.muted,s.hasCover,
                            s.directHits,s.dialogHits,s.area}));
                        Log("Label geometry "+await web.ExecuteScriptAsync(ProbeGeometry));
                    }
                    Require(s.covered && s.silent && s.countdown && s.muted,"local label covered and muted");
                    directHits+=s.directHits;
                    dialogHits+=s.dialogHits;
                    if(checkedSamples++==0) firstCover=timer.ElapsedMilliseconds;
                    progressing=s.frames>before.frames && s.seconds>before.seconds+.65 && !s.paused;
                    if(checkedSamples>=10 && progressing) break;
                }
            } finally {
                cleanup=web.ExecuteScriptAsync("document.querySelector('[data-mochi-test-label=local]')?.remove(); true");
            }
            await cleanup;
            Require(checkedSamples>=10 && progressing,"live frames progressed behind synthetic break");
            StreamState after=null;
            for(int i=0;i<35;i++) {
                await Task.Delay(100);
                after=core.Json.Deserialize<StreamState>(await web.ExecuteScriptAsync(StreamInfo));
                if(after!=null && after.channel==channel && !after.probe && !after.hasCover && !after.adPlaying &&
                    after.video && !after.paused && after.muted==before.muted &&
                    after.frames>before.frames && after.seconds>before.seconds+1.4) break;
                after=null;
            }
            Require(after!=null,"live frames and previous mute state restored");
            string path=Path.Combine(folder,"probe-"+index+".json");
            File.WriteAllText(path,core.Json.Serialize(new {synthetic=true,checkedSamples,directHits,dialogHits,firstCoverMs=firstCover,
                originallyMuted=before.muted,restoredMuted=after.muted,frames=after.frames-before.frames,
                advance=Math.Round(after.seconds-before.seconds,3),ok=true}));
        }

        sealed class StreamResult {
            public string channel {get;set;}
            public ulong tab {get;set;}
            public int advances {get;set;}
            public int samples {get;set;}
            public int adSamples {get;set;}
            public int protectedSamples {get;set;}
            public int exposedSamples {get;set;}
            public int unexpectedCovers {get;set;}
            public int advancesSinceBreak {get;set;}
            public int maxStall {get;set;}
            public int bufferingSamples {get;set;}
            public int pausedSamples {get;set;}
            public int frameAdvances {get;set;}
            public ulong frames {get;set;}
            public ulong dropped {get;set;}
            public double seconds {get;set;}
            public double elapsed {get;set;}
            public double firstSample {get;set;}
            public double firstLive {get;set;}
            public double maxSampleGap {get;set;}
            public double maxPlaybackGap {get;set;}
            public int width {get;set;}
            public int height {get;set;}
            public string liveMarker {get;set;}
            public string error {get;set;}
            public bool live {get;set;}
            public bool complete {get;set;}
            public ulong ads {get;set;}
            public ulong trackers {get;set;}
        }

        async Task TestTwitch() {
            Log("Twitch playback, one InPrivate controller, same session");
            var results = new List<StreamResult>();
            var visited = new HashSet<string>();
            int count=0;
            Surface same=null;
            foreach (string name in channelNames) {
                var channel=name.ToLowerInvariant();
                if (!Regex.IsMatch(channel,"^[a-z0-9_]{3,25}$") || !visited.Add(channel)) continue;
                observedChannel=channel;
                livePlaylist=false;
                videoResponses.Clear();
                Log("Playing "+channel+" in tab "+current.active);
                Send("go",0,"https://www.twitch.tv/"+channel);
                await Until(()=>pages.ContainsKey(current.active) && pages[current.active].ready.IsCompleted,
                    "browser prepared",100);
                var page=pages[current.active];
                await page.ready;
                if (same==null) same=page;
                Require(object.ReferenceEquals(page,same) && page.Web.Profile.IsInPrivateModeEnabled,"same tab and InPrivate controller");
                var result = new StreamResult {channel=channel,tab=current.active,liveMarker="",error=""};
                bool attempted=false;
                double previous=-1, lastSample=-1;
                ulong previousFrames=0;
                int minimumAdvances = observationSeconds - observationSeconds/6;
                int stall=0, consecutiveErrors=0, observed=0;
                var clock=System.Diagnostics.Stopwatch.StartNew();
                while (clock.Elapsed.TotalSeconds < (result.adSamples>0 ? 240 : 60)+observationSeconds) {
                    await Task.Delay(1000);
                    if (!String.IsNullOrEmpty(current.Current.error)) { result.error=current.Current.error; break; }
                    string sample=await page.Web.ExecuteScriptAsync(StreamInfo);
                    if (sample=="null") continue;
                    var s=core.Json.Deserialize<StreamState>(sample);
                    if (s==null || s.channel!=channel) continue;
                    double now=clock.Elapsed.TotalSeconds;
                    if (lastSample<0) result.firstSample=Math.Round(now,3);
                    else {
                        double gap=now-lastSample;
                        result.maxSampleGap=Math.Max(gap,result.maxSampleGap);
                        if (result.live || result.adSamples>0) result.maxPlaybackGap=Math.Max(gap,result.maxPlaybackGap);
                        if (gap>4.5) {
                            Log(channel+" sample gap "+Math.Round(gap,2)+" after "+result.samples+" observations");
                            previous=-1;
                            previousFrames=0;
                        }
                    }
                    lastSample=now;
                    result.samples++;
                    if (s.adPlaying) {
                        if (result.adSamples==0) Log("Possible advertisement: "+sample);
                        result.adSamples++;
                        if (s.covered && s.silent && !s.display) result.protectedSamples++;
                        else result.exposedSamples++;
                        result.advancesSinceBreak=0;
                        previous=-1;
                        previousFrames=0;
                        continue;
                    }
                    if (s.hasCover) {
                        result.unexpectedCovers++;
                        previous=-1;
                        continue;
                    }
                    if (s.video && s.ready>=2 && s.paused && !attempted && result.samples>5 && String.IsNullOrEmpty(s.errorMessage)) {
                        await page.Web.ExecuteScriptAsync("document.querySelector('video')?.play().catch(()=>{})");
                        attempted=true;
                    }
                    string marker=livePlaylist?"channel HLS":s.timer?"stream timer":s.audience?"live audience":s.badge?"live badge":s.direct?"live media duration":"";
                    if (marker!="" && !s.offline && s.player && s.video && s.ready>=2 && !s.paused) {
                        if (!result.live) {
                            result.firstLive=Math.Round(now,3);
                            Log("Live "+sample);
                        }
                        result.live=true;
                        result.liveMarker=marker;
                    }
                    if (result.live && s.player && s.video && !s.paused && s.width>0 && s.height>0 &&
                        s.ready>=2 && !s.adPlaying && previous>=0 && s.seconds>previous+.2) {
                        result.advances++;
                        result.advancesSinceBreak++;
                        result.width=s.width;
                        result.height=s.height;
                        result.seconds+=Math.Min(s.seconds-previous,2.0);
                        stall=0;
                    } else if (result.advances>0 && !s.adPlaying) {
                        stall++;
                        result.maxStall=Math.Max(result.maxStall,stall);
                    }
                    if (result.advances>0) {
                        observed++;
                        if (s.ready<3) result.bufferingSamples++;
                        if (s.paused) result.pausedSamples++;
                        if (s.frames>s.dropped && s.frames-s.dropped>previousFrames) result.frameAdvances++;
                        previousFrames=s.frames>=s.dropped?s.frames-s.dropped:0;
                        result.frames=s.frames;
                        result.dropped=s.dropped;
                    }
                    if (result.samples%10==0) Log(channel+" "+sample);
                    previous=s.seconds;
                    if (observed>=observationSeconds && result.advancesSinceBreak>=minimumAdvances &&
                        result.seconds>=observationSeconds && result.frameAdvances>=minimumAdvances) break;
                    if(!String.IsNullOrEmpty(s.errorMessage)) {
                        consecutiveErrors++;
                        if (consecutiveErrors>12) {result.error=s.errorMessage;break;}
                    } else consecutiveErrors=0;
                    if (!result.live && s.offline && result.samples>10) { result.error="Offline";break; }
                    if (!result.live && result.samples-result.adSamples>24 && s.ready>=2) {
                        result.error="Live signal not verified";break;
                    }
                }
                result.elapsed=Math.Round(clock.Elapsed.TotalSeconds,2);
                result.seconds=Math.Round(result.seconds,2);
                result.maxSampleGap=Math.Round(result.maxSampleGap,3);
                result.maxPlaybackGap=Math.Round(result.maxPlaybackGap,3);
                result.complete=result.live && observed>=observationSeconds && result.advancesSinceBreak>=minimumAdvances &&
                    result.seconds>=observationSeconds && result.frameAdvances>=minimumAdvances && result.maxStall<=5 &&
                    result.exposedSamples==0 && result.unexpectedCovers==0 && result.maxSampleGap<=4.5 && result.error=="";
                if (result.maxSampleGap>4.5) result.error="Observation gap";
                if (result.exposedSamples>0) result.error="Ad visible or audible";
                if (result.unexpectedCovers>0) result.error="Unexpected video cover";
                if (!result.complete && result.error=="") result.error="Insufficient playback or stalled";
                var sync=core.Event("sync",0,"").state.Current;
                result.ads=sync.ads;
                result.trackers=sync.trackers;
                Log(core.Json.Serialize(result));
                results.Add(result);
                File.WriteAllText(Path.Combine(folder,"twitch.json"),core.Json.Serialize(results));
                if (result.exposedSamples!=0 || result.unexpectedCovers!=0 ||
                    (result.live || result.adSamples>0) && !result.complete) Environment.ExitCode=2;
                if (result.complete) {
                    count++;
                    if (simulateLabel) await ProbeLabel(page,channel,count);
                }
                if (count>=required) break;
            }
            if (count<required) Environment.ExitCode=2;
            Log("Verified live channels: "+count+" of "+required+" requested");
        }

        public class StreamState {
            public string channel {get;set;}
            public bool player {get;set;}
            public bool video {get;set;}
            public bool paused {get;set;}
            public int ready {get;set;}
            public ulong frames {get;set;}
            public ulong dropped {get;set;}
            public double seconds {get;set;}
            public int width {get;set;}
            public int height {get;set;}
            public bool adPlaying {get;set;}
            public bool hasCover {get;set;}
            public bool muted {get;set;}
            public bool probe {get;set;}
            public int directHits {get;set;}
            public int dialogHits {get;set;}
            public double[] area {get;set;}
            public bool countdown {get;set;}
            public bool covered {get;set;}
            public bool silent {get;set;}
            public bool display {get;set;}
            public bool adLabel {get;set;}
            public string errorMessage {get;set;}
            public bool direct {get;set;}
            public bool timer {get;set;}
            public bool audience {get;set;}
            public bool badge {get;set;}
            public bool offline {get;set;}
        }
    }
}
