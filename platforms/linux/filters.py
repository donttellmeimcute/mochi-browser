"""Compile fixed local rule groups once and reuse WebKit's per-user cache."""
import json
from pathlib import Path
import gi
gi.require_version("WebKit2", "4.1")
from gi.repository import WebKit2 as WK, GLib
from engine import DATA


class Filters:
    def __init__(self, directory, changed):
        path = Path(directory)
        path.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.store = WK.UserContentFilterStore.new(str(path))
        self.manifest = json.loads((DATA/"filters.json").read_text(encoding="utf8"))
        self.compiled = {}
        self.queue = []
        self.changed = changed
        self.in_progress = None
        self.error = None
        self.closed = False
        self.active = []

    def request(self, prefs):
        active = []
        for group in self.manifest:
            if not prefs[group["kind"]]:
                continue
            first = group["extra"] and prefs["aggressive"]
            key = "mochi-" + group["checksum"] + ("-strict" if first else "")
            active.append((key, group, first))
        self.active = active
        self.queue = [entry for entry in active if entry[0] not in self.compiled and entry!=self.in_progress]
        self.error = None
        self.pump()

    @property
    def total(self):
        return sum(group["count"] for _,group,_ in self.active)

    @property
    def installed(self):
        return sum(group["count"] for key,group,_ in self.active if key in self.compiled)

    @property
    def ready(self):
        return self.installed == self.total

    def pump(self):
        if self.closed or self.in_progress or self.error:
            return
        if self.queue:
            self.in_progress = self.queue.pop(0)
            self.store.load(self.in_progress[0],None,self.loaded)
        else:
            self.changed()

    def loaded(self, store, result):
        if self.closed:
            return
        try:
            value = store.load_finish(result)
        except GLib.Error:
            value = None
        if value:
            self.accept(value)
            return
        key, group, first = self.in_progress
        try:
            source = (DATA/(group["name"]+".json")).read_bytes()
            if first:
                source = source.replace(b'"load-type":["third-party"],',b'')
            store.save(key,GLib.Bytes.new(source),None,self.saved)
        except Exception as error:
            self.fail(error)

    def saved(self, store, result):
        if self.closed:
            return
        try:
            rule_list = store.save_finish(result)
        except GLib.Error as error:
            self.fail(error)
            return
        self.accept(rule_list)

    def fail(self, error):
        self.error = str(error)
        self.in_progress = None
        self.changed()

    def accept(self, rule_list):
        self.compiled[self.in_progress[0]] = rule_list
        self.in_progress = None
        if self.queue:
            self.changed()
        self.pump()

    def apply(self, manager, paused):
        manager.remove_all_filters()
        if paused:
            return
        for key, _, _ in self.active:
            if key in self.compiled:
                manager.add_filter(self.compiled[key])
