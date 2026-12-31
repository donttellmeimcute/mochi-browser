// Windows ABI adapter. The decisions and browser state live in mochi_core.dll (Blood).
using System;
using System.Collections.Concurrent;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using System.Web.Script.Serialization;

namespace Mochi {
    // Build the filter index while WinForms creates the window. A Blood handle
    // is thread-local, so all its calls, including disposal, stay on its owner.
    // The UI still waits for every protection decision before releasing a URL.
    internal sealed class EngineLoop : IDisposable {
        readonly BlockingCollection<Action<BloodCore>> calls = new BlockingCollection<Action<BloodCore>>();
        readonly TaskCompletionSource<bool> started = new TaskCompletionSource<bool>();
        readonly Thread owner;
        JavaScriptSerializer json;
        internal JavaScriptSerializer Json {
            get { return json ?? (json = new JavaScriptSerializer { MaxJsonLength = 16777216 }); }
        }

        internal EngineLoop(string folder) {
            owner = new Thread(() => Serve(folder)) { IsBackground = true, Name = "Mochi Blood" };
            owner.Start();
        }
        void Serve(string folder) {
            BloodCore engine;
            try {
                Directory.CreateDirectory(folder);
                engine = new BloodCore(folder);
            } catch (Exception error) {
                started.SetException(error);
                return;
            }
            using (engine) {
                BrowserWindow.Timing("indexed");
                started.SetResult(true);
                foreach (var call in calls.GetConsumingEnumerable()) call(engine);
            }
        }
        internal void WaitForStartup() {
            started.Task.GetAwaiter().GetResult();
        }
        T Request<T>(Func<BloodCore,T> operation) {
            WaitForStartup();
            var response = new TaskCompletionSource<T>();
            calls.Add(engine => {
                try { response.SetResult(operation(engine)); }
                catch (Exception error) { response.SetException(error); }
            });
            return response.Task.GetAwaiter().GetResult();
        }
        internal Reply Event(string cmd, ulong id, string value) {
            return Request(engine => engine.Event(cmd,id,value));
        }
        internal bool Block(ulong tab, string address, int context) {
            return Request(engine => engine.Block(tab,address,context));
        }
        internal string Reader(string html) {
            return Request(engine => engine.Reader(html));
        }
        internal void Save() {
            Request(engine => { engine.Save(); return true; });
        }
        public void Dispose() {
            calls.CompleteAdding();
            owner.Join();
            calls.Dispose();
        }
    }

    internal sealed class BloodCore : IDisposable {
        const string Lib = "mochi_core.dll";
        [DllImport(Lib)] static extern ulong mochi_open(byte[] psl, ulong len);
        [DllImport(Lib)] [return: MarshalAs(UnmanagedType.I1)] static extern bool mochi_close(ulong handle);
        [DllImport(Lib)] static extern ulong mochi_load(ulong h, byte[] data, ulong n, ulong kind);
        [DllImport(Lib)] static extern ulong mochi_config(ulong h, byte[] data, ulong n);
        [DllImport(Lib)] static extern ulong mochi_event(ulong h, byte[] command, ulong length, ulong id, byte[] argument, ulong n);
        [DllImport(Lib)] static extern ulong mochi_preferences(ulong h);
        [DllImport(Lib)] static extern ulong mochi_read(ulong h, [Out] byte[] buffer, ulong n);
        [DllImport(Lib)] static extern ulong mochi_entities(ulong h, byte[] data, ulong n);
        [DllImport(Lib)] static extern ulong mochi_reader(ulong h, byte[] data, ulong n);
        [DllImport(Lib)] static extern ulong mochi_request(ulong h, ulong tab, byte[] address, ulong n, ulong context);
        [DllImport(Lib)] [return: MarshalAs(UnmanagedType.I1)] static extern bool mochi_web_url(byte[] data, ulong n);
        [DllImport(Lib)] static extern int blood_last_trap_code();

        ulong handle;
        readonly string preferences;

