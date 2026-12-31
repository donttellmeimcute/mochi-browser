// Compiled only for local integration tests. No test endpoints in the shipping binary.
using System;
using System.IO;
using System.Drawing;
using System.Linq;
using System.Threading.Tasks;
using System.Windows.Forms;
using System.Diagnostics;
using System.Collections.Generic;
using System.Globalization;
using Microsoft.Web.WebView2.Core;

namespace Mochi {
    internal sealed partial class ChromeSurface {
        internal void TestClick(string cmd,string value) {
            Refresh();
            var h=hits.Find(button=>button.cmd==cmd && button.value==value);
            for (int n=0; n<12 && scroll.Visible &&
                 (h==null || h.area.Y+h.area.Height/2>=H); n++) {
                int old=scroll.Value;
                OnMouseWheel(new MouseEventArgs(MouseButtons.None,0,Px(W/2),Px(H/2),-240));
                if (old==scroll.Value) break;
                Refresh();
                h=hits.Find(button=>button.cmd==cmd && button.value==value);
            }
            if (h==null || h.area.Y+h.area.Height/2>=H) throw new Exception("Button not found: "+cmd+" "+value);
            var args=new MouseEventArgs(MouseButtons.Left,1,Px(h.area.X+h.area.Width/2),Px(h.area.Y+h.area.Height/2),0);
            OnMouseDown(args);
            OnMouseUp(args);
        }
        internal bool ValidHome() {
            return Home && FrameCount>0 && search.Visible && search.IsHandleCreated &&
                address.IsHandleCreated && Values.All(v=>hits.Exists(h=>h.value==v)) &&
                hits.TrueForAll(h=>h.area.Left>=0 && h.area.Right<=W+1 && h.area.Bottom<=H+1);
        }
    }

