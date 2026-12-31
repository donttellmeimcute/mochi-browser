package io.github.donttellmeimcute.mochi;

import android.content.Context;
import android.content.res.AssetManager;
import android.os.Handler;
import android.os.Looper;
import android.util.AtomicFile;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.security.SecureRandom;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Set;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.Future;
import java.util.function.Consumer;

import static java.nio.charset.StandardCharsets.UTF_8;

/** Serializes all access to Blood on a single native thread, including the network callbacks. */
final class Engine implements AutoCloseable {
    private static native long invoke(int op, long handle, byte[] input, long arg, int kind);
    private static native byte[] readReply(long handle, long size);

    private final ExecutorService serial = Executors.newSingleThreadExecutor(task ->
        new Thread(null, task, "MochiCore", 4L * 1024 * 1024));
    private final Handler ui = new Handler(Looper.getMainLooper());
    private final AssetManager assets;
    private final AtomicFile file;
    private long handle;
    private boolean readerReady;
    private String privacy, video, placements;
    private JSONObject hosts;
    private volatile boolean closed;
    private final Set<Long> open = new HashSet<>();
    private final HashMap<Long,DocumentStart> documents = new HashMap<>();

    Engine(Context context) {
        assets = context.getApplicationContext().getAssets();
        file = new AtomicFile(new File(context.getNoBackupFilesDir(), "preferencias.json"));
    }

    private byte[] asset(String name) throws IOException {
        try (InputStream in = assets.open(name);
             ByteArrayOutputStream bytes = new ByteArrayOutputStream(Math.min(in.available(), 8 * 1024 * 1024))) {
            byte[] buf = new byte[32768];
            for (int n; (n = in.read(buf)) != -1;) bytes.write(buf, 0, n);
            return bytes.toByteArray();
        }
    }

    void start(Consumer<Boolean> callback) {
        serial.execute(() -> {
            try {
                System.loadLibrary("mochi_core");
                System.loadLibrary("mochi_android");
                handle = invoke(1, 0, asset("suffixes.dat"), 0, 0);
                if (handle == 0) throw new IOException("Browser core");
                for (String list : new String[]{"easylist", "easyprivacy", "mochi-ads", "mochi-privacy"}) {
                    int kind = list.contains("privacy") ? 2 : 1;
                    if (invoke(2, handle, asset(list + ".txt"), 0, kind) == 0)
                        throw new IOException("Filter data");
                }
                if (file.getBaseFile().isFile() && file.getBaseFile().length() <= 2097152)
                    invoke(4, handle, file.readFully(), 0, 0);
                SecureRandom rng = new SecureRandom();
                StringBuilder seed = new StringBuilder();
                for (int i = 0; i < 4; i++) {
                    if (i > 0) seed.append(',');
                    seed.append(Integer.toUnsignedString(rng.nextInt()));
                }
                privacy = new String(asset("privacy.js"), UTF_8).replace("__SESSION_WORDS__", seed);
                video = new String(asset("video.js"), UTF_8);
                placements = new String(asset("placements.js"), UTF_8);
                hosts = new JSONObject(new String(asset("hosts.json"), UTF_8));
                ui.post(() -> { if (!closed) callback.accept(true); });
            } catch (Exception | LinkageError ex) {
                android.util.Log.e("Mochi", "Startup " + ex.getClass().getSimpleName());
                ui.post(() -> { if (!closed) callback.accept(false); });
            }
        });
    }

    private <T> T call(Callable<T> fn) {
        if (closed) throw new IllegalStateException("Closed");
        Future<T> pending = serial.submit(fn);
        try {
            return pending.get(3, TimeUnit.SECONDS);
        } catch (Exception ex) {
            pending.cancel(false);
            if (ex instanceof InterruptedException) Thread.currentThread().interrupt();
            throw new IllegalStateException("Mochi engine", ex);
        }
    }

    private void save(JSONObject prefs) throws IOException {
        byte[] data = prefs.toString().getBytes(UTF_8);
        if (data.length > 2097152) throw new IOException("Preferences size");
        FileOutputStream stream = file.startWrite();
        try {
            stream.write(data);
            file.finishWrite(stream);
        } catch (IOException ex) {
            file.failWrite(stream);
            throw ex;
        }
    }

