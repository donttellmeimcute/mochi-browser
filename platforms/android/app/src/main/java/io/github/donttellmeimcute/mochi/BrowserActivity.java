package io.github.donttellmeimcute.mochi;

import android.app.Activity;
import android.app.Dialog;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Intent;
import android.graphics.Typeface;
import android.os.Build;
import android.os.Bundle;
import android.text.InputFilter;
import android.text.InputType;
import android.text.TextUtils;
import android.view.Gravity;
import android.view.KeyEvent;
import android.view.View;
import android.view.ViewGroup;
import android.view.Window;
import android.view.inputmethod.EditorInfo;
import android.view.inputmethod.InputMethodManager;
import android.webkit.CookieManager;
import android.webkit.WebChromeClient;
import android.webkit.WebStorage;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;

import androidx.core.graphics.Insets;
import androidx.core.view.ViewCompat;
import androidx.core.view.WindowCompat;
import androidx.core.view.WindowInsetsCompat;
import androidx.webkit.ProfileStore;
import androidx.webkit.WebViewFeature;
import org.json.JSONArray;
import org.json.JSONObject;
import java.util.HashMap;
import java.util.Locale;
import java.util.UUID;
import java.util.function.Consumer;

import static io.github.donttellmeimcute.mochi.Style.*;

public final class BrowserActivity extends Activity {
    Engine engine;
    private JSONObject state, sheet, tab;
    private JSONArray article = new JSONArray();
    private final HashMap<Long, Page> pages = new HashMap<>();
    private FrameLayout frame;
    private ScrollView home;
    private LinearLayout root, finder;
    private TextView status, tabCount;
    private EditText address, search, find;
    private Glyph reload, star, back, forward, book, shield;
    private WebChromeClient.CustomViewCallback cinemaCallback;
    private View cinema;
    private Dialog dialog;
    private LinearLayout items;
    private TextView heading;
    private String panel = "", queued, profile;
    private boolean ready, closed, profileReady, clearing, pendingFinderFocus;
    private final HashMap<Long,String> deferred = new HashMap<>();
    private Toast toast;

