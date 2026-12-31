// Opt-in diagnostic build. No credentials, cookies, request parameters, media
// downloads, player changes or accessibility to user profiles from this harness.
using System;
using System.Collections.Generic;
using System.IO;
using System.Threading.Tasks;
using Microsoft.Web.WebView2.Core;

namespace Mochi {
    internal sealed partial class BrowserWindow {
        readonly Dictionary<string, int> videoResponses = new Dictionary<string, int>();
        // Public, non-music clips. One tab, one InPrivate session, no account.
        static readonly string[] Playlist = {
            "jNQXAC9IVRw", "0Bmhjf0rKe8", "93hq0YU3Gqk", "kkwiQmGWK4c", "OQSNhk5ICTI"
        };
        void ObserveVideo(Surface page) {
            var web = page.Web;
            web.IsMuted = true;
            web.WebResourceResponseReceived += (sender, e) => {
                if (closing || page.disposed) return;
                Uri uri;
                if (!Uri.TryCreate(e.Request.Uri, UriKind.Absolute, out uri)) return;
                if (uri.Scheme != "https" && uri.Scheme != "http") return;
                string key = uri.Host + " " + e.Response.StatusCode;
                if (uri.AbsolutePath == "/watch" || uri.AbsolutePath == "/youtubei/v1/player" ||
                    uri.AbsolutePath == "/videoplayback") key += " " + uri.AbsolutePath;
                if (uri.AbsolutePath.EndsWith(".m3u8",StringComparison.OrdinalIgnoreCase)) key += " playlist";
                if (twitch && e.Response.StatusCode >= 200 && e.Response.StatusCode < 300 &&
                    (uri.Host == "usher.ttvnw.net" || uri.Host == "usher.twitch.tv") &&
                    uri.AbsolutePath.EndsWith("/channel/hls/" + observedChannel + ".m3u8", StringComparison.OrdinalIgnoreCase))
                    livePlaylist = true;
                int count;
                videoResponses.TryGetValue(key, out count);
                videoResponses[key] = count + 1;
            };
        }

