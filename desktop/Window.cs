// The WinForms adapter owns Microsoft WebView2 controls and forwards events to Blood.
// The native toolbar works without a web runtime. No document gets a host channel.
using System;
using System.Collections.Generic;
using System.Drawing;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text;
using System.Threading.Tasks;
using System.Windows.Forms;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

[assembly: AssemblyProduct("Mochi Browser")]
[assembly: AssemblyVersion("0.1.2.0")]
[assembly: AssemblyFileVersion("0.1.2.0")]
#if QA
[assembly: AssemblyTitle("Mochi Browser · Pruebas locales")]
[assembly: AssemblyInformationalVersion("0.1.2-qa")]
#else
[assembly: AssemblyTitle("Mochi Browser")]
[assembly: AssemblyInformationalVersion("0.1.2")]
#endif

namespace Mochi {
    internal sealed partial class BrowserWindow : Form {
        [DllImport("dwmapi.dll")]
        static extern int DwmSetWindowAttribute(IntPtr hwnd, int attribute, ref int value, int size);

        sealed class Surface {
            internal WebView2 control;
            internal ulong id, navigationId;
            internal string address = "", script = "";
            internal int generation, config;
            internal Task ready;
            internal bool disposed;
            internal CoreWebView2 Web {get {return control.CoreWebView2;}}
        }
        readonly string profile;
        readonly string initial;
        readonly ChromeSurface toolbar;
        readonly Dictionary<ulong, Surface> pages = new Dictionary<ulong, Surface>();
        readonly Timer counts = new Timer { Interval = 180 };
        CoreWebView2Environment environment;
        Task<CoreWebView2Environment> runtime;
        readonly EngineLoop core;
        State current;
        string privacyScript, slotScript, cosmeticScript;
        int revision;
        bool ready, closing;
        static bool measureOnly;
        static long entryTimestamp;
        int top { get { return toolbar.HeaderHeight; } }

        [System.Diagnostics.Conditional("QA")]
        internal static void Timing(string stage) {
#if QA
            Measure(stage);
#endif
        }

        internal BrowserWindow(string storage, string address, EngineLoop engine) {
            Timing("form");
            core = engine;
            profile = storage;
            initial = address;
            Text = "Mochi";
            StartPosition = FormStartPosition.CenterScreen;
            MinimumSize = new Size(680, 505);
            var work = Screen.PrimaryScreen.WorkingArea;
            Size = new Size(Math.Min(1280, work.Width - 48), Math.Min(880, work.Height - 48));
            BackColor = Color.FromArgb(255, 244, 248);
            Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath);
            AutoScaleMode = AutoScaleMode.None;
            Timing("window");
            toolbar = new ChromeSurface(Send);
            Timing("controls");
            Controls.Add(toolbar);
            KeyPreview = true;
            KeyDown += Shortcut;
            counts.Tick += delegate { counts.Stop(); if (ready && !closing) Send("sync"); };
            Load += delegate {
                try { Initialize(); }
                catch (Exception error) { Failure(error); BeginInvoke(new Action(Close)); }
            };
            Shown += delegate {
                Timing("shown");
                if (!ready) return;
                if (String.IsNullOrEmpty(initial)) toolbar.search.Focus();
                toolbar.Update();
                Timing("interactive");
                if (measureOnly) {
                    ReportStartup(System.Diagnostics.Stopwatch.GetTimestamp());
                    BeginInvoke(new Action(Close));
                    return;
                }
#if QA
                BeginInvoke(new Action(RunTests));
#endif
            };
            Resize += delegate { Place(); };
            FormClosed += delegate {
                closing = true;
                counts.Dispose();
                foreach (var page in pages.Values) DisposePage(page);
                pages.Clear();
            };
        }

