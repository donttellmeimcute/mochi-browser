package io.github.donttellmeimcute.mochi;

import android.annotation.SuppressLint;
import android.app.AlertDialog;
import android.graphics.Bitmap;
import android.net.Uri;
import android.os.Message;
import android.view.View;
import android.view.ViewGroup;
import android.webkit.PermissionRequest;
import android.webkit.RenderProcessGoneDetail;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

import androidx.webkit.ScriptHandler;
import androidx.webkit.WebViewCompat;
import androidx.webkit.WebViewFeature;

import org.json.JSONObject;

import java.io.ByteArrayInputStream;
import java.util.Collections;
import java.util.Locale;
import java.util.Map;
import java.util.concurrent.atomic.AtomicBoolean;

final class Page extends WebViewClient {
    final WebView view;
    private final BrowserActivity app;
    private final Engine engine;
    private final long id;
    private final AtomicBoolean reported = new AtomicBoolean();
    private volatile boolean closed;
    private boolean failed;
    private ScriptHandler injection;
    private String fallback;
    private int generation, lastFallback = -1;
    private AlertDialog prompt;
    private PermissionRequest pending;
    private String pendingOrigin, declined;

    @SuppressLint("SetJavaScriptEnabled")
    Page(BrowserActivity app, long id, String profile) {
        this.app = app;
        this.id = id;
        engine = app.engine;
        view = new WebView(app);
        if (profile != null && WebViewFeature.isFeatureSupported(WebViewFeature.MULTI_PROFILE))
            WebViewCompat.setProfile(view, profile);
        android.webkit.CookieManager.getInstance().setAcceptThirdPartyCookies(view, false);
        WebSettings settings = view.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        settings.setSafeBrowsingEnabled(true);
        settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        settings.setJavaScriptCanOpenWindowsAutomatically(false);
        settings.setSupportMultipleWindows(true);
        settings.setLoadWithOverviewMode(true);
        settings.setUseWideViewPort(true);
        settings.setBuiltInZoomControls(true);
        settings.setDisplayZoomControls(false);
        settings.setMediaPlaybackRequiresUserGesture(true);
        view.setWebViewClient(this);
        view.setWebChromeClient(new WebChromeClient() {
            @Override public void onReceivedTitle(WebView web, String title) {
                if (!closed && title != null && !title.isEmpty())
                    app.renderer("title", title.substring(0, Math.min(title.length(), 300)), id);
            }
            @Override public void onPermissionRequest(PermissionRequest request) { requestMedia(request); }
            @Override public void onPermissionRequestCanceled(PermissionRequest request) {
                resolveMedia(request,false,true);
            }
            @Override public void onShowCustomView(View content, CustomViewCallback callback) {
                if (!closed && app.active() == id) app.fullscreen(content, callback);
                else callback.onCustomViewHidden();
            }
            @Override public void onHideCustomView() { app.exitFullscreen(); }
            @Override public boolean onCreateWindow(WebView web, boolean dialog, boolean gesture, Message result) {
                // Only forward real user taps on HTTP(S) links, never arbitrary popup content.
                if (!gesture || closed || app.active() != id) return false;
                WebView.HitTestResult hit = web.getHitTestResult();
                if (hit != null && hit.getType() == WebView.HitTestResult.SRC_ANCHOR_TYPE
                        && engine.allowed(hit.getExtra())) app.send("popup", hit.getExtra());
                return false;
            }
        });
        scripts(app.prefs());
    }

    private String mediaSite(PermissionRequest request) {
        if (closed || failed || app.isFinishing() || app.isDestroyed() || request.getOrigin() == null)
            return null;
        boolean foreground = app.active() == id && view.isShown() && view.isAttachedToWindow();
        return MediaPermission.eligible(view.getUrl(),request.getOrigin().toString(),
                request.getResources(),PermissionRequest.RESOURCE_PROTECTED_MEDIA_ID,foreground);
    }

