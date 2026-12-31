#!/usr/bin/env python3
"""Native GTK 3 interface. Only this process has access to the Blood ABI."""
import math
import os
from pathlib import Path
import sys
from urllib.parse import urlsplit
import gi
gi.require_version("Gtk","3.0")
gi.require_version("Gdk","3.0")
gi.require_version("WebKit2","4.1")
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk, Pango, WebKit2 as WK
from engine import Engine, DATA
from filters import Filters
from protected_media import MediaAccess, https_origin

CSS = b"""
window, #nav {background:#fff9fc; color:#60324a}
button {border:0; background:#ffe4ef; color:#7f3b5c; border-radius:14px; padding:7px 10px;
        box-shadow:none; text-shadow:none; font-weight:600}
button:hover {background:#ffcadd; color:#b42363}
button:disabled {color:#b099aa}
button:focus, entry:focus {box-shadow:inset 0 0 0 2px #f575a6}
#tabs {background:#ffd5e5}
#tab {border-radius:14px 14px 0 0; padding:7px 5px; background:#ffe1ec}
#selected {border-radius:14px 14px 0 0; padding:7px 5px; background:#fff9fc}
#close, #tool {font-size:18px; font-weight:600; background:transparent; min-width:20px; min-height:20px}
#close:hover, #tool:hover {background:#ffe3ee}
#close {font-size:14px}
entry {background:#fff0f6; color:#542b42; caret-color:#c73973; border:1px solid #ffd4e4;
       border-radius:20px; padding:3px 16px; min-height:30px; box-shadow:none}
#search {font-size:17px; padding:10px 22px; border:2px solid #fc85b0;
         background:#fff; border-radius:32px; box-shadow:0 4px #f3c0d3}
#title {font-size:62px; font-weight:900; color:#ec4e89; text-shadow:0 3px #fff}
#subtitle {font-size:24px; font-weight:bold; color:#703653}
#shortcuts button {font-size:13px; color:#663752; border:2px solid white; padding:13px 9px}
#shortcuts button:nth-child(2) {background:#ebddff}
#shortcuts button:nth-child(3) {background:#fff0c7}
#shortcuts button:nth-child(4) {background:#ffdfdd}
#shortcuts button:nth-child(5) {background:#efdbff}
#shortcuts button:nth-child(6) {background:#d7e9ff}
#shortcuts button:nth-child(7) {background:#d7f7ed}
#shortcuts button:hover {border-color:#ee6497}
#card {background:#fffcfd; border:1px solid #f5b8d2; border-radius:22px; padding:24px}
#card button {padding:12px 13px}
#muted {color:#825e73; font-size:14px}
#heading {font-size:16px; font-weight:700; color:#b52660}
#active {background:#b62e64; color:white}
#notice {background:#6b364e; color:#fff; padding:10px 20px; border-radius:18px}
#article {font-family:serif; font-size:20px; color:#553546}
#status {color:#932556; font-size:14px; padding:9px 18px; font-weight:600; background:#fffbfc}
#page {background-color:#fff4f8}
#food {background-color:#fff4f8}
#progress trough, #progress progress {min-height:3px; border:none}
#progress progress {background:#f5619e}
"""


def box(vertical=False, spacing=6):
    return Gtk.Box(orientation=Gtk.Orientation.VERTICAL if vertical else Gtk.Orientation.HORIZONTAL,spacing=spacing)


def add(parent, item, expand=False):
    parent.pack_start(item,expand,expand,0)
    return item


def label(text, name="", wrap=True):
    view = Gtk.Label(label=text,xalign=0)
    if name:
        view.set_name(name)
    view.set_line_wrap(wrap)
    if wrap:
        view.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
        view.set_max_width_chars(72)
    return view


def button(text, handler, hint="", name=""):
    b = Gtk.Button.new_with_label(text)
    if name:
        b.set_name(name)
    if hint:
        b.set_tooltip_text(hint)
        b.get_accessible().set_name(hint)
    b.connect("clicked",lambda _b:handler())
    return b