        const string Inspect = @"(() => {
            const v = document.querySelector('video');
            const visible = el => {
                if (!el || getComputedStyle(el).visibility === 'hidden' || getComputedStyle(el).opacity === '0') return false;
                const r=el.getBoundingClientRect();
                return r.width>1 && r.height>1 && r.bottom>0 && r.top<innerHeight && r.right>0 && r.left<innerWidth;
            };
            const selectors = ['ytd-ad-slot-renderer','ytd-promoted-sparkles-web-renderer',
                'ytd-display-ad-renderer','ytd-promoted-video-renderer','#masthead-ad',
                '.ytp-ad-overlay-container .ytp-ad-overlay-image', 'ytd-in-feed-ad-layout-renderer'];
            const slots = [...document.querySelectorAll(selectors.join(','))];
            const dialogs = [...document.querySelectorAll('tp-yt-paper-dialog, [role=dialog], ytd-enforcement-message-view-model, yt-playability-error-supported-renderers, .ytp-error')].filter(visible);
            const text = dialogs.map(el => el.innerText).join(' ') + ' ' + (document.querySelector('ytd-enforcement-message-view-model')?.innerText || '');
            return {
                id:new URL(location.href).searchParams.get('v'), ended:v?.ended, host:location.hostname, title:document.title.slice(0,110), state:document.readyState,
                player:!!document.querySelector('#movie_player'),
                video:!!v, paused:v?.paused, ready:v?.readyState, seconds:v?.currentTime,
                duration:Number.isFinite(v?.duration) ? v.duration : null, error:v?.error?.code,
                adPlaying:!!document.querySelector('#movie_player.ad-showing, #movie_player.ad-interrupting'),
                videoVisible:visible(v),
                adLabel:[...document.querySelectorAll('.ytp-ad-badge,.ytp-ad-text,.ytp-ad-preview-text,.ytp-ad-skip-button,.ytp-skip-ad-button')].some(visible),
                slots:slots.length, visibleAds:slots.filter(visible).length,
                warning:/ad blockers|bloqueadores de anuncios|blocked after|bloqueará (?:después|tras)/i.test(text),
                consent:location.hostname === 'consent.youtube.com' || !!document.querySelector('ytd-consent-bump-v2-lightbox'),
                dialog:dialogs.map(el=>el.innerText?.slice(0,250)).slice(0,2),
                errorMessage:document.querySelector('.ytp-error,yt-playability-error-supported-renderers')?.innerText.trim().slice(0,260)
            };
        })()";

        sealed class Playback {
            public string id {get;set;}
            public string title {get;set;}
            public string error {get;set;}
            public bool started {get;set;}
            public bool finished {get;set;}
            public bool warned {get;set;}
            public bool sawAd {get;set;}
            public int adStates {get;set;}
            public int adFrames {get;set;}
            public double adSeconds {get;set;}
            public double intervalMax {get;set;}
            public bool consent {get;set;}
            public double seconds {get;set;}
            public double duration {get;set;}
            public int samples {get;set;}
            public ulong ads {get;set;}
            public ulong trackers {get;set;}
            public ulong tab {get;set;}
            public int slots {get;set;}
            public Dictionary<string, int> responses {get;set;}
        }

        async Task TestYouTube() {
            Log("YouTube watch test, fresh InPrivate profile, one continuous session");
            var sequence = new List<Playback>();
            Surface same = null;
            foreach (var id in Playlist) {
                var report = new Playback { id = id, error = "", tab = current.active };
                bool askedToPlay = false;
                double previous = -1, lastLogged = -5, lastSample = -1;
                int failures = 0;
                videoResponses.Clear();
                Log("Playing " + id + " in tab " + current.active);
                Send("go", 0, "https://www.youtube.com/watch?v=" + id);
                await Until(() => pages.ContainsKey(current.active) && pages[current.active].ready.IsCompleted, "browser prepared", 110);
                var page = pages[current.active];
                await page.ready;
                if (same == null) same = page;
                Require(object.ReferenceEquals(page, same) && page.Web.Profile.IsInPrivateModeEnabled,
                    "same tab, controller and InPrivate session");
                var clock = System.Diagnostics.Stopwatch.StartNew();
                while (clock.Elapsed.TotalSeconds < 320) {
                    await Task.Delay(280);
                    if (!String.IsNullOrEmpty(current.Current.error)) { report.error = current.Current.error; break; }
                    string sample = await page.Web.ExecuteScriptAsync(Inspect);
                    if (sample == "null") continue;
                    var state = core.Json.Deserialize<Sample>(sample);
                    if (state == null) continue;
                    if (state.consent) { report.consent = true; Log("Consent required"); break; }
                    if (state.id != id) {
                        if (clock.Elapsed.TotalSeconds > 35 || report.samples > 0) {
                            report.error = "Unexpected navigation or no matching video";
                            break;
                        }
                        continue;
                    }
                    report.samples++;
                    double now = clock.Elapsed.TotalSeconds;
                    if (lastSample >= 0) report.intervalMax = Math.Max(report.intervalMax, now-lastSample);
                    lastSample = now;
                    report.title = state.title;
                    report.slots = Math.Max(report.slots, state.slots);
                    if (state.adPlaying) {
                        report.adStates++;
                        if (state.videoVisible && state.ready >= 2 && state.seconds > 0 && !state.paused) {
                            report.adFrames++;
                            report.adSeconds = Math.Max(report.adSeconds, state.seconds);
                        }
                    }
                    if ((!report.warned && state.warning) || (!report.sawAd && (state.adPlaying || state.adLabel || state.visibleAds > 0)))
                        Log("Observation " + sample);
                    report.warned |= state.warning;
                    report.sawAd |= state.adPlaying || state.adLabel || state.visibleAds > 0;
                    if (report.warned) break;
                    if (state.video && !state.adPlaying) {
                        if (state.ready >= 2 && state.paused && !askedToPlay && state.seconds == 0 && clock.Elapsed.TotalSeconds > 5) {
                            askedToPlay = true;
                            await page.Web.ExecuteScriptAsync("document.querySelector('video')?.play().catch(()=>{})");
                        }
                        if (previous >= 0 && !state.paused && state.seconds > previous + 0.05 && state.seconds >= 2)
                            report.started = true;
                        previous = state.seconds;
                        report.seconds = Math.Max(report.seconds, previous);
                        report.duration = state.duration ?? 0;
                        if (state.seconds >= lastLogged+5) {
                            lastLogged = state.seconds;
                            Log(String.Format(System.Globalization.CultureInfo.InvariantCulture, "{0}  {1:F1}/{2:F1} s", id, state.seconds, report.duration));
                        }
                        if (state.ended) { report.finished = report.started; break; }
                    }
                    if (!String.IsNullOrEmpty(state.errorMessage)) {
                        failures++;
                        if (failures > 16) { report.error = state.errorMessage; break; }
                    } else failures = 0;
                    if (!report.started && clock.Elapsed.TotalSeconds > 70) {report.error="Playback timeout"; break;}
                }
                if (!report.finished && report.error == "" && !report.warned && !report.consent)
                    report.error = "End of video not observed";
                var sync = core.Event("sync", 0, "");
                report.ads = sync.state.Current.ads;
                report.trackers = sync.state.Current.trackers;
                report.responses = new Dictionary<string,int>(videoResponses);
                sequence.Add(report);
                File.WriteAllText(Path.Combine(folder,"video.json"), core.Json.Serialize(sequence));
                Log(core.Json.Serialize(new {report.id,report.title,report.started,report.finished,report.seconds,
                    report.duration,report.samples,report.ads,report.trackers,report.warned,report.sawAd,report.adStates,
                    report.adFrames,report.adSeconds,report.consent,report.error}));
                if (!report.finished || report.warned || report.sawAd || report.consent) Environment.ExitCode = 2;
                if (report.warned || report.consent) break;
            }
        }
        public class Sample {
            public string id {get;set;}
            public string title {get;set;}
            public bool consent {get;set;}
            public bool warning {get;set;}
            public bool adPlaying {get;set;}
            public bool videoVisible {get;set;}
            public bool adLabel {get;set;}
            public bool video {get;set;}
            public bool paused {get;set;}
            public bool ended {get;set;}
            public int slots {get;set;}
            public int visibleAds {get;set;}
            public int ready {get;set;}
            public double seconds {get;set;}
            public double? duration {get;set;}
            public string errorMessage {get;set;}
        }
    }
}