        // Optional release measurement. Follow the ordinary startup path up to
        // the first painted, interactive home, then emit only clock ticks.
        void ReportStartup(long shown) {
            if (toolbar.FrameCount==0 || !toolbar.search.CanFocus || !toolbar.search.Enabled ||
                !toolbar.address.IsHandleCreated || current==null || !current.Current.home) {
                Environment.ExitCode=3;
                return;
            }
            string line=String.Format(CultureInfo.InvariantCulture,"{0} {1} {2}\n",
                System.Diagnostics.Stopwatch.Frequency, entryTimestamp, shown);
            byte[] bytes=Encoding.ASCII.GetBytes(line);
            using (var output=Console.OpenStandardOutput()) output.Write(bytes,0,bytes.Length);
        }

        static string Resource(string name) {
            using (var stream = Assembly.GetExecutingAssembly().GetManifestResourceStream(name))
            using (var reader = new StreamReader(stream, Encoding.UTF8)) return reader.ReadToEnd();
        }
        static byte[] RandomBytes(int count) {
            var data = new byte[count];
            using (var gen = RandomNumberGenerator.Create()) gen.GetBytes(data);
            return data;
        }
        void Initialize() {
            Timing("load");
            int caption = ColorTranslator.ToWin32(Color.FromArgb(253, 211, 228));
            int ink = ColorTranslator.ToWin32(Color.FromArgb(107, 54, 82));
            DwmSetWindowAttribute(Handle, 35, ref caption, 4);
            DwmSetWindowAttribute(Handle, 36, ref ink, 4);
            core.WaitForStartup();
            Timing("engine");
            toolbar.Arrange();
            ready = true;
            Send("sync");
            Timing("ready");
            if (!String.IsNullOrEmpty(initial)) Send("go", 0, initial);
        }

        // WebView2 is needed only for a website. All local actions, including
        // opening the first URL, are processed by Blood before waiting on it.
        async Task Runtime() {
            if (runtime == null) {
                var seed = RandomBytes(16);
                privacyScript = Resource("privacy.js").Replace("__SESSION_WORDS__", String.Join(",",
                    Enumerable.Range(0, 4).Select(i => BitConverter.ToUInt32(seed, i*4).ToString(CultureInfo.InvariantCulture))));
                runtime = CoreWebView2Environment.CreateAsync(null, Path.Combine(profile, "WebView"));
            }
            try { environment = await runtime; }
            catch { runtime = null; throw; }
            Timing("runtime");
        }