def clear(parent):
    for child in parent.get_children():
        child.destroy()


def background(_, cr):
    width,height = _.get_allocated_width(), _.get_allocated_height()
    cr.set_source_rgb(1,.946,.971)
    cr.paint()
    cr.set_source_rgba(1,.68,.8,.13)
    for x in range(0,width,44):
        cr.rectangle(x,0,22,height)
    cr.fill()
    for y in range(0,height,44):
        cr.rectangle(0,y,width,22)
    cr.fill()
    cr.set_source_rgb(1,.982,.992)
    for side in (0,width):
        for i in range(5):
            radius = min(width/4,height/3)
            x = side+(1 if not side else -1)*(i*.7*radius)
            cr.arc(x,height+radius*(.28+.16*i),radius,0,2*math.pi)
            cr.fill()
    return False


class Browser(Gtk.Window):
    def __init__(self, home, cache, address=""):
        super().__init__(title="Mochi")
        self.set_default_size(1120,755)
        self.set_size_request(720,540)
        self.set_icon_from_file(str(DATA/"icon.png"))
        style = Gtk.CssProvider()
        style.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),style,Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.core = Engine(home)
        self.views, self.pending = {}, {}
        self.context = WK.WebContext.new_ephemeral()
        self.context.connect("download-started",self.download)
        self.filters = Filters(cache,self.filters_changed)
        self.state, self.sheet, self.tabs_key, self.toast_id = None,None,None,None
        self.article, self.closing = [], False
        self.configure_ui()
        self.connect("key-press-event",self.shortcut)
        self.connect("destroy",self.shutdown)
        self.send("sync")
        self.filters.request(self.prefs)
        self.show_all()
        self.findbar.hide()
        self.toast.hide()
        self.stack.set_visible_child_name("home")
        self.search.grab_focus()
        if address:
            self.send("go",address)

    def configure_ui(self):
        root = box(True,0)
        self.add(root)
        tabs = add(root,box(False,3))
        tabs.set_name("tabs")
        tabs.set_border_width(4)
        add(tabs, Gtk.Image.new_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_scale(str(DATA/"icon.png"),32,32,True)))
        area = add(tabs,Gtk.ScrolledWindow(),True)
        area.set_policy(Gtk.PolicyType.AUTOMATIC,Gtk.PolicyType.NEVER)
        self.tabbar = box(False,2)
        area.add(self.tabbar)
        for text,cmd,value,tip in [("+","new","","Nueva pestaña (Ctrl+T)"),("↶","panel","history","Historial (Ctrl+H)"),
                                   ("♡","panel","bookmarks","Favoritos (Ctrl+B)")]:
            add(tabs,button(text,lambda c=cmd,v=value:self.send(c,v),tip,"tool"))
        nav = add(root,box(False,1))
        nav.set_border_width(6)
        nav.set_name("nav")
        self.keys = {}
        for text, cmd, tip in [("←","back","Atrás"),("→","forward","Adelante"),("↻","reload","Recargar"),("⌂","home","Inicio")]:
            self.keys[cmd] = add(nav,button(text,lambda key=cmd:self.nav(key),tip,"tool"))
        self.omni = add(nav,self.entry(),True)
        self.star = add(nav,button("☆",lambda:self.send("star"),"Guardar en favoritos","tool"))
        add(nav,button("Protección",lambda:self.send("panel","privacy"),"Opciones de bloqueo"))
        add(nav,button("▤",lambda:self.send("read"),"Leer el artículo","tool"))
        add(nav,button("☰",lambda:self.send("panel","settings"),"Ajustes","tool"))
        self.findbar = add(root,box())
        self.find = add(self.findbar,Gtk.SearchEntry(),True)
        self.find.set_placeholder_text("Buscar en esta página")
        self.find.connect("search-changed",lambda _:self.search_page())
        self.find.connect("activate",lambda _:self.search_page(True))
        add(self.findbar,button("Cerrar búsqueda",self.close_find))
        self.progress = add(root,Gtk.ProgressBar())
        self.progress.set_name("progress")
        overlay = add(root,Gtk.Overlay(),True)
        self.stack = Gtk.Stack()
        self.stack.set_homogeneous(False)
        overlay.add(self.stack)
        self.toast = label("","notice")
        self.toast.set_halign(Gtk.Align.CENTER)
        self.toast.set_valign(Gtk.Align.START)
        self.toast.set_margin_top(12)
        overlay.add_overlay(self.toast)
        overlay.set_overlay_pass_through(self.toast,True)
        bg = Gtk.Overlay()
        canvas = Gtk.DrawingArea()
        canvas.connect("draw",background)
        bg.add(canvas)
        home = box(True,12)
        home.set_halign(Gtk.Align.CENTER)
        home.set_valign(Gtk.Align.CENTER)
        bg.add_overlay(home)
        self.stack.add_named(bg,"home")
        add(home,Gtk.Image.new_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_scale(str(DATA/"mascot.png"),385,134,True)))
        brand = add(home,label("Mochi","title"))
        brand.set_halign(Gtk.Align.CENTER)
        self.search = add(home,self.entry())
        self.search.set_name("search")
        self.search.set_icon_from_icon_name(Gtk.EntryIconPosition.PRIMARY,"edit-find-symbolic")
        self.search.set_icon_from_icon_name(Gtk.EntryIconPosition.SECONDARY,"go-next-symbolic")
        self.search.connect("icon-release",lambda entry, pos, event:self.submit(entry))
        links = add(home,box(False,10))
        links.set_name("shortcuts")
        links.set_margin_top(12)
        for text, value in (("Favoritos","bookmarks"),("Historial","history"),("Wikipedia","https://es.wikipedia.org/"),
                            ("YouTube","https://www.youtube.com/"),("Twitch","https://www.twitch.tv/"),
                            ("GitHub","https://github.com/donttellmeimcute/mochi-browser"),("Privacidad","privacy")):
            add(links,button(text,lambda v=value:self.send("link" if v.startswith("https://") else "panel",v)))
        self.summary = add(home,button("",lambda:self.send("panel","privacy"),"Ver protección","status"))
        self.summary.set_halign(Gtk.Align.CENTER)
        self.summary.set_margin_top(15)
        self.scroll = Gtk.ScrolledWindow()
        self.scroll.set_name("page")
        self.scroll.set_policy(Gtk.PolicyType.NEVER,Gtk.PolicyType.AUTOMATIC)
        self.panel = box(True,12)
        self.panel.set_name("card")
        self.panel.set_size_request(610,-1)
        self.panel.set_halign(Gtk.Align.CENTER)
        self.panel.set_valign(Gtk.Align.START)
        self.panel.set_margin_top(20)
        self.panel.set_margin_bottom(24)
        self.scroll.add(self.panel)
        self.stack.add_named(self.scroll,"panel")

    def entry(self):
        entry = Gtk.Entry()
        entry.set_placeholder_text("Busca en la web o escribe una dirección")
        entry.set_max_length(8192)
        entry.connect("activate",self.submit)
        entry.connect("focus-in-event",lambda w,e:GLib.idle_add(self.select_entry,w) and False)
        return entry

    def select_entry(self, widget):
        if widget.is_focus():
            widget.select_region(0,-1)
        return False

    def submit(self, entry):
        term = entry.get_text().strip()
        if term:
            self.stack.grab_focus()
            self.send("go",term)

    def shortcut(self, widget, event):
        key = Gdk.keyval_name(event.keyval)
        mod = event.state
        control = mod & Gdk.ModifierType.CONTROL_MASK
        shift = mod & Gdk.ModifierType.SHIFT_MASK
        alt = mod & Gdk.ModifierType.MOD1_MASK
        if control and not alt:
            char = (key or "").lower()
            if char == "l":
                self.omni.grab_focus()
                self.omni.select_region(0,-1)
            elif char in ("h","b"):
                self.send("panel","history" if char=="h" else "bookmarks")
            elif char in ("plus","equal","minus","0","kp_add","kp_subtract"):
                self.send("zoom","0" if char=="0" else "-" if char in ("minus","kp_subtract") else "+")
            elif char in ("t","w","f","r","d","tab","iso_left_tab"):
                self.send({"t":"restore" if shift else "new","w":"close","f":"find","r":"reload",
                           "d":"star","tab":"prev" if shift else "next","iso_left_tab":"prev"}[char])
            else:
                return False
        elif alt and key in ("Left","Right","Home"):
            self.send({"Left":"back","Right":"forward","Home":"home"}[key])
        elif key=="F5":
            self.send("reload")
        elif key=="Escape":
            if self.findbar.get_visible():
                self.close_find()
            elif self.sheet["name"]:
                self.send("home" if self.sheet["name"]=="error" else "panel")
            else:
                self.omni.set_text("" if self.tab["home"] else self.tab["address"])
                return False
        else:
            return False
        return True

    def nav(self, key):
        self.send("stop" if key=="reload" and self.tab["loading"] else key)

    def notify(self,text):
        if self.toast_id:
            GLib.source_remove(self.toast_id)
        self.toast.set_text(text)
        self.toast.show()
        def dismiss():
            self.toast_id = None
            self.toast.hide()
            return False
        self.toast_id = GLib.timeout_add(3000,dismiss)

    def shutdown(self,*_):
        self.closing = self.filters.closed = True
        self.core.close()
        if Gtk.main_level():
            Gtk.main_quit()

    def send(self, cmd, value="", ident=0):
        if self.closing:
            return
        old = self.active if self.state else 0
        old_sheet = self.sheet["name"] if self.sheet else None
        result = self.core.event(cmd,value,ident)
        self.state, self.sheet = result["state"],result["sheet"]
        self.active, self.prefs = self.state["active"], self.state["prefs"]
        self.tab = next(t for t in self.state["tabs"] if t["id"]==self.active)
        action = result["action"]
        if action["save"]:
            try:
                self.core.save(self.prefs)
            except (OSError,ValueError):
                self.notify("No se pudieron guardar las preferencias.")
        if self.state["notice"] and cmd not in ("start","title","finish","source","navigation"):
            self.notify(self.state["notice"])
        if old!=self.active or self.tab["home"] or self.sheet["name"]:
            self.close_find()
        if old!=self.active or not self.tab["home"]:
            self.search.set_text("")
        if action["effect"] in ("refresh","protection"):
            self.filters.request(self.prefs)
            for page_id in self.views:
                self.protect(page_id)
        self.render(old!=self.active or cmd in ("go","link","popup","home"),old_sheet)
        self.effect(action)

    def render(self, force=False, previous=None):
        t = self.tab
        key = (self.active,tuple((tab["id"],tab["title"],tab["home"]) for tab in self.state["tabs"]))
        if self.tabs_key!=key:
            clear(self.tabbar)
            self.tabs_key = key
            for row in self.state["tabs"]:
                i = row["id"]
                tab = add(self.tabbar,box(False,0))
                title = "Nueva pestaña" if row["home"] else row["title"]
                pick = add(tab,button(title,lambda j=i:self.send("switch",ident=j),title,
                                      "selected" if i==self.active else "tab"))
                pick.get_child().set_ellipsize(Pango.EllipsizeMode.END)
                pick.get_child().set_max_width_chars(19)
                pick.set_size_request(120,-1)
                add(tab,button("×",lambda j=i:self.send("close",ident=j),"Cerrar pestaña","close"))
                if i==self.active:
                    self.selected_button=pick
            self.tabbar.show_all()
            GLib.idle_add(self.reveal_tab)
        self.set_title(("Nueva pestaña" if t["home"] else t["title"])+" · Mochi")
        if force or not self.omni.is_focus():
            self.omni.set_text("" if t["home"] else t["address"])
        starred = any(b["address"]==t["address"] for b in self.prefs["bookmarks"])
        self.star.set_label("★" if starred and not t["home"] else "☆")
        self.star.set_sensitive(not t["home"])
        self.keys["back"].set_sensitive(bool(t["back"] or self.sheet["name"] or (t["home"] and t["address"])))
        self.keys["forward"].set_sensitive(t["forward"] and not t["home"])
        self.keys["reload"].set_label("×" if t["loading"] else "↻")
        self.keys["reload"].set_sensitive(not t["home"])
        if self.sheet["name"]:
            if previous != self.sheet["name"]:
                self.scroll.get_vadjustment().set_value(0)
            self.render_panel()
            self.stack.set_visible_child_name("panel")
        elif t["home"]:
            self.stack.set_visible_child_name("home")
        elif self.active in self.views:
            self.stack.set_visible_child(self.views[self.active])
        self.status()

    def reveal_tab(self):
        tab = self.selected_button.get_parent()
        if tab is not None:
            bounds = tab.get_allocation()
            self.tabbar.get_parent().get_hadjustment().clamp_page(bounds.x,bounds.x+bounds.width)
        return False

    def status(self):
        if self.filters.error:
            message = "No se pudieron preparar los filtros"
        elif not self.filters.ready:
            message = "Preparando protección…"
        else:
            message = f"{self.filters.total:,} reglas".replace(",",".") if self.filters.total else "Filtros en pausa"
        message += "   ·   " + ("Huella variable" if self.prefs["fingerprint"] else "Huella normal")
        self.summary.set_label(message)
        web = self.views.get(self.active)
        fraction = web.get_estimated_load_progress() if web and web.is_loading() and not self.tab["home"] else 0
        if not self.filters.ready and self.filters.total:
            fraction = self.filters.installed/self.filters.total
        self.progress.set_fraction(fraction)

    def filters_changed(self):
        if self.closing or not self.state:
            return
        self.status()
        if self.sheet and self.sheet['name']=='privacy' and (self.filters.ready or self.filters.error):
            self.render_panel()
        if self.filters.error:
            self.notify("No se pudo activar la protección de red. Vuelve a intentarlo en Protección.")
            return
        if self.filters.ready:
            for i in self.views:
                self.protect(i)
            actions = list(self.pending.values())
            self.pending.clear()
            for action in actions:
                self.effect(action)

    def protect(self, ident, address=None):
        row = next((t for t in self.state["tabs"] if t["id"]==ident),None)
        if row is None:
            return
        host = row["host"] if address is None else (urlsplit(address).hostname or "").lower().rstrip(".")
        manager = self.views[ident].get_user_content_manager()
        self.filters.apply(manager,host in self.prefs["paused"])
        manager.remove_all_scripts()
        script = self.core.script(self.prefs)
        if script:
            manager.add_script(WK.UserScript.new(script,WK.UserContentInjectedFrames.ALL_FRAMES,
                                                WK.UserScriptInjectionTime.START,None,None))

    def create_web(self, ident):
        if ident in self.views:
            return self.views[ident]
        manager = WK.UserContentManager()
        web = WK.WebView(web_context=self.context,user_content_manager=manager,settings=WK.Settings.new())
        web.media_access = MediaAccess(web.get_settings())
        self.views[ident] = web
        self.protect(ident)
        web.connect("load-changed",self.load,ident)
        web.connect("load-failed",self.failed,ident)
        web.connect("notify::title",lambda v,_:self.send("title",(v.get_title() or "")[:300],ident))
        web.connect("notify::estimated-load-progress",lambda *_:self.status() if not self.closing else None)
        web.connect("notify::uri",self.source,ident)
        web.connect("decide-policy",self.policy,ident)
        web.connect("permission-request",self.permission,ident)
        web.connect("web-process-terminated",lambda v,reason:self.send("finish","El proceso de la página terminó.",ident))
        web.get_settings().set_javascript_can_open_windows_automatically(False)
        self.stack.add_named(web,"tab"+str(ident))
        web.show_all()
        return web

    def permission(self, web, request, ident):
        visible = (not self.closing and self.active==ident and self.views.get(ident) is web
                   and not self.tab["home"] and not self.sheet["name"] and self.is_active()
                   and self.stack.get_visible_child() is web and web.get_mapped())
        if web.media_access.allows(WK, request, web.get_uri(), visible=visible):
            request.allow()
        else:
            request.deny()
        return True

    def media_choice(self, web, origin, enable):
        if (self.closing or self.views.get(self.active) is not web or self.tab["home"]
                or self.sheet["name"]!="privacy" or web.is_loading()
                or https_origin(web.get_uri())!=origin or https_origin(self.tab["address"])!=origin):
            return
        if enable:
            if not web.media_access.choose(origin, web.get_uri()):
                self.notify("Esta versión de WebKitGTK no permite activar el vídeo protegido.")
                return
        else:
            web.media_access.reset()
        self.send("panel")
        self.send("reload")

    def media_control(self):
        web = self.views.get(self.active)
        if not web or self.tab["home"] or web.is_loading():
            return
        origin = https_origin(web.get_uri())
        if not origin or origin != https_origin(self.tab["address"]):
            return
        enabled = web.media_access.scope == origin
        add(self.panel,label("Vídeo protegido · Widevine","heading"))
        add(self.panel,label(
            "El permiso abarca " + origin + " y sus reproductores integrados, incluso de otros sitios. "
            "Podrían reconocer el dispositivo. El permiso termina al cambiar de origen o cerrar esta pestaña. "
            "Requiere un módulo compatible en el sistema.","muted"))
        add(self.panel,button("Desactivar y recargar" if enabled else "Permitir y recargar",
                              lambda:self.media_choice(web,origin,not enabled)))

    def policy(self, web, decision, typ, ident):
        if typ not in (WK.PolicyDecisionType.NAVIGATION_ACTION, WK.PolicyDecisionType.NEW_WINDOW_ACTION):
            return False
        action = decision.get_navigation_action()
        url = action.get_request().get_uri()
        if typ==WK.PolicyDecisionType.NEW_WINDOW_ACTION:
            decision.ignore()
            if action.is_user_gesture() and self.core.allowed(url):
                self.send("popup",url,ident)
            return True
        if self.core.allowed(url) or url in ("about:blank","about:srcdoc"):
            return False
        decision.ignore()
        return True

    def source(self, web, spec, ident):
        uri = web.get_uri()
        web.media_access.navigate(uri)
        if ident in self.views and self.core.allowed(uri):
            self.send("source",uri,ident)

    def load(self, web, event, ident):
        if ident not in self.views or self.closing:
            return
        uri = web.get_uri()
        web.media_access.navigate(uri, start=event==WK.LoadEvent.STARTED, commit=event==WK.LoadEvent.COMMITTED)
        if event in (WK.LoadEvent.STARTED,WK.LoadEvent.REDIRECTED) and self.core.allowed(uri):
            self.protect(ident,uri)
            self.send("start" if event==WK.LoadEvent.STARTED else "source",uri,ident)
            web.mochi_failed = False
        if event==WK.LoadEvent.FINISHED and not getattr(web,"mochi_failed",False):
            self.send("title",(web.get_title() or "")[:300],ident)
            self.send("navigation",("b" if web.can_go_back() else "")+("f" if web.can_go_forward() else ""),ident)
            self.send("finish","",ident)

    def failed(self, web, event, uri, error, ident):
        if ident not in self.views or self.closing:
            return True
        if error.matches(WK.network_error_quark(), WK.NetworkError.CANCELLED):
            self.send("finish","OperationCanceled",ident)
        else:
            web.mochi_failed = True
            self.send("finish",error.message[:170],ident)
        return True

    def effect(self, action):
        effect, ident = action["effect"], action["id"]
        if not effect:
            return
        web = self.views.get(ident)
        if effect=="focus":
            self.search.grab_focus()
        elif effect=="close":
            self.pending.pop(ident,None)
            if self.views.pop(ident,None):
                web.media_access.reset()
                web.destroy()
        elif effect=="copy":
            Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(action["value"],-1)
            self.notify("Enlace copiado")
        elif effect in ("load","refresh","protection","reload"):
            if not self.filters.ready:
                if effect=="load" or ident not in self.pending:
                    self.pending[ident] = action
                if self.filters.error:
                    self.notify("No se pudo cargar la protección. Revisa el panel de filtros.")
                return
            if effect=="load":
                web = self.create_web(ident)
                web.media_access.navigate(action["value"], start=True)
                self.protect(ident,action["value"])
                if self.active==ident and not self.tab["home"] and not self.sheet["name"]:
                    self.stack.set_visible_child(web)
                    web.grab_focus()
                web.load_uri(action["value"])
            elif web and not self.tab["home"]:
                web.reload()
        elif effect=="stop" and ident in self.pending:
            self.pending.pop(ident)
            self.send("finish","OperationCanceled",ident)
            self.send("home")
        elif web:
            if effect=="stop":
                web.stop_loading()
            elif effect=="back":
                web.go_back()
            elif effect=="forward":
                web.go_forward()
            elif effect=="zoom":
                web.set_zoom_level(int(action["value"])/100)
            elif effect=="find":
                self.findbar.show_all()
                self.find.grab_focus()
            elif effect=="downloads":
                path = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOWNLOAD) or str(Path.home()/"Downloads")
                if Path(path).is_dir():
                    Gio.AppInfo.launch_default_for_uri(Path(path).as_uri(),None)
                else:
                    self.notify("No se encontró una carpeta de descargas.")
            elif effect=="read":
                uri = web.get_uri()
                def finish(page, result):
                    if self.closing or ident!=self.active or page.get_uri()!=uri:
                        return
                    try:
                        html = page.evaluate_javascript_finish(result).to_string()
                        self.article = self.core.read_article(html)
                        self.send("panel","reader")
                    except (GLib.Error,ValueError):
                        self.notify("El lector no obtuvo texto de esta página.")
                web.evaluate_javascript(
                    "(document.querySelector('article,main,[role=main]')||document.body).outerHTML.slice(0,1000000)",
                    -1,None,None,None,finish)

    def search_page(self,again=False):
        page = self.views.get(self.active)
        if page:
            finder = page.get_find_controller()
            text = self.find.get_text()
            if not text:
                finder.search_finish()
            elif again:
                finder.search_next()
            else:
                finder.search(text,WK.FindOptions.CASE_INSENSITIVE | WK.FindOptions.WRAP_AROUND,10000)

    def close_find(self):
        if self.findbar.get_visible():
            self.find.set_text("")
            self.findbar.hide()

    def download(self, context, item):
        def destination(download, suggested):
            dialog = Gtk.FileChooserDialog(title="Guardar descarga",transient_for=self,
                                           action=Gtk.FileChooserAction.SAVE)
            dialog.add_buttons("Cancelar",Gtk.ResponseType.CANCEL,"Guardar",Gtk.ResponseType.ACCEPT)
            dialog.set_do_overwrite_confirmation(True)
            dialog.set_current_name(Path(suggested).name or "archivo")
            if dialog.run()==Gtk.ResponseType.ACCEPT:
                download.set_allow_overwrite(True)
                download.set_destination(dialog.get_uri())
            else:
                download.cancel()
            dialog.destroy()
            return True
        item.connect("decide-destination",destination)
        item.connect("finished",lambda d:self.notify("La descarga terminó.") if not self.closing else None)

    def render_panel(self):
        clear(self.panel)
        header = add(self.panel,box())
        name = self.sheet["name"]
        heading = add(header,label(self.sheet["title"][:130],"subtitle"),True)
        heading.set_max_width_chars(32)
        add(header,button("×",lambda:self.send("home" if name=="error" else "panel"),"Cerrar","close"))
        if name=="reader":
            for item in self.article:
                item_text = ("• " if item["role"]=="item" else "")+item["text"]
                block = add(self.panel,label(item_text,"subtitle" if item["role"]=="heading" else "article"))
                block.set_max_width_chars(53)
                block.set_selectable(True)
            if not self.article:
                add(self.panel,label("No se encontró texto para leer."))
        for row in self.sheet["rows"]:
            style,title,detail,cmd,value = (row[k] for k in ("style","title","detail","cmd","value"))
            if style=="note":
                if title.startswith("Bloqueos en "):
                    continue
                if "reglas de red locales" in title:
                    title="El filtro puede ser detectable. La variación gráfica puede cambiar las imágenes exportadas."
                elif "WebView2" in title:
                    title="Sesión temporal de WebKitGTK. Mochi conserva tus preferencias y favoritos."
                add(self.panel,label(title,"muted"))
            elif style=="heading":
                add(self.panel,label("Mochi · Linux" if title.startswith("Mochi 0.") else title,"heading"))
            elif style=="stats":
                text = "Preparando protección…" if not self.filters.ready else (
                    f"WebKitGTK · {self.filters.total:,} reglas listas".replace(",", "."))
                if not self.tab["home"] and self.tab["host"] in self.prefs["paused"]:
                    text = "Filtro en pausa en " + self.tab["host"]
                if self.filters.error:
                    text = "Error al preparar los filtros"
                add(self.panel,label(text,"heading"))
                if self.filters.error:
                    add(self.panel,button("Reintentar",lambda:self.filters.request(self.prefs)))
            elif style=="toggle":
                line = add(self.panel,box(False,9))
                text = add(line,box(True,3),True)
                add(text,label(title,"heading"))
                add(text,label(detail,"muted"))
                active = row["checked"]
                add(line,button("Sí" if active else "No",lambda v=value:self.send("toggle",v),title,
                                "active" if active else ""))
            elif style in ("provider","zoom"):
                line = add(self.panel,box())
                add(line,label(title,"heading"),True)
                values = (("ddg","DuckDuckGo"),("google","Google"),("brave","Brave")) if style=="provider" else (
                         ("-","−"),("0",value),("+","+"))
                for key, text in values:
                    add(line,button(text,lambda c=style,v=key:self.send(c,v),"","active" if value==key else ""))
            elif cmd:
                line = add(self.panel,box())
                control = add(line,button(title,lambda c=cmd,v=value:self.send(c,v),detail or title),True)
                control.get_child().set_max_width_chars(49)
                control.get_child().set_ellipsize(Pango.EllipsizeMode.END)
                control.get_child().set_xalign(0)
                if style=="entry" and row["checked"]:
                    add(line,button("×",lambda v=value:self.send("unstar",v),"Quitar de favoritos"))
                if detail:
                    add(self.panel,label(detail,"muted"))
            else:
                add(self.panel,label(title+"  "+detail))
        if name=="privacy":
            self.media_control()
        self.panel.show_all()


def main():
    GLib.set_prgname("mochi-browser")
    GLib.set_application_name("Mochi")
    profile = Path(GLib.get_user_config_dir())/"mochi-browser"
    cache = Path(GLib.get_user_cache_dir())/"mochi-browser" / "rules"
    Browser(profile,cache,sys.argv[1] if len(sys.argv)==2 else "")
    Gtk.main()


if __name__=="__main__":
    main()