    internal sealed partial class BrowserWindow {
        static string folder, site;
        static bool finishing, relaunch, startup, youtube, twitch, localLive, localBreak;
        static long started;
        static readonly Dictionary<string, long> timings = new Dictionary<string, long>();
        static void Measure(string stage) {
            lock (timings) {
                if (!timings.ContainsKey(stage)) timings[stage] = Stopwatch.GetTimestamp();
            }
        }
        static string TestProfile(string[] args) {
            folder = Path.GetFullPath(args[0]);
            startup = args.Length > 3 && args[2] == "startup";
            if (startup) started = Int64.Parse(args[3], CultureInfo.InvariantCulture);
            site = "http://127.0.0.1:" + Int32.Parse(args[1]);
            relaunch = args.Length > 2 && args[2] == "relaunch";
            youtube = args.Length > 2 && args[2] == "youtube";
            localLive = args.Length > 2 && args[2] == "local-hls";
            localBreak = args.Length > 2 && args[2] == "local-break";
            twitch = args.Length > 2 && (args[2] == "twitch" || args[2] == "directory");
            if (twitch) {
                directoryTest = args[2] == "directory";
                if (args.Length > 3) channelNames = args[3].Split(',');
                if (args.Length > 4) required = Int32.Parse(args[4]);
                if (args.Length > 5) observationSeconds = Math.Max(30, Math.Min(600, Int32.Parse(args[5])));
                simulateLabel = args.Length > 6 && args[6] == "simular-rotulo";
            }
            Directory.CreateDirectory(folder);
            return Path.Combine(folder, "profile");
        }
        static void Log(string line) { File.AppendAllText(Path.Combine(folder, "qa.log"), line + "\n"); }
        void TestFailure(Exception ex) {
            if (finishing) return;
            Log("FAIL " + ex);
            finishing = true;
            Environment.ExitCode = 1;
            if (IsHandleCreated && !IsDisposed) BeginInvoke(new Action(Close));
        }
        static void Require(bool ok, string task) {
            if (!ok) throw new Exception(task);
            Log("OK " + task);
        }
        async Task Until(Func<bool> condition, string task, int seconds = 45) {
            var end = DateTime.UtcNow.AddSeconds(seconds);
            while (!condition()) {
                if (DateTime.UtcNow > end) {
                    Log("State: " + core.Json.Serialize(current));
                    throw new TimeoutException(task);
                }
                await Task.Delay(100);
            }
            Log("OK " + task);
        }
        async Task CaptureToolbar(string file) {
            await Task.Delay(280);
            using (var bitmap = new Bitmap(toolbar.Width, toolbar.Height)) {
                toolbar.DrawToBitmap(bitmap, toolbar.ClientRectangle);
                bitmap.Save(Path.Combine(folder,file+".png"),System.Drawing.Imaging.ImageFormat.Png);
            }
        }
        async Task ClickUI(string cmd, string value = "") {
            toolbar.TestClick(cmd,value);
            await Task.Delay(150);
        }
        async Task WaitForPage(string title) {
            await Until(() => current.Current.title == title && !current.Current.loading &&
                current.Current.error == "" && pages.ContainsKey(current.active), "load " + title);
            await Task.Delay(400);
        }
        async Task<string> ReadGraphics() {
            return await pages[current.active].Web.ExecuteScriptAsync("snapshot()");
        }
        void CheckSnapshotErrors() {
            foreach (string bad in new[] {"", "2:M2,", "3:M1,", "2:M1", "99999999:M1,", "99999999999999:",
                                           "2:M1,0:,1:z,", "2:M1,0:,1:0,0:,1:2,"}) {
                bool rejected=false;
                try { Snapshot.Parse(System.Text.Encoding.UTF8.GetBytes(bad)); }
                catch (InvalidDataException) {rejected=true;}
                Require(rejected, "reject malformed native packet");
            }
        }
        async void RunTests() {
            try {
                if (localBreak) {
                    await TestLocalBreak();
                    finishing = true;
                    Close();
                    return;
                }
                if (localLive) {
                    toolbar.address.Text = site + "/player";
                    toolbar.Submit(toolbar.address);
                    await WaitForPage("Prueba multimedia");
                    var web = pages[current.active].Web;
                    Require(web.Profile.IsInPrivateModeEnabled,"local HLS uses private storage");
                    await web.ExecuteScriptAsync("document.getElementById('go').click(); true");
                    await Until(() => current.Current.title == "Vídeo activo","moving HLS playlist",35);
                    Require(current.Current.ads>0 && current.Current.trackers>0,"HLS ad and tracker blocked");
                    Log("HLS PASSED");
                    finishing = true;
                    Close();
                    return;
                }
                if (youtube || twitch) {
                    if (youtube) await TestYouTube();
                    else if (directoryTest) await TestDirectory();
                    else await TestTwitch();
                    finishing = true;
                    Close();
                    return;
                }
                if (startup) {
                    if (!toolbar.ValidHome() || !ready) throw new Exception("Incomplete native home");
                    toolbar.search.Text = "www.example.org";
                    if (toolbar.search.Text != "www.example.org" || !toolbar.search.Enabled) throw new Exception("Input unavailable");
                    toolbar.search.Clear();
                    toolbar.TestClick("new","");
                    if (current.tabs.Length != 2) throw new Exception("New tab not functional");
                    toolbar.address.Text = "https://example.org/";
                    if (core.Event("go", 0, toolbar.address.Text).action.effect != "load") throw new Exception("Cannot dispatch navigation");
                    Timing("verified");
                    var result = new Dictionary<string, double>();
                    foreach (var step in timings)
                        result[step.Key] = Math.Round(step.Value * 1000.0 / Stopwatch.Frequency - started / 1000000.0, 2);
                    File.WriteAllText(Path.Combine(folder, "startup.json"), core.Json.Serialize(result));
                    finishing = true;
                    Close();
                    return;
                }
                await Task.Delay(500);
                Require(current.tabs.Length == 1 && current.Current.home, "single home tab");
                Require(ready && runtime == null && toolbar.ValidHome(), "native shell ready before the web runtime");
                CheckSnapshotErrors();
                if (relaunch) {
                    Require(current.prefs.provider=="brave" && current.prefs.aggressive, "settings retained on relaunch");
                    Require(current.historyCount == 0 && !current.can_restore, "activity not restored");
                    Require(current.prefs.bookmarks.Length == 1 && current.prefs.bookmarks[0].address == site + "/first",
                        "favorite persisted across restarts");
                    Send("link", 0, current.prefs.bookmarks[0].address);
                    await WaitForPage("Fresa");
                    var fingerprint = await ReadGraphics();
                    File.WriteAllText(Path.Combine(folder, "next.txt"), fingerprint);
                    Require(fingerprint != File.ReadAllText(Path.Combine(folder, "session.txt")), "new seed on relaunch");
                    Require(fingerprint == await ReadGraphics(), "new seed stable in second process");
                    var empty = await pages[current.active].Web.ExecuteScriptAsync(
                        "localStorage.getItem('mochi-test') === null && !document.cookie.includes('qa-cookie')");
                    Require(empty == "true", "old private storage and cookie not visible");
                    Require(current.Current.ads > 0 && current.Current.trackers > 0, "filtering active after restart");
                    Log("RELAUNCHED");
                    finishing = true;
                    Close();
                    return;
                }
                await CaptureToolbar("inicio");
                Require(toolbar.ValidHome(), "native home and shortcuts");
                await ClickUI("new");
                Require(current.tabs.Length == 2 && current.active == 2, "new tab from UI");
                toolbar.address.Text = site + "/first";
                toolbar.Submit(toolbar.address);
                await WaitForPage("Fresa");
                var page = pages[current.active];
                Require(!page.Web.Settings.IsWebMessageEnabled && !page.Web.Settings.AreHostObjectsAllowed, "external page isolated");
                Require(page.Web.Profile.IsInPrivateModeEnabled, "private content profile");
                Require(page.control.Visible && page.control.Top == top && top > 0, "content aligned with toolbar");
                Require(current.Current.ads > 0 && current.Current.trackers > 0, "ad and tracker counts");
                Require(await page.Web.ExecuteScriptAsync("window.ordinary === true") == "true", "ordinary resource arrived");
                var saved = await page.Web.ExecuteScriptAsync(
                    "localStorage.setItem('mochi-test','1');document.cookie='qa-cookie=present;path=/';" +
                    "localStorage.getItem('mochi-test') === '1' && document.cookie.includes('qa-cookie=present')");
                Require(saved == "true", "temporary page storage usable");
                var a = await ReadGraphics();
                Require(a.Length > 20 && a == await ReadGraphics(), "repeated canvas reads stable");
                File.WriteAllText(Path.Combine(folder, "session.txt"), a);
                await ClickUI("star");
                Require(current.prefs.bookmarks.Length == 1, "saved favorite");
                await ClickUI("panel", "privacy");
                Require(current.panel == "privacy" && !page.control.Visible, "shield panel opened");
                await Task.Delay(2400);
                await CaptureToolbar("proteccion");
                await ClickUI("toggle","site");
                await Until(() => current.prefs.paused.Length == 1 && !current.Current.loading, "per-host exception");
                await Task.Delay(350);
                Require(current.Current.ads == 0 && current.Current.trackers == 0, "no filtering for paused host");
                Require(a == await ReadGraphics(), "same origin, same session, same noise");
                Require(await page.Web.ExecuteScriptAsync("localStorage.getItem('mochi-test') === '1'") == "true",
                    "private storage retained in session");
                Send("toggle", 0, "site");
                await WaitForPage("Fresa");
                Require(current.prefs.paused.Length == 0 && current.Current.ads > 0, "filter re-enabled");
                Send("toggle", 0, "fingerprint");
                await Task.Delay(600);
                await WaitForPage("Fresa");
                var plain = await ReadGraphics();
                Require(!current.prefs.fingerprint && a != plain, "graphics switch updates active document");
                Send("toggle", 0, "fingerprint");
                await Task.Delay(600);
                await WaitForPage("Fresa");
                Require(a == await ReadGraphics(), "graphics protection restored");
                Send("panel");
                Send("read");
                await Until(() => current.panel == "reader", "reader view");
                await CaptureToolbar("lectura");
                var body = String.Join(" ", toolbar.blocks.Select(b=>b.text));
                Require(body.Contains("Flores") && !body.Contains("omitir") && !body.Contains("snapshot()"), "reader text and script exclusion");
                Send("panel");
                Send("go", 0, site + "/second");
                await WaitForPage("Durazno");
                Send("back");
                await WaitForPage("Fresa");
                Send("forward");
                await WaitForPage("Durazno");
                Send("go", 0, site.Replace("127.0.0.1", "localhost") + "/first");
                await WaitForPage("Fresa");
                Require(a != await ReadGraphics(), "different site, different graphics noise");
                // Test the monitoring code against known positive and negative controls.
                Send("go", 0, site + "/signals");
                await WaitForPage("Controls");
                var ytControl = core.Json.Deserialize<Sample>(await page.Web.ExecuteScriptAsync(Inspect));
                var liveControl = core.Json.Deserialize<StreamState>(await page.Web.ExecuteScriptAsync(StreamInfo));
                Require(ytControl.adLabel && ytControl.adPlaying && ytControl.warning && ytControl.visibleAds==1,
                    "positive YouTube ad, label, slot and warning controls");
                Require(liveControl.adPlaying && liveControl.offline && liveControl.display && liveControl.adLabel,
                    "positive Twitch display, ad countdown and offline controls");
                await page.Web.ExecuteScriptAsync("document.querySelector('main').replaceChildren()");
                ytControl = core.Json.Deserialize<Sample>(await page.Web.ExecuteScriptAsync(Inspect));
                liveControl = core.Json.Deserialize<StreamState>(await page.Web.ExecuteScriptAsync(StreamInfo));
                Require(!ytControl.adLabel && !ytControl.adPlaying && !ytControl.warning && ytControl.visibleAds==0 &&
                    !liveControl.adPlaying && !liveControl.offline, "negative video controls");
                const string listLength = "['adPlacements','adSlots','playerAds'].map(k=>ytInitialPlayerResponse[k].length).join('')";
                Send("go", 0, site + "/watch?v=sample");
                await WaitForPage("Local player");
                Require(await page.Web.ExecuteScriptAsync(listLength) == "\"000\"", "advertising slots filtered");
                Require(await page.Web.ExecuteScriptAsync("ytInitialPlayerResponse.captions[0]==='cc' && ytInitialPlayerResponse.streamingData.formats[0]==='hd'") == "true",
                    "captions and content untouched");
                Send("toggle",0,"site");
                await Task.Delay(500);
                await WaitForPage("Local player");
                Require(await page.Web.ExecuteScriptAsync(listLength) == "\"111\"", "slot filter observes per-host exception");
                Send("toggle",0,"site");
                await Task.Delay(500);
                await WaitForPage("Local player");
                Send("go", 0, site + "/watch?v=sample&restricted=yes");
                await WaitForPage("Local player");
                Require(await page.Web.ExecuteScriptAsync(listLength) == "\"111\"", "restricted playback left unchanged");
                Send("go", 0, site + "/first");
                await WaitForPage("Fresa");
                Send("home");
                Require(!page.control.Visible, "home hides content");
                Send("close");
                Require(current.tabs.Length == 1 && current.active == 1, "close active tab");
                Send("restore");
                await WaitForPage("Fresa");
                Send("panel", 0, "bookmarks");
                await CaptureToolbar("favoritos");
                Send("panel", 0, "settings");
                await CaptureToolbar("ajustes");
                await ClickUI("provider","brave");
                Require(current.prefs.provider=="brave", "choose search provider");
                Send("panel",0,"privacy");
                await ClickUI("toggle","aggressive");
                Require(current.prefs.aggressive, "aggressive blocking enabled");
                await Task.Delay(550);
                await WaitForPage("Fresa");
                Require(current.Current.ads>0 && current.Current.trackers>0, "filtering after mode change");
                Send("close");
                Size = new System.Drawing.Size(720, 560);
                await Task.Delay(300);
                await CaptureToolbar("compacta");
                Require(toolbar.ValidHome(), "narrow layout does not overflow");
                Log("DONE");
                finishing = true;
                Close();
            } catch (Exception e) { TestFailure(e); }
        }
    }
}