    @Override protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        WindowCompat.setDecorFitsSystemWindows(getWindow(),false);
        createLayout();
        ViewCompat.setOnApplyWindowInsetsListener(root, (view, insets) -> {
            Insets edge = insets.getInsets(WindowInsetsCompat.Type.systemBars()
                    | WindowInsetsCompat.Type.displayCutout() | WindowInsetsCompat.Type.ime());
            view.setPadding(edge.left,edge.top,edge.right,edge.bottom);
            return WindowInsetsCompat.CONSUMED;
        });
        if (Build.VERSION.SDK_INT >= 33) {
            getOnBackInvokedDispatcher().registerOnBackInvokedCallback(
                    android.window.OnBackInvokedDispatcher.PRIORITY_DEFAULT, this::goBack);
        }
        incoming(getIntent());
        // Keep loading the native libraries off the first Android draw. The user
        // can already type, but no network navigation starts without the filters.
        root.getViewTreeObserver().addOnPreDrawListener(new android.view.ViewTreeObserver.OnPreDrawListener() {
            @Override public boolean onPreDraw() {
                root.getViewTreeObserver().removeOnPreDrawListener(this);
                root.post(BrowserActivity.this::startCore);
                return true;
            }
        });
    }

    private void startCore() {
        if (closed) return;
        engine = new Engine(this);
        engine.start(ok -> {
            if (!ok) {
                status.setText("Fallo al iniciar · Pulsa para reintentar");
                status.setOnClickListener(v -> recreate());
                return;
            }
            ready = true;
            send("sync");
            if (queued != null) { send("go", queued); queued = null; }
            root.post(() -> { if (!closed) reportFullyDrawn(); });
        });
    }

    // Loading the WebView provider is intentionally deferred until the first URL.
    private void load(long id,String value) {
        if (!profileReady) {
            if (WebViewFeature.isFeatureSupported(WebViewFeature.MULTI_PROFILE)) {
                ProfileStore store = ProfileStore.getInstance();
                for (String name : store.getAllProfileNames()) {
                    if (name.startsWith("Mochi-")) {
                        // WebView cannot unload profiles until a new process starts.
                        try { store.deleteProfile(name); } catch (IllegalStateException inUse) { /* next launch */ }
                    }
                }
                profile = "Mochi-" + UUID.randomUUID();
                profileReady = true;
            } else {
                deferred.put(id,value);
                if (clearing) return;
                clearing = true;
                WebStorage.getInstance().deleteAllData();
                CookieManager.getInstance().removeAllCookies(removed -> {
                    if (closed) return;
                    profileReady = true;
                    HashMap<Long,String> waiting = new HashMap<>(deferred);
                    deferred.clear();
                    waiting.forEach(this::load);
                    render();
                });
                return;
            }
        }
        Page page = pages.get(id);
        if (page == null) {
            page = new Page(this,id,profile);
            pages.put(id,page);
            frame.addView(page.view,FILL,FILL);
        }
        page.load(value);
    }

    @Override protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        incoming(intent);
    }

    private void incoming(Intent intent) {
        if (intent != null && Intent.ACTION_VIEW.equals(intent.getAction()) && intent.getData() != null
                && "https".equals(intent.getScheme()) && intent.getData().getHost() != null
                && intent.getData().getUserInfo() == null && intent.getDataString().length() <= 8192) {
            String link = intent.getDataString();
            if (ready && engine.allowed(link)) send("popup", link);
            else if (!ready) queued = link;
        }
    }

    private int d(int value) { return dp(this,value); }
    private LinearLayout.LayoutParams grow(int h) { return new LinearLayout.LayoutParams(0,h,1); }
    private Glyph tool(LinearLayout bar, Icon icon, String title, boolean expand, Runnable action) {
        Glyph glyph = press(new Glyph(this,icon,INK),title,action);
        bar.addView(glyph, expand ? grow(d(48)) : new LinearLayout.LayoutParams(d(43),d(47)));
        return glyph;
    }

    private EditText input(String hint, String description, Consumer<String> done) {
        EditText edit = new EditText(this);
        edit.setContentDescription(description);
        edit.setHint(hint);
        edit.setSingleLine();
        edit.setBackground(null);
        edit.setTextSize(16);
        edit.setTextColor(INK);
        edit.setHintTextColor(SOFT);
        edit.setPadding(d(4),0,d(4),0);
        edit.setFilters(new InputFilter[]{ new InputFilter.LengthFilter(8192) });
        edit.setImportantForAutofill(View.IMPORTANT_FOR_AUTOFILL_NO);
        edit.setSaveEnabled(false);
        edit.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
        edit.setImeOptions(EditorInfo.IME_ACTION_GO | EditorInfo.IME_FLAG_NO_PERSONALIZED_LEARNING);
        // Android 11 can drop the Enter key-up when TextView declines key-down.
        // Consume the complete physical key sequence and handle IME actions separately.
        edit.setOnKeyListener((v,code,key) -> {
            if (code != KeyEvent.KEYCODE_ENTER && code != KeyEvent.KEYCODE_NUMPAD_ENTER) return false;
            if (key.getAction() == KeyEvent.ACTION_UP && !key.isCanceled())
                done.accept(edit.getText().toString());
            return true;
        });
        edit.setOnEditorActionListener((v,action,key) -> {
            if (action == EditorInfo.IME_ACTION_GO || action == EditorInfo.IME_ACTION_DONE
                    || action == EditorInfo.IME_ACTION_SEARCH || action == EditorInfo.IME_NULL) {
                if (key == null || key.getAction() == KeyEvent.ACTION_UP)
                    done.accept(edit.getText().toString());
                return true;
            }
            return false;
        });
        return edit;
    }

    private void createLayout() {
        root = line(this,true);
        root.setBackgroundColor(MILK);
        root.setFocusableInTouchMode(true);
        LinearLayout top = line(this,false);
        top.setPadding(d(5),d(5),d(5),d(5));
        top.setBackgroundColor(BLUSH);
        shield = tool(top,Icon.SHIELD,"Protección",false,() -> send("panel","privacy"));
        shield.color = ROSE;
        LinearLayout pill = line(this,false);
        pill.setPadding(d(11),0,d(2),0);
        pill.setBackground(surface(this,WHITE,24,0xfff5bacf));
        address = input("Buscar o escribir URL","Dirección",this::navigate);
        address.setSelectAllOnFocus(true);
        address.setOnFocusChangeListener((v, focused) -> {
            if (!focused && tab != null) setText(address, tab.optBoolean("home") ? "" : tab.optString("address"));
        });
        pill.addView(address,grow(d(43)));
        reload = tool(pill,Icon.REFRESH,"Recargar",false,() -> {
            if (tab != null) send(tab.optBoolean("loading") ? "stop" : "reload");
        });
        reload.setVisibility(View.GONE);
        top.addView(pill,grow(d(44)));
        star = tool(top,Icon.STAR,"Guardar favorito",false,() -> send("star"));
        star.setVisibility(View.GONE);
        root.addView(top,FILL,WRAP);
        frame = new FrameLayout(this);
        root.addView(frame,new LinearLayout.LayoutParams(FILL,0,1));
        home = createHome();
        frame.addView(home,FILL,FILL);
        LinearLayout bar = line(this,false);
        bar.setBackgroundColor(MILK);
        bar.setPadding(d(4),d(2),d(4),d(2));
        back = tool(bar,Icon.BACK,"Atrás",true,() -> send("back"));
        forward = tool(bar,Icon.FORWARD,"Adelante",true,() -> send("forward"));
        tool(bar,Icon.HOME,"Inicio",true,() -> send("home"));
        book = tool(bar,Icon.BOOK,"Lector",true,() -> send("read"));
        book.setVisibility(View.GONE);
        FrameLayout count = press(new FrameLayout(this),"Pestañas",this::tabs);
        tabCount = text(this,"1",14,ROSE,true);
        tabCount.setBackground(surface(this,BLUSH,9,0xffde6993));
        count.addView(tabCount,new FrameLayout.LayoutParams(d(30),d(29),Gravity.CENTER));
        bar.addView(count,grow(d(48)));
        tool(bar,Icon.SETTINGS,"Ajustes",true,() -> send("panel","settings"));
        root.addView(bar,FILL,WRAP);
        setContentView(root);
        root.requestFocus();
    }

    private ScrollView createHome() {
        ScrollView scroll = new ScrollView(this);
        scroll.setFillViewport(true);
        scroll.setVerticalScrollBarEnabled(false);
        Gingham wallpaper = new Gingham(this);
        wallpaper.setPadding(d(15),d(18),d(15),d(18));
        LinearLayout column = line(this,true);
        wallpaper.addView(column,FILL,WRAP);
        ImageView mascot = new ImageView(this);
        mascot.setImageResource(R.drawable.mascot);
        mascot.setScaleType(ImageView.ScaleType.FIT_CENTER);
        column.addView(mascot,FILL,d(112));
        TextView brand = text(this,"Mochi",53,0xffea4283,true);
        brand.setTypeface(Typeface.create("sans-serif-black",Typeface.NORMAL));
        brand.setShadowLayer(d(1),0,d(3),WHITE);
        brand.setIncludeFontPadding(false);
        column.addView(brand,FILL,WRAP);
        LinearLayout bar = line(this,false);
        bar.setBackground(surface(this,WHITE,29,0xffec93b4));
        bar.setElevation(d(2));
        bar.setPadding(d(13),0,d(8),0);
        bar.addView(new Glyph(this,Icon.SEARCH,ROSE),d(29),d(40));
        search = input("Buscar o escribir una URL","Buscar en Mochi",this::navigate);
        search.setTextSize(15);
        bar.addView(search,grow(d(50)));
        Glyph go = press(new Glyph(this,Icon.GO,WHITE),"Ir",() -> navigate(search.getText().toString()));
        go.setBackground(surface(this,ROSE,21,0));
        bar.addView(go,d(40),d(40));
        LinearLayout.LayoutParams layout = new LinearLayout.LayoutParams(FILL,d(56));
        layout.setMargins(d(2),d(24),d(2),d(18));
        column.addView(bar,layout);
        LinearLayout row1 = line(this,false), row2 = line(this,false);
        tile(row1,"YouTube",Icon.PLAY,0xffda2643,"https://www.youtube.com/");
        tile(row1,"Twitch",Icon.LIVE,0xff844bdb,"https://www.twitch.tv/");
        tile(row1,"Wikipedia",Icon.BOOK,0xffb26916,"https://es.wikipedia.org/");
        tile(row2,"Favoritos",Icon.HEART,ROSE,"bookmarks");
        tile(row2,"Historial",Icon.HISTORY,0xff595bc1,"history");
        tile(row2,"Privacidad",Icon.SHIELD,0xff18857d,"privacy");
        column.addView(row1,FILL,WRAP);
        column.addView(row2,FILL,WRAP);
        status = press(text(this,"Preparando protección…",13,ROSE,true),null,() -> send("panel","privacy"));
        status.setBackground(surface(this,0xfaffffff,22,0));
        status.setPadding(d(17),d(10),d(17),d(10));
        layout = new LinearLayout.LayoutParams(WRAP,WRAP);
        layout.topMargin = d(17);
        column.addView(status,layout);
        scroll.addView(wallpaper,FILL,WRAP);
        return scroll;
    }

    private void tile(LinearLayout row, String label, Icon icon, int color, String value) {
        LinearLayout tile = press(line(this,true),label,
                () -> send(value.startsWith("https:") ? "link" : "panel",value));
        tile.setPadding(0,d(10),0,d(8));
        Glyph glyph = new Glyph(this,icon,color);
        glyph.filled = icon == Icon.HEART || icon == Icon.PLAY;
        FrameLayout chip = new FrameLayout(this);
        chip.setBackground(surface(this,WHITE,18,0));
        chip.setElevation(d(2));
        glyph.setBackground(surface(this,(color & 0xffffff) | 0x29000000,15,0));
        chip.addView(glyph,new FrameLayout.LayoutParams(d(46),d(46),Gravity.CENTER));
        tile.addView(chip,d(52),d(52));
        TextView name = text(this,label,13,INK,true);
        name.setPadding(0,d(7),0,0);
        tile.addView(name,FILL,WRAP);
        row.addView(tile,grow(WRAP));
    }

    private void navigate(String value) {
        if (value.trim().isEmpty()) return;
        if (ready) send("go", value);
        else { queued = value; notifyUser("Abriremos la página al terminar de preparar los filtros."); }
    }

    void notifyUser(String message) {
        if (toast != null) toast.cancel();
        toast = Toast.makeText(this,message,Toast.LENGTH_SHORT);
        toast.show();
    }

    private static void setText(TextView field, String value) {
        if (!TextUtils.equals(field.getText(),value)) field.setText(value);
    }

    private void dismissKeys() {
        pendingFinderFocus = false;
        root.requestFocus();
        getSystemService(InputMethodManager.class).hideSoftInputFromWindow(root.getWindowToken(),0);
    }

    long active() { return state == null ? 0 : state.optLong("active"); }
    JSONObject prefs() { return state.optJSONObject("prefs"); }

    void send(String cmd) { send(cmd,""); }
    void send(String cmd,String value) { event(cmd,value,0,false); }
    void renderer(String cmd,String value,long id) { if (pages.containsKey(id)) event(cmd,value,id,true); }

    private void event(String cmd,String value,long id,boolean renderer) {
        if (closed) return;
        if (!ready) {
            if (cmd.equals("link")) queued = value;
            notifyUser("Preparando los filtros locales…");
            return;
        }
        long old = active();
        JSONObject reply;
        try { reply = engine.event(cmd,value,id); }
        catch (RuntimeException invalid) { notifyUser("No se pudo completar la operación."); return; }
        state = reply.optJSONObject("state");
        sheet = reply.optJSONObject("sheet");
        JSONArray tabs = state.optJSONArray("tabs");
        for (int i = 0; i < tabs.length(); i++) {
            if (tabs.optJSONObject(i).optLong("id") == active()) tab = tabs.optJSONObject(i);
        }
        if (!renderer) {
            String notice = state.optString("notice");
            if (!notice.isEmpty()) notifyUser(notice);
            if (old != active() || cmd.equals("home") || cmd.equals("go") || cmd.equals("link")) {
                hideFinder();
                dismissKeys();
                search.setText("");
            }
        }
        perform(reply.optJSONObject("action"));
        render();
        String name = sheet.optString("name");
        if (!name.isEmpty() && (!renderer || (name.equals("error") && !panel.equals(name)))) showPanel(name);
        if (name.isEmpty() && !panel.isEmpty() && !renderer) dismissDialog();
    }

    private void perform(JSONObject action) {
        String effect = action.optString("effect"), value = action.optString("value");
        long id = action.optLong("id");
        Page page = pages.get(id);
        if ("load".equals(effect)) {
            if (!engine.allowed(value)) {
                event("finish","Dirección rechazada",id,true);
                return;
            }
            load(id,value);
        } else if ("close".equals(effect) || "stop".equals(effect)) {
            boolean waiting = deferred.remove(id) != null;
            if ("close".equals(effect)) {
                pages.remove(id);
                if (page != null) page.release();
            } else {
                if (page != null) page.stop();
                event("finish","OperationCanceled",id,true);
                if (waiting && id == active()) send("home");
            }
        } else if ("refresh".equals(effect) || "protection".equals(effect)) {
            for (Page p : pages.values()) p.scripts(prefs());
            if (page != null && !tab.optBoolean("home")) page.reload();
        } else if ("copy".equals(effect)) {
            getSystemService(ClipboardManager.class).setPrimaryClip(ClipData.newPlainText("Enlace",value));
            notifyUser("Enlace copiado");
        } else if (page != null) switch (effect) {
            case "back": page.view.goBack(); break;
            case "forward": page.view.goForward(); break;
            case "reload": page.reload(); break;
            case "read": page.read(); break;
            case "zoom": page.view.getSettings().setTextZoom(tab.optInt("zoom",100)); break;
            case "find": showFinder(); break;
        }
    }

    private void render() {
        boolean start = tab.optBoolean("home");
        int web = start ? View.GONE : View.VISIBLE;
        long id = active();
        home.setVisibility(start ? View.VISIBLE : View.GONE);
        for (Long key : pages.keySet()) {
            Page page = pages.get(key);
            boolean visible = !start && key == id;
            if (visible != (page.view.getVisibility() == View.VISIBLE)) {
                page.view.setVisibility(visible ? View.VISIBLE : View.GONE);
                if (visible) page.view.onResume();
                else {
                    page.cancelMediaPrompt();
                    page.view.onPause();
                }
            }
        }
        if (!address.hasFocus()) {
            String url = start ? "" : tab.optString("address");
            setText(address,url);
            address.setSelection(0);
        }
        star.setVisibility(web);
        book.setVisibility(web);
        reload.setVisibility(web);
        reload.shape = tab.optBoolean("loading") ? Icon.CLOSE : Icon.REFRESH;
        reload.setContentDescription(tab.optBoolean("loading") ? "Detener" : "Recargar");
        reload.invalidate();
        setText(tabCount,Integer.toString(state.optJSONArray("tabs").length()));
        enabled(back, tab.optBoolean("back") || (start && !tab.optString("address").isEmpty()));
        enabled(forward,tab.optBoolean("forward") && !start);
        JSONArray marks = prefs().optJSONArray("bookmarks");
        star.filled = false;
        for (int i = 0; i < marks.length(); i++)
            if (marks.optJSONObject(i).optString("address").equals(tab.optString("address"))) star.filled = true;
        star.color = star.filled ? ROSE : INK;
        star.setContentDescription(star.filled ? "Quitar favorito" : "Guardar favorito");
        star.invalidate();
        boolean protection = prefs().optBoolean("ads") || prefs().optBoolean("trackers");
        JSONArray paused = prefs().optJSONArray("paused");
        boolean exception = false;
        for (int i = 0; i < paused.length(); i++)
            if (paused.optString(i).equals(tab.optString("host"))) exception = true;
        shield.color = protection && (start || !exception) ? ROSE : SOFT;
        shield.invalidate();
        setText(status, protection ? String.format(new Locale("es","GT"),"%,d reglas locales", state.optInt("rules"))
                : "Filtros en pausa");
    }

    private void enabled(View tool,boolean enabled) {
        tool.setEnabled(enabled);
        tool.setAlpha(enabled ? 1 : .31f);
    }

    void discard(long id) {
        Page page = pages.remove(id);
        if (page == null) return;
        page.release();
        event("finish","El proceso de la página se cerró.",id,true);
    }

    // A fresh tab has no content to search. Prepare these controls once,
    // when the first web page requests Find, above the content frame.
    private void showFinder() {
        if (finder == null) {
            finder = line(this,false);
            finder.setPadding(d(14),0,d(4),0);
            find = input("Buscar en la página","Texto a buscar",this::findText);
            finder.addView(find,grow(d(46)));
            tool(finder,Icon.BACK,"Anterior",false,() -> findNext(false));
            tool(finder,Icon.FORWARD,"Siguiente",false,() -> findNext(true));
            tool(finder,Icon.CLOSE,"Cerrar búsqueda",false,this::hideFinder);
            root.addView(finder,root.indexOfChild(frame),new LinearLayout.LayoutParams(FILL,WRAP));
        }
        finder.setVisibility(View.VISIBLE);
        // Settings is a separate window. Android can still direct input to it
        // while its dismissal is in progress, even after the field is drawn.
        pendingFinderFocus = true;
        find.post(this::focusFinder);
    }

    @Override public void onWindowFocusChanged(boolean focused) {
        super.onWindowFocusChanged(focused);
        if (focused && pendingFinderFocus) find.post(this::focusFinder);
    }

    private void focusFinder() {
        if (!pendingFinderFocus || closed || !hasWindowFocus() || !find.isShown()) return;
        pendingFinderFocus = false;
        if (find.requestFocus())
            getSystemService(InputMethodManager.class).showSoftInput(find,0);
    }

    private void findText(String query) {
        Page page = pages.get(active());
        if (page != null) page.view.findAllAsync(query);
        dismissKeys();
    }
    private void findNext(boolean next) {
        Page page = pages.get(active());
        if (page != null) page.view.findNext(next);
    }
    private void hideFinder() {
        if (finder == null || finder.getVisibility() != View.VISIBLE) return;
        finder.setVisibility(View.GONE);
        find.setText("");
        Page page = pages.get(active());
        if (page != null) page.view.clearMatches();
        dismissKeys();
    }

    void openArticle(JSONArray content) {
        article = content;
        send("panel","reader");
    }

    private void tabs() {
        if (!ready) return;
        if (!sheet.optString("name").isEmpty()) send("panel");
        showPanel("tabs");
    }

    private void dismissDialog() {
        panel = "";
        if (dialog != null) {
            dialog.setOnDismissListener(null);
            dialog.dismiss();
            dialog = null;
        }
    }

    private void closePanel() {
        String old = panel;
        dismissDialog();
        if (!old.equals("tabs")) send(old.equals("error") ? "home" : "panel");
    }

    private void showPanel(String name) {
        if (dialog == null) {
            dismissKeys();
            dialog = new Dialog(this);
            dialog.requestWindowFeature(Window.FEATURE_NO_TITLE);
            LinearLayout box = line(this,true);
            box.setBackground(surface(this,MILK,23,0));
            box.setPadding(d(15),d(7),d(15),d(12));
            LinearLayout header = line(this,false);
            heading = text(this,"",21,INK,true);
            heading.setGravity(Gravity.START | Gravity.CENTER_VERTICAL);
            heading.setMaxLines(2);
            heading.setEllipsize(TextUtils.TruncateAt.END);
            heading.setPadding(d(7),0,d(5),0);
            header.addView(heading,grow(WRAP));
            tool(header,Icon.CLOSE,"Cerrar panel",false,this::closePanel);
            box.addView(header,FILL,WRAP);
            ScrollView scroll = new ScrollView(this);
            items = line(this,true);
            scroll.addView(items,FILL,WRAP);
            box.addView(scroll,new LinearLayout.LayoutParams(FILL,0,1));
            dialog.setContentView(box);
            dialog.setOnDismissListener(ignored -> closePanel());
            dialog.show();
            Window window = dialog.getWindow();
            window.setBackgroundDrawableResource(android.R.color.transparent);
            window.setLayout(Math.min(getResources().getDisplayMetrics().widthPixels - d(22), d(520)),
                    (int)(getResources().getDisplayMetrics().heightPixels * .82));
        }
        if (!name.equals(panel)) ((ScrollView)items.getParent()).scrollTo(0,0);
        panel = name;
        heading.setText(name.equals("tabs") ? "Pestañas" : sheet.optString("title"));
        items.removeAllViews();
        if (name.equals("tabs")) {
            row("Nueva pestaña","",() -> send("new"),true);
            JSONArray all = state.optJSONArray("tabs");
            for (int i = 0; i < all.length(); i++) {
                JSONObject item = all.optJSONObject(i);
                long id = item.optLong("id");
                LinearLayout line = row(item.optBoolean("home") ? "Nueva pestaña" : item.optString("title"),
                    item.optBoolean("home") ? "" : item.optString("host"),
                    () -> event("switch","",id,false),id == active());
                tool(line,Icon.CLOSE,"Cerrar pestaña",false,() -> event("close","",id,false));
            }
            if (state.optBoolean("can_restore")) row("Reabrir última pestaña","",() -> send("restore"),false);
        } else if (name.equals("media")) {
            heading.setText("Vídeo protegido");
            TextView result = note("Comprobando Widevine…",true);
            note("El nivel indica la capacidad local de Android. Cada servicio decide qué protección, resolución y licencia usa en WebView.",false);
            note("Solo se solicita permiso para el sitio HTTPS que tienes abierto. Puedes denegarlo. Cierra la pestaña para descartar su permiso.",false);
            note("La prueba local no envía identificadores ni solicita una licencia.",false);
            row("Volver a Ajustes","",() -> showPanel("settings"),false);
            new Thread(() -> {
                String status = Widevine.report();
                runOnUiThread(() -> {
                    if (!closed && result.isAttachedToWindow()) result.setText(status);
                });
            },"MochiVideo").start();
        } else if (name.equals("reader")) {
            if (article.length() == 0) note("No se encontró texto para leer.",false);
            for (int i = 0; i < article.length(); i++) {
                JSONObject block = article.optJSONObject(i);
                boolean title = block.optString("role").equals("heading");
                String prefix = block.optString("role").equals("item") ? "•  " : "";
                TextView para = note(prefix + block.optString("text"),title);
                para.setTextSize(title ? 23 : 18);
                para.setTextIsSelectable(true);
                if (!title) {
                    para.setTextColor(INK);
                    para.setLineSpacing(0,1.3f);
                    para.setTypeface(Typeface.SERIF);
                }
            }
        } else {
            JSONArray rows = sheet.optJSONArray("rows");
            if ("settings".equals(name))
                row("Vídeo protegido","Widevine · Comprobar el nivel de Android",() -> showPanel("media"),false);
            for (int i=0; i<rows.length(); i++) option(rows.optJSONObject(i));
            if ("privacy".equals(name) && !WebViewFeature.isFeatureSupported(WebViewFeature.DOCUMENT_START_SCRIPT))
                note("Protección parcial en este WebView. Los ajustes de vídeo y Canvas se aplican después de que la página empiece a cargar y solo en el documento principal. Actualiza Android System WebView para proteger también la primera lectura.",false);
        }
    }

    private TextView note(String value, boolean title) {
        TextView label = text(this,value,title ? 16 : 14,title ? ROSE : SOFT,title);
        label.setGravity(Gravity.START);
        label.setPadding(d(7),d(9),d(7),d(9));
        items.addView(label,FILL,WRAP);
        return label;
    }

    private LinearLayout row(String title,String subtitle,Runnable action,boolean chosen) {
        LinearLayout wrap = line(this,false);
        wrap.setBackground(surface(this,chosen ? BLUSH : WHITE,15,0));
        LinearLayout label = line(this,true);
        label.setPadding(d(12),d(12),d(9),d(12));
        label.setMinimumHeight(d(48));
        TextView text = text(this,title,16,chosen ? ROSE : INK,true);
        text.setMaxLines(3);
        text.setEllipsize(TextUtils.TruncateAt.END);
        text.setGravity(Gravity.START);
        label.addView(text,FILL,WRAP);
        if (!subtitle.isEmpty()) {
            TextView sub = text(this,subtitle,13,SOFT,false);
            sub.setMaxLines(5);
            sub.setEllipsize(TextUtils.TruncateAt.END);
            sub.setGravity(Gravity.START);
            sub.setPadding(0,d(4),0,0);
            label.addView(sub,FILL,WRAP);
        }
        if (action != null) press(label,title,action);
        wrap.addView(label,grow(WRAP));
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(FILL,WRAP);
        lp.setMargins(0,d(3),0,d(3));
        items.addView(wrap,lp);
        return wrap;
    }

    private void option(JSONObject item) {
        String style = item.optString("style"), title = item.optString("title"), cmd = item.optString("cmd");
        String detail = item.optString("detail"), value = item.optString("value");
        boolean checked = item.optBoolean("checked");
        switch (style) {
            case "toggle":
                LinearLayout line = row(title,detail,() -> send("toggle",value),false);
                android.widget.Switch toggle = new android.widget.Switch(this);
                toggle.setContentDescription(title);
                toggle.setChecked(checked);
                toggle.setPadding(d(3),d(12),d(11),d(12));
                toggle.setOnClickListener(v -> send("toggle",value));
                line.addView(toggle,WRAP,WRAP);
                break;
            case "heading":
                if (!title.equals("Atajos")) note(title.startsWith("Mochi 0.") ? "Mochi · Android" : title,true);
                break;
            case "stats":
                row(title+(title.equals("1") ? " anuncio" : " anuncios")+"  ·  "+detail
                        +(detail.equals("1") ? " rastreador" : " rastreadores"),
                        "Solicitudes bloqueadas. Un anuncio puede generar varios intentos.",null,true);
                break;
            case "provider":
                note("Buscador",true);
                choices("provider",new String[]{"ddg","google","brave"},new String[]{"DuckDuckGo","Google","Brave"},value);
                break;
            case "zoom":
                note("Tamaño del texto",true);
                choices("zoom",new String[]{"-","0","+"},new String[]{"–",value,"+"},"0");
                break;
            case "note":
                if (title.contains("WebView2")) {
                    note("Núcleo Blood y Android System WebView. " + (!profileReady
                            ? "El motor web se prepara al abrir la primera página."
                            : profile == null
                            ? "Esta versión de WebView puede conservar datos en disco. Se borran las cookies al iniciar."
                            : "Cada sesión usa un perfil distinto. Los perfiles antiguos se limpian en el siguiente proceso.")
                            + " Se guardan las preferencias y los favoritos.",false);
                    row("Código y licencias","",() -> send("link","https://github.com/donttellmeimcute/mochi-browser"),false);
                } else note(title,false);
                break;
            default:
                if (cmd.equals("downloads") || detail.startsWith("Ctrl+")) break;
                LinearLayout entry = row(title,detail,cmd.isEmpty() ? null : () -> send(cmd,value),false);
                if (style.equals("entry") && checked)
                    tool(entry,Icon.CLOSE,"Eliminar favorito",false,() -> send("unstar",value));
        }
    }

    private void choices(String command, String[] values,String[] labels,String current) {
        LinearLayout options = line(this,false);
        for (int i=0; i<values.length; i++) {
            String val = values[i];
            boolean selected = val.equals(current);
            TextView choice = text(this,labels[i],13,selected ? WHITE : ROSE,true);
            choice.setBackground(surface(this,selected ? ROSE : WHITE,17,0));
            options.addView(press(choice,null,() -> send(command,val)),grow(d(45)));
        }
        items.addView(options,FILL,WRAP);
    }

    void fullscreen(View view, WebChromeClient.CustomViewCallback callback) {
        if (cinema != null) { callback.onCustomViewHidden(); return; }
        cinema = view;
        cinemaCallback = callback;
        root.setVisibility(View.GONE);
        addContentView(cinema,new ViewGroup.LayoutParams(FILL,FILL));
        WindowCompat.getInsetsController(getWindow(),view).hide(WindowInsetsCompat.Type.systemBars());
    }

    void exitFullscreen() {
        if (cinema == null) return;
        if (cinema.getParent() instanceof ViewGroup) ((ViewGroup)cinema.getParent()).removeView(cinema);
        cinema = null;
        root.setVisibility(View.VISIBLE);
        WindowCompat.getInsetsController(getWindow(),root).show(WindowInsetsCompat.Type.systemBars());
        WebChromeClient.CustomViewCallback done = cinemaCallback;
        cinemaCallback = null;
        done.onCustomViewHidden();
    }

    @SuppressWarnings("deprecation")
    @Override public void onBackPressed() { goBack(); }
    private void goBack() {
        if (cinema != null) { exitFullscreen(); return; }
        if (dialog != null) { closePanel(); return; }
        if (finder != null && finder.getVisibility() == View.VISIBLE) { hideFinder(); return; }
        if (tab == null) { finish(); return; }
        if (tab.optBoolean("back") || (tab.optBoolean("home") && !tab.optString("address").isEmpty())) send("back");
        else if (!tab.optBoolean("home")) send("home");
        else if (state.optJSONArray("tabs").length()>1) send("close");
        else finish();
    }

    @Override protected void onPause() {
        Page page = pages.get(active());
        if (page != null) {
            page.cancelMediaPrompt();
            page.view.onPause();
        }
        super.onPause();
    }
    @Override protected void onResume() {
        super.onResume();
        Page page = pages.get(active());
        if (page != null && !tab.optBoolean("home")) page.view.onResume();
    }
    @Override protected void onDestroy() {
        closed = true;
        dismissDialog();
        exitFullscreen();
        for (Page page : pages.values()) page.release();
        pages.clear();
        if (engine != null) engine.close();
        super.onDestroy();
    }
}