        internal BloodCore(string profile) {
            BrowserWindow.Timing("core");
            string lists = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "lists");
            var bytes = File.ReadAllBytes(Path.Combine(lists, "suffixes.dat"));
            handle = mochi_open(bytes, (ulong)bytes.Length);
            Check();
            if (handle == 0) throw new InvalidOperationException("No se pudo iniciar Blood.");
            var entities = File.ReadAllBytes(Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "html_entity_names.csv"));
            if (mochi_entities(handle, entities, (ulong)entities.Length) != 2231)
                throw new InvalidDataException("Tabla de entidades HTML incompleta.");
            BrowserWindow.Timing("tables");
            Load(lists, "easylist.txt", 1);
            Load(lists, "easyprivacy.txt", 2);
            Load(lists, "mochi-ads.txt", 1);
            Load(lists, "mochi-privacy.txt", 2);
            preferences = Path.Combine(profile, "preferencias.json");
            if (File.Exists(preferences) && new FileInfo(preferences).Length <= 2097152) {
                var saved = File.ReadAllBytes(preferences);
                mochi_config(handle, saved, (ulong)saved.Length);
                Check();
            }
        }
        static void Check() {
            int code = blood_last_trap_code();
            if (code != 0) throw new InvalidOperationException("Blood interrumpió la operación (" + code + ").");
        }
        void Load(string lists, string file, ulong kind) {
            var data = File.ReadAllBytes(Path.Combine(lists, file));
            ulong count = mochi_load(handle, data, (ulong)data.Length, kind);
            Check();
            if (count == 0) throw new InvalidDataException("No hay reglas válidas en " + file);
        }
        internal static bool Allowed(string value) {
            if (String.IsNullOrEmpty(value) || value.Length > 8192) return false;
            var data = Encoding.UTF8.GetBytes(value);
            bool ok = mochi_web_url(data, (ulong)data.Length);
            Check();
            return ok;
        }
        internal bool Block(ulong tab, string uri, int context) {
            if (handle == 0 || uri == null || uri.Length > 32768) return false;
            var data = Encoding.UTF8.GetBytes(uri);
            ulong kind = mochi_request(handle, tab, data, (ulong)data.Length, (ulong)context);
            Check();
            return kind != 0;
        }
        byte[] Read(ulong length) {
            Check();
            if (length == 0 || length > 16777216) throw new InvalidDataException("Respuesta inválida de Blood.");
            var output = new byte[length];
            if (mochi_read(handle, output, length) != length) throw new InvalidDataException("Respuesta incompleta.");
            Check();
            return output;
        }
        internal string Reader(string html) {
            byte[] data = Encoding.UTF8.GetBytes(html);
            return Encoding.UTF8.GetString(Read(mochi_reader(handle, data, (ulong)data.Length)));
        }
        internal Reply Event(string cmd, ulong id, string value) {
            var command = Encoding.UTF8.GetBytes(cmd);
            var argument = Encoding.UTF8.GetBytes(value ?? "");
            if (argument.Length > 65536) throw new ArgumentException("El dato es demasiado largo.");
            return Snapshot.Parse(Read(mochi_event(handle,command,(ulong)command.Length,id,argument,(ulong)argument.Length)));
        }
        internal void Save() {
            var data = Read(mochi_preferences(handle));
            if (data.Length > 2097152) throw new IOException("Preferencias demasiado grandes.");
            string path = preferences + "." + Guid.NewGuid().ToString("N") + ".tmp";
            try {
                File.WriteAllBytes(path, data);
                if (File.Exists(preferences)) File.Replace(path, preferences, null);
                else File.Move(path, preferences);
            } finally { if (File.Exists(path)) File.Delete(path); }
        }
        public void Dispose() {
            if (handle != 0) { mochi_close(handle); handle = 0; }
        }
    }

    public class Link {
        public string title {get; set;}
        public string address {get; set;}
    }
    public class Preferences {
        public bool ads {get; set;}
        public bool trackers {get; set;}
        public bool fingerprint {get; set;}
        public bool aggressive {get; set;}
        public string provider {get; set;}
        public string[] paused {get; set;}
        public Link[] bookmarks {get; set;}
    }
    public class Tab : Link {
        public string host {get; set;}
        public string video {get; set;}
        public bool back {get; set;}
        public bool forward {get; set;}
        public ulong zoom {get; set;}
        public ulong id {get; set;}
        public bool home {get; set;}
        public bool loading {get; set;}
        public string error {get; set;}
        public ulong ads {get; set;}
        public ulong trackers {get; set;}
    }
    public class State {
        public Tab[] tabs {get; set;}
        public ulong active {get; set;}
        public Preferences prefs {get; set;}
        public int historyCount {get; set;}
        public bool can_restore {get; set;}
        public string panel {get; set;}
        public ulong ads {get; set;}
        public ulong trackers {get; set;}
        public ulong rules {get; set;}
        public string notice {get; set;}
        public Tab Current { get { return Array.Find(tabs, t => t.id == active); } }
    }
    public class Command {
        public string cmd {get; set;}
        public string effect {get; set;}
        public ulong id {get; set;}
        public string value {get; set;}
        public bool save {get; set;}
    }
    public class Reply {
        public Command action {get; set;}
        public State state {get; set;}
        public Sheet sheet {get; set;}
    }
    public class Sheet {
        public string name {get; set;}
        public string title {get; set;}
        public string icon {get; set;}
        public Row[] rows {get; set;}
    }
    public class Row {
        public string style {get; set;}
        public string icon {get; set;}
        public string title {get; set;}
        public string detail {get; set;}
        public string cmd {get; set;}
        public string value {get; set;}
        public bool @checked {get; set;}
    }
    public class ReadingBlock {
        public string role {get; set;}
        public string text {get; set;}
    }
}