        void Send(string cmd, ulong id = 0, string value = "") {
            if (closing || !ready) return;
            try {
                Reply response = core.Event(cmd, id, value);
                current = response.state;
                if (response.action.save) {
                    try { core.Save(); }
                    catch (IOException) { Notify("No se pudieron guardar las preferencias."); }
                    catch (UnauthorizedAccessException) { Notify("No hay acceso a la carpeta del perfil."); }
                }
                toolbar.Display(response);
                Place();
                if (response.action.effect != "") RunAction(response.action);
            } catch (Exception e) { Failure(e); }
        }
        void Notify(string message) {
            if (ready && !closing) toolbar.Notify(message);
        }
        void Failure(Exception ex) {
            if (closing) return;
#if QA
            TestFailure(ex);
#else
            if (ready) Notify("No se completó la operación. " + ex.Message);
            else MessageBox.Show(this, "No se pudo iniciar Mochi.\n\n" + ex.Message,
                "Mochi", MessageBoxButtons.OK, MessageBoxIcon.Error);
#endif
        }
        void Place() {
            if (current == null || closing || WindowState == FormWindowState.Minimized) return;
            Tab tab = current.Current;
            Text = (tab.home ? "Nueva pestaña" : tab.title) + "  ·  Mochi";
            foreach (var item in pages.Values) {
                var control = item.control;
                bool show = tab.id == item.id && !tab.home && current.panel == ""
                    && tab.error == "" && item.ready != null && item.ready.Status == TaskStatus.RanToCompletion;
                if (show) {
                    control.Bounds = new Rectangle(0, top, ClientSize.Width, Math.Max(1, ClientSize.Height - top));
                    if (!control.Visible) { control.Visible = true; control.BringToFront(); }
                } else if (control.Visible) control.Visible = false;
            }
        }
        void DisposePage(Surface item) {
            item.disposed = true;
            item.control.Dispose();
        }
        bool Active(ulong id) { return current != null && current.active == id && !closing; }
        async void RunAction(Command action) {
            if (String.IsNullOrEmpty(action.effect) || closing) return;
            Surface item;
            pages.TryGetValue(action.id, out item);
            try {
                switch (action.effect) {
                    case "close":
                        if (item != null) { pages.Remove(action.id); DisposePage(item); }
                        break;
                    case "focus": FocusAddress(); break;
                    case "copy":
#if QA
                        Log("Copy requested by the UI");
#else
                        Clipboard.SetText(action.value);
                        Notify("Enlace copiado");
#endif
                        break;
                    case "load":
                        if (item == null) {
                            item = new Surface { id = action.id, control = new WebView2 { Visible = false,
                                DefaultBackgroundColor = BackColor, AllowExternalDrop = false } };
                            pages.Add(action.id, item);
                            Controls.Add(item.control);
                            item.ready = Prepare(item);
                        }
                        int generation = ++item.generation;
                        await item.ready;
                        if (item.disposed || item.generation != generation || closing) return;
                        Place();
                        item.Web.Navigate(action.value);
                        if (Active(item.id)) item.control.Focus();
                        break;
                    case "refresh":
                    case "protection":
                        int version = ++revision;
                        foreach (var tab in pages.Values.ToArray()) {
                            if (tab.disposed) continue;
                            await tab.ready;
                            if (version != revision || closing) return;
                            if (!tab.disposed) await ConfigureScript(tab);
                        }
                        if (version == revision && item != null && !item.disposed && Active(item.id) && !current.Current.home) item.Web.Reload();
                        break;
                    default:
                        if (item == null || item.disposed) return;
                        await item.ready;
                        if (item.disposed || closing) return;
                        var web = item.Web;
                        switch (action.effect) {
                            case "back": if (web.CanGoBack) web.GoBack(); break;
                            case "forward": if (web.CanGoForward) web.GoForward(); break;
                            case "stop": web.Stop(); break;
                            case "reload": web.Reload(); break;
                            case "downloads": web.OpenDefaultDownloadDialog(); break;
                            case "find": await web.Find.StartAsync(environment.CreateFindOptions()); break;
                            case "zoom": item.control.ZoomFactor = Int32.Parse(action.value, CultureInfo.InvariantCulture)/100.0; break;
                            case "read": await OpenReader(item); break;
                        }
                        break;
                }
            } catch (Exception ex) {
                if (closing || (item != null && item.disposed)) return;
                if (action.effect == "load" && item != null) {
                    pages.Remove(item.id);
                    DisposePage(item);
                    Send("finish", item.id, "No se pudo iniciar la vista web");
                }
                Failure(ex);
            }
        }

