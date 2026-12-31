// Explicit opt-in test. Only rendered player status, playback timing and
// aggregate counts are sampled. Do not interact with user accounts or chat.
using System;
using System.Collections.Generic;
using System.IO;
using System.Threading.Tasks;
using System.Text.RegularExpressions;

namespace Mochi {
    internal sealed partial class BrowserWindow {
        string observedChannel = "";
        bool livePlaylist;
        const string StreamInfo=@"(() => {
            const player=document.querySelector('[data-a-target=video-player],.video-player');
            const v=player?.querySelector('video') || document.querySelector('video');
            const quality=v?.getVideoPlaybackQuality?.();
            const visible=el=>!!(el && el.getBoundingClientRect().width>0 &&
                el.getBoundingClientRect().height>0 && getComputedStyle(el).visibility!=='hidden' &&
                getComputedStyle(el).opacity!=='0');
            const signal=selector=>[...document.querySelectorAll(selector)].some(visible);
            const channel=location.pathname.split('/')[1].toLowerCase();
            const msg=document.querySelector('[data-a-target=player-overlay-content-gate], .player-overlay-content, [data-a-target=player-error-message]');
            const adLabel=signal('[data-a-target=video-ad-countdown],[data-a-target=video-ad-label],[data-a-target=video-ad-pod-countdown],[data-test-selector=ad-banner-default-text]');
            const display=signal('.stream-display-ad__wrapper,[data-test-selector=sda-wrapper],[data-a-target=stream-display-ad]');
            const adText=/commercial break in progress|anuncio de \d|ad \d+ of \d|pausa publicitaria en curso/i.test(player?.innerText || '');
            const timer=!!document.querySelector('time.live-time,.live-time,[data-a-target=live-time]');
            const audience=!!document.querySelector('[data-a-target=animated-channel-viewers-count],[data-a-target=channel-viewers-count]');
            const badge=[...document.querySelectorAll('main .tw-channel-status-text-indicator, main [data-a-target=live-indicator], main [data-a-target=channel-status-text-indicator], [data-a-target=player-overlay-live-indicator]')]
                .some(el=>/^(live|en vivo|directo|en directo)$/i.test(el.textContent.trim()));
            const offline=signal('[data-a-target=channel-offline-content],[data-a-target=offline-channel-main-content]');
            return {player:!!player, channel, video:visible(v), paused:v?.paused, ready:v?.readyState,
                frames:quality?.totalVideoFrames || 0,dropped:quality?.droppedVideoFrames || 0,
                seconds:v?.currentTime, width:v?.videoWidth, height:v?.videoHeight,
                direct:v?.duration===Infinity, timer, audience, badge, offline,
                adPlaying:adLabel||display||adText, display, adLabel, adText,
                errorMessage:visible(msg)?msg.innerText?.trim().slice(0,160):null};
        })()";

        sealed class StreamResult {
            public string channel {get;set;}
            public ulong tab {get;set;}
            public int advances {get;set;}
            public int samples {get;set;}
            public int adSamples {get;set;}
            public int maxStall {get;set;}
            public int bufferingSamples {get;set;}
            public int pausedSamples {get;set;}
            public int frameAdvances {get;set;}
            public ulong frames {get;set;}
            public ulong dropped {get;set;}
            public double seconds {get;set;}
            public double elapsed {get;set;}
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
                double previous=-1;
                ulong previousFrames=0;
                int minimumAdvances = observationSeconds - observationSeconds/6;
                int stall=0, consecutiveErrors=0, observed=0;
                var clock=System.Diagnostics.Stopwatch.StartNew();
                while (clock.Elapsed.TotalSeconds < 60+observationSeconds) {
                    await Task.Delay(1000);
                    if (!String.IsNullOrEmpty(current.Current.error)) { result.error=current.Current.error; break; }
                    string sample=await page.Web.ExecuteScriptAsync(StreamInfo);
                    if (sample=="null") continue;
                    var s=core.Json.Deserialize<StreamState>(sample);
                    if (s==null || s.channel!=channel) continue;
                    result.samples++;
                    if (s.adPlaying) {
                        if (result.adSamples==0) Log("Possible advertisement: "+sample);
                        result.adSamples++;
                    }
                    if (s.video && s.ready>=2 && s.paused && !attempted && result.samples>5 && String.IsNullOrEmpty(s.errorMessage)) {
                        await page.Web.ExecuteScriptAsync("document.querySelector('video')?.play().catch(()=>{})");
                        attempted=true;
                    }
                    string marker=livePlaylist?"channel HLS":s.timer?"stream timer":s.audience?"live audience":s.badge?"live badge":s.direct?"live media duration":"";
                    if (marker!="" && !s.offline && s.player && s.video && s.ready>=2 && !s.paused) {
                        if (!result.live) Log("Live "+sample);
                        result.live=true;
                        result.liveMarker=marker;
                    }
                    if (result.live && s.player && s.video && !s.paused && s.width>0 && s.height>0 &&
                        s.ready>=2 && !s.adPlaying && previous>=0 && s.seconds>previous+.2) {
                        result.advances++;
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
                    if (observed>=observationSeconds && result.advances>=minimumAdvances) break;
                    if(!String.IsNullOrEmpty(s.errorMessage)) {
                        consecutiveErrors++;
                        if (consecutiveErrors>12) {result.error=s.errorMessage;break;}
                    } else consecutiveErrors=0;
                    if (!result.live && s.offline && result.samples>10) { result.error="Offline";break; }
                    if (!result.live && result.samples>24 && !s.adPlaying && s.ready>=2) {
                        result.error="Live signal not verified";break;
                    }
                }
                result.elapsed=Math.Round(clock.Elapsed.TotalSeconds,2);
                result.seconds=Math.Round(result.seconds,2);
                result.complete=result.live && observed>=observationSeconds && result.advances>=minimumAdvances && result.maxStall<=5 && result.error=="";
                if (!result.complete && result.error=="") result.error="Insufficient playback or stalled";
                var sync=core.Event("sync",0,"").state.Current;
                result.ads=sync.ads;
                result.trackers=sync.trackers;
                Log(core.Json.Serialize(result));
                results.Add(result);
                File.WriteAllText(Path.Combine(folder,"twitch.json"),core.Json.Serialize(results));
                if (result.adSamples!=0 || result.live && !result.complete) Environment.ExitCode=2;
                if (result.complete) count++;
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