    private void requestMedia(PermissionRequest request) {
        String site = mediaSite(request);
        if (site == null || !app.hasWindowFocus() || pending != null || site.equals(declined)) {
            request.deny();
            return;
        }
        pending = request;
        pendingOrigin = site;
        final int ticket = generation;
        prompt = new AlertDialog.Builder(app)
                .setTitle("¿Permitir vídeo protegido?")
                .setMessage(site + " solicita un identificador de contenido protegido para obtener licencias de vídeo. Puede reconocer tu dispositivo. El permiso solo vale para este sitio en esta pestaña.")
                .setPositiveButton("Permitir en esta pestaña", (d,which) ->
                        resolveMedia(request,ticket == generation,false))
                .setNegativeButton("Denegar", (d,which) -> resolveMedia(request,false,false))
                .setOnCancelListener(d -> resolveMedia(request,false,false))
                .create();
        prompt.setOnDismissListener(d -> resolveMedia(request,false,false));
        try {
            prompt.show();
            prompt.getButton(AlertDialog.BUTTON_POSITIVE).setFilterTouchesWhenObscured(true);
        } catch (android.view.WindowManager.BadTokenException detached) {
            resolveMedia(request,false,false);
        }
    }

    private void resolveMedia(PermissionRequest request, boolean allow, boolean canceled) {
        if (request == null || pending != request) return;
        AlertDialog current = prompt;
        String site = pendingOrigin;
        pending = null;
        prompt = null;
        pendingOrigin = null;
        boolean grant = !canceled && allow && site.equals(mediaSite(request));
        if (current != null) {
            current.setOnDismissListener(null);
            current.dismiss();
        }
        if (canceled) return; // WebView withdrew this request.
        if (grant) {
            request.grant(new String[]{PermissionRequest.RESOURCE_PROTECTED_MEDIA_ID});
        } else {
            declined = site;
            request.deny();
        }
    }

    void cancelMediaPrompt() {
        resolveMedia(pending,false,false);
    }

    void load(String url) {
        cancelMediaPrompt();
        view.loadUrl(url);
    }

    void reload() {
        cancelMediaPrompt();
        String url = view.getUrl();
        if (url == null || !engine.allowed(url)) return;
        app.renderer("start", url, id);
        view.reload();
    }

    void stop() {
        cancelMediaPrompt();
        view.stopLoading();
    }

    void scripts(JSONObject prefs) {
        if (injection != null) { injection.remove(); injection = null; }
        fallback = null;
        String code = engine.script(prefs);
        if (code.isEmpty()) return;
        if (WebViewFeature.isFeatureSupported(WebViewFeature.DOCUMENT_START_SCRIPT)) {
            injection = WebViewCompat.addDocumentStartJavaScript(view, code, Collections.singleton("*"));
        } else fallback = code;
    }

    private static int resourceType(WebResourceRequest request) {
        Map<String, String> headers = request.getRequestHeaders();
        String destination = "", accept = "";
        for (Map.Entry<String,String> entry : headers.entrySet()) {
            if ("Sec-Fetch-Dest".equalsIgnoreCase(entry.getKey())) destination = entry.getValue();
            if ("Accept".equalsIgnoreCase(entry.getKey())) accept = entry.getValue().toLowerCase(Locale.ROOT);
        }
        switch (destination) {
            case "frame": case "iframe": return 1;
            case "style": return 2;
            case "image": return 3;
            case "audio": case "video": return 4;
            case "font": return 5;
            case "script": case "worker": case "sharedworker": return 6;
            case "empty": return 7;
        }
        String path = request.getUrl().getPath();
        if (path == null) return 16;
        String ext = path.substring(path.lastIndexOf('.') + 1).toLowerCase(Locale.ROOT);
        switch (ext) {
            case "css": return 2;
            case "png": case "svg": case "gif": case "jpg": case "jpeg":
            case "webp": case "ico": case "avif": return 3;
            case "webm": case "mp3": case "m3u8": case "mpd": case "m4s":
            case "m4a": case "mp4": case "ts": return 4;
            case "woff": case "woff2": case "otf": case "ttf": return 5;
            case "js": case "mjs": return 6;
            case "json": return 7;
        }
        if (accept.startsWith("image/")) return 3;
        if (accept.startsWith("text/html")) return 1;
        if (accept.startsWith("text/css")) return 2;
        if (accept.startsWith("application/json") || "POST".equals(request.getMethod())) return 7;
        return 16;
    }