        async Task OpenReader(Surface page) {
            ulong navigation = page.navigationId;
            string result = await page.Web.ExecuteScriptAsync(
                "(() => {const root=document.querySelector('article,main,[role=main]')||document.body;" +
                "return root ? root.outerHTML.slice(0,1000000) : '';})()");
            if (!Active(page.id) || page.disposed || navigation != page.navigationId) return;
            string html = core.Json.Deserialize<string>(result) ?? "";
            string blocks = core.Reader(html);
            toolbar.blocks = core.Json.Deserialize<ReadingBlock[]>(blocks) ?? new ReadingBlock[0];
            Send("panel", page.id, "reader");
        }
        async Task ConfigureScript(Surface item) {
            int ticket = ++item.config;
            if (item.script != "") {
                item.Web.RemoveScriptToExecuteOnDocumentCreated(item.script);
                item.script = "";
            }
            string script = current.prefs.fingerprint ? privacyScript : "";
            if (current.prefs.ads) {
                // Only a fixed list of supported video hosts can enter the script.
                // Do not expose saved exceptions, bookmarks or other profile data.
                var hosts = new List<string> { "www.youtube.com", "m.youtube.com", "youtube.com" };
#if QA
                if (!youtube && !twitch && site != null) hosts.Add("127.0.0.1");
#endif
                hosts.RemoveAll(host => current.prefs.paused.Contains(host));
                if (slotScript == null) slotScript = Resource("placements.js");
                script += "\n" + slotScript.Replace("__VIDEO_HOSTS__", core.Json.Serialize(hosts));
                hosts.AddRange(new[] {"www.youtube-nocookie.com", "youtube-nocookie.com",
                    "www.twitch.tv", "twitch.tv", "m.twitch.tv", "player.twitch.tv"});
                hosts.RemoveAll(host => current.prefs.paused.Contains(host));
                if (cosmeticScript == null) cosmeticScript = Resource("video.js");
                script += "\n" + cosmeticScript.Replace("__COSMETIC_HOSTS__", core.Json.Serialize(hosts));
            }
            if (script != "") {
                string id = await item.Web.AddScriptToExecuteOnDocumentCreatedAsync(script);
                if (closing || item.disposed) return;
                if (ticket == item.config) item.script = id;
                else item.Web.RemoveScriptToExecuteOnDocumentCreated(id);
            }
        }
        async Task Prepare(Surface page) {
            await Runtime();
            if (page.disposed || closing) return;
            var options = environment.CreateCoreWebView2ControllerOptions();
            options.ProfileName = "MochiPages";
            options.IsInPrivateModeEnabled = true;
            await page.control.EnsureCoreWebView2Async(environment, options);
            if (page.disposed || closing) return;
            var web = page.Web;
            web.Settings.IsWebMessageEnabled = false;
            web.Settings.AreHostObjectsAllowed = false;
            web.Settings.IsPasswordAutosaveEnabled = false;
            web.Settings.IsGeneralAutofillEnabled = false;
            web.Settings.IsStatusBarEnabled = true;
#if QA
            if (youtube || twitch) ObserveVideo(page);
#endif
            // Route accelerator keys from the HWND hosted by WebView2.
            page.control.KeyDown += Shortcut;
            web.LaunchingExternalUriScheme += (o, e) => { e.Cancel = true; };
            web.NewWindowRequested += (o, e) => {
                e.Handled = true;
                if (closing || page.disposed || !e.IsUserInitiated || !BloodCore.Allowed(e.Uri)) return;
                if (Blocked(page, e.Uri, 17)) return;
                string target = e.Uri;
                BeginInvoke(new Action(() => { if (!page.disposed) Send("popup", page.id, target); }));
            };
            web.PermissionRequested += (o, e) => {
                if (!e.IsUserInitiated) e.State = CoreWebView2PermissionState.Deny;
            };
            web.NavigationStarting += (o, e) => {
                if (page.disposed || closing || !BloodCore.Allowed(e.Uri)) { e.Cancel = true; return; }
                page.navigationId = e.NavigationId;
                page.address = e.Uri;
                Send(e.IsRedirected ? "source" : "start", page.id, e.Uri);
            };
            web.SourceChanged += delegate {
                if (page.disposed || closing || !BloodCore.Allowed(web.Source)) return;
                page.address = web.Source;
                Send("source", page.id, page.address);
            };
            web.HistoryChanged += delegate {
                if (!page.disposed && !closing)
                    Send("navigation", page.id, (web.CanGoBack ? "b" : "") + (web.CanGoForward ? "f" : ""));
            };
            web.DocumentTitleChanged += delegate {
                if (page.disposed || closing) return;
                string title = web.DocumentTitle ?? "";
                Send("title", page.id, title.Length > 300 ? title.Substring(0,300) : title);
            };
            web.NavigationCompleted += (o, e) => {
                if (page.disposed || closing || e.NavigationId != page.navigationId) return;
                // A reload need not raise DocumentTitleChanged if the title is unchanged.
                if (e.IsSuccess) {
                    string title = web.DocumentTitle ?? "";
                    Send("title", page.id, title.Length > 300 ? title.Substring(0,300) : title);
                }
                Send("finish", page.id, e.IsSuccess ? "" : e.WebErrorStatus.ToString());
            };
            web.ProcessFailed += (o, e) => {
                if (page.disposed || closing) return;
                if (e.ProcessFailedKind == CoreWebView2ProcessFailedKind.RenderProcessExited)
                    Send("finish", page.id, "Se cerró el proceso de esta pestaña");
            };
            web.AddWebResourceRequestedFilter("*", CoreWebView2WebResourceContext.All,
                CoreWebView2WebResourceRequestSourceKinds.All);
            web.WebResourceRequested += (o, e) => {
                if (closing || page.disposed) return;
                string uri = e.Request.Uri;
                if (e.ResourceContext == CoreWebView2WebResourceContext.Document &&
                    String.Equals(uri.Split('#')[0], page.address.Split('#')[0], StringComparison.Ordinal)) return;
                if (Blocked(page, uri, (int)e.ResourceContext))
                    e.Response = environment.CreateWebResourceResponse(null, 403, "Blocked", "Cache-Control: no-store\r\n");
            };
            await ConfigureScript(page);
        }
        bool Blocked(Surface page, string address, int context) {
            try {
                if (!core.Block(page.id, address, context)) return false;
                counts.Start();
                return true;
            } catch (Exception error) { Failure(error); return true; }
        }
        void FocusAddress() {
            if (!ready || closing) return;
            toolbar.FocusAddress();
        }
        void Shortcut(object sender, KeyEventArgs key) {
            if (key.Handled || !ready || closing) return;
            string cmd = "", value = "";
            if (key.Control && !key.Alt) {
                switch (key.KeyCode) {
                    case Keys.L: cmd = "address"; break;
                    case Keys.T: cmd = key.Shift ? "restore" : "new"; break;
                    case Keys.W: cmd = "close"; break;
                    case Keys.D: cmd = "star"; break;
                    case Keys.J: cmd = "downloads"; break;
                    case Keys.F: cmd = "find"; break;
                    case Keys.R: cmd = "reload"; break;
                    case Keys.Tab: cmd = key.Shift ? "prev" : "next"; break;
                    case Keys.H: cmd = "panel"; value = "history"; break;
                    case Keys.B: cmd = "panel"; value = "bookmarks"; break;
                    case Keys.Oemplus: case Keys.Add: cmd = "zoom"; value = "+"; break;
                    case Keys.OemMinus: case Keys.Subtract: cmd = "zoom"; value = "-"; break;
                    case Keys.D0: case Keys.NumPad0: cmd = "zoom"; value = "0"; break;
                }
            } else if (key.Alt && key.KeyCode == Keys.Left) cmd = "back";
            else if (key.Alt && key.KeyCode == Keys.Right) cmd = "forward";
            else if (key.Alt && key.KeyCode == Keys.Home) cmd = "home";
            else if (key.KeyCode == Keys.F5) cmd = "reload";
            if (cmd == "") return;
            key.SuppressKeyPress = true;
            key.Handled = true;
            BeginInvoke(new Action(() => { if (cmd == "address") FocusAddress(); else Send(cmd, 0, value); }));
        }

        [STAThread]
        static int Main(string[] args) {
            entryTimestamp=System.Diagnostics.Stopwatch.GetTimestamp();
            measureOnly=args.Length==1 && args[0]=="--medir-inicio";
            Timing("main");
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            Timing("styles");
            string folder = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                "MochiBlood");
#if QA
            folder = TestProfile(args);
#endif
            string address = args.Length == 1 && !measureOnly ? args[0] : "";
            using (var engine = new EngineLoop(folder))
            using (var frame = new BrowserWindow(folder, address, engine)) Application.Run(frame);
            return Environment.ExitCode;
        }
    }
}