    private JSONObject dispatch(String command, String value, long id) throws JSONException {
        JSONObject event = new JSONObject().put("cmd", command).put("value", value).put("id", id);
        byte[] raw = event.toString().getBytes(UTF_8);
        long n = invoke(5, handle, raw, 0, 0);
        JSONObject reply = new JSONObject(new String(readReply(handle, n), UTF_8));
        JSONObject state = reply.getJSONObject("state");
        JSONArray tabs = state.getJSONArray("tabs");
        open.clear();
        for (int i = 0; i < tabs.length(); ++i) open.add(tabs.getJSONObject(i).getLong("id"));
        if (!open.contains(state.getLong("active"))) throw new JSONException("Missing tab");
        if (reply.getJSONObject("action").getBoolean("save")) {
            try { save(state.getJSONObject("prefs")); }
            catch (IOException e) { state.put("notice", "No se pudieron guardar las preferencias."); }
        }
        documents.keySet().retainAll(open);
        return reply;
    }

    JSONObject event(String command, String value, long id) {
        return call(() -> {
            String action = command;
            if ("page-started".equals(command) && open.contains(id)) {
                action = documents.computeIfAbsent(id, k -> new DocumentStart()).started(value);
            }
            JSONObject reply = dispatch(action, value, id);
            JSONObject effect = reply.getJSONObject("action");
            if ("load".equals(effect.optString("effect"))) {
                long tab = effect.getLong("id");
                documents.computeIfAbsent(tab, k -> new DocumentStart()).prepared(effect.getString("value"));
            } else if ("start".equals(command) && open.contains(id)) {
                documents.computeIfAbsent(id, k -> new DocumentStart()).prepared(value);
            } else if ("finish".equals(command)) {
                documents.remove(id);
            }
            return reply;
        });
    }

    boolean document(long id, String url) {
        if (closed || url.length() > 8192) return false;
        return call(() -> {
            if (!open.contains(id) || invoke(6, 0, url.getBytes(UTF_8), 0, 0) == 0) return false;
            documents.computeIfAbsent(id, k -> new DocumentStart()).intercepted(url);
            return true;
        });
    }

    boolean allowed(String url) {
        if (url == null || url.length() > 8192) return false;
        try { return call(() -> invoke(6, 0, url.getBytes(UTF_8), 0, 0) != 0); }
        catch (RuntimeException ex) { return false; }
    }

    int request(long id, String address, int context) {
        if (closed || address.length() > 32768) return 0;
        return call(() -> {
            if (!open.contains(id)) return 0;
            DocumentStart doc = documents.get(id);
            String early = doc == null ? null : doc.beforeResource();
            if (early != null) dispatch("start", early, id);
            return (int)invoke(7, handle, address.getBytes(UTF_8), id, context);
        });
    }

    void article(String html, Consumer<JSONArray> callback) {
        if (closed) return;
        serial.execute(() -> {
            try {
                if (!readerReady) {
                    if (invoke(3, handle, asset("html_entity_names.csv"), 0, 0) != 2231)
                        throw new IOException("HTML entities");
                    readerReady = true;
                }
                long n = invoke(8, handle, html.getBytes(UTF_8), 0, 0);
                JSONArray result = new JSONArray(new String(readReply(handle, n), UTF_8));
                ui.post(() -> { if (!closed) callback.accept(result); });
            } catch (Exception e) {
                ui.post(() -> { if (!closed) callback.accept(new JSONArray()); });
            }
        });
    }

    private String sites(String key, JSONArray paused) {
        JSONArray source = hosts.optJSONArray(key);
        JSONArray out = new JSONArray();
        for (int i = 0; i < source.length(); i++) {
            String site = source.optString(i);
            boolean active = true;
            for (int j = 0; j < paused.length(); j++) {
                if (site.equals(paused.optString(j))) active = false;
            }
            if (active) out.put(site);
        }
        return out.toString();
    }

    String script(JSONObject prefs) {
        String code = prefs.optBoolean("fingerprint") ? privacy + "\n" : "";
        if (prefs.optBoolean("ads")) {
            JSONArray paused = prefs.optJSONArray("paused");
            code += placements.replace("__VIDEO_HOSTS__", sites("video", paused)) + "\n" +
                    video.replace("__COSMETIC_HOSTS__", sites("cosmetic", paused));
        }
        return code;
    }

    @Override public void close() {
        if (closed) return;
        closed = true;
        serial.execute(() -> { if (handle != 0) invoke(0, handle, null, 0, 0); });
        serial.shutdown();
    }
}