    @Override public WebResourceResponse shouldInterceptRequest(WebView web, WebResourceRequest request) {
        Uri uri = request.getUrl();
        if (closed || !("https".equals(uri.getScheme()) || "http".equals(uri.getScheme()))) return null;
        try {
            if (request.isForMainFrame()) {
                engine.document(id, uri.toString());
                return null;
            }
            if (engine.request(id, uri.toString(), resourceType(request)) != 0) {
                return new WebResourceResponse("text/plain", "UTF-8", 403, "Blocked",
                    Collections.singletonMap("Cache-Control", "no-store"), new ByteArrayInputStream(new byte[0]));
            }
        } catch (RuntimeException error) {
            if (!closed && reported.compareAndSet(false, true)) app.runOnUiThread(() -> {
                if (!closed) app.notifyUser("No se pudo comprobar una solicitud. Revisa la protección.");
            });
        }
        return null;
    }

    @Override public boolean shouldOverrideUrlLoading(WebView web, WebResourceRequest request) {
        Uri url = request.getUrl();
        if (!request.isForMainFrame()) {
            String scheme = url.getScheme();
            return !("https".equals(scheme) || "http".equals(scheme) ||
                    "about".equals(scheme) || "data".equals(scheme) || "blob".equals(scheme));
        }
        if (closed) return true;
        // shouldInterceptRequest only sees the first URL of a redirect.
        // Keep the source site's pause from carrying over to the next host.
        if (request.isRedirect()) {
            try { return !engine.document(id, url.toString()); }
            catch (RuntimeException failure) { return true; }
        }
        return !engine.allowed(url.toString());
    }

    @Override public void onPageStarted(WebView web, String url, Bitmap icon) {
        if (closed) return;
        cancelMediaPrompt();
        declined = null;
        generation++;
        failed = false;
        if (!engine.allowed(url)) {
            failed = true;
            web.stopLoading();
            app.renderer("finish", "Dirección incompatible.", id);
            return;
        }
        app.renderer("page-started", url, id);
    }

    private void installFallback(WebView web, String url) {
        // onPageStarted can still point at the outgoing document. A legacy
        // provider can only evaluate JS in the committed top-level page.
        if (closed || failed || fallback == null || generation == lastFallback ||
                url == null || !url.equals(web.getUrl()) || !engine.allowed(url)) return;
        lastFallback = generation;
        web.evaluateJavascript(fallback,null);
    }

    @Override public void onPageCommitVisible(WebView web, String url) {
        installFallback(web,url);
    }

    @Override public void doUpdateVisitedHistory(WebView web, String url, boolean reload) {
        if (closed || !engine.allowed(url)) return;
        app.renderer("source", url, id);
        navigation();
    }

    private void navigation() {
        app.renderer("navigation", (view.canGoBack() ? "b" : "") + (view.canGoForward() ? "f" : ""), id);
    }

    @Override public void onPageFinished(WebView web, String url) {
        if (closed || failed || !url.equals(web.getUrl()) || !engine.allowed(url)) return;
        installFallback(web,url);
        app.renderer("source", url, id);
        navigation();
        app.renderer("finish", "", id);
    }

    @Override public void onReceivedError(WebView web, WebResourceRequest request, WebResourceError error) {
        if (closed || !request.isForMainFrame()) return;
        cancelMediaPrompt();
        failed = true;
        app.renderer("finish", "No se pudo cargar la página. Comprueba la red y el enlace HTTPS.", id);
    }

    @Override public boolean onRenderProcessGone(WebView web, RenderProcessGoneDetail detail) {
        if (!closed) app.discard(id);
        return true;
    }

    void read() {
        int ticket = generation;
        String address = view.getUrl();
        String code = "(document.querySelector('article,main,[role=main]')||document.body).outerHTML.slice(0,1000000)";
        view.evaluateJavascript(code, result -> {
            if (closed || generation != ticket || app.active() != id) return;
            try {
                Object source = new org.json.JSONTokener(result).nextValue();
                if (!(source instanceof String)) throw new IllegalArgumentException();
                engine.article((String)source, article -> {
                    if (!closed && generation == ticket && app.active() == id
                            && address != null && address.equals(view.getUrl())) app.openArticle(article);
                });
            } catch (Exception error) {
                app.notifyUser("No se pudo extraer el artículo.");
            }
        });
    }

    void release() {
        closed = true;
        cancelMediaPrompt();
        if (view.getParent() instanceof ViewGroup) ((ViewGroup)view.getParent()).removeView(view);
        view.destroy();
    }
}
