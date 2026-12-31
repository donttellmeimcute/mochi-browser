// Offline checks of Mochi's readback script and the local test page.
// Each new context uses a uniform artificial canvas and no browser data.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const source = fs.readFileSync(path.join(__dirname, "../../desktop/privacy.js"), "utf8");
const fixture = fs.readFileSync(path.join(__dirname, "graphics.html"), "utf8")
    .match(/<script>([\s\S]*?)<\/script>/)[1];
const origin = "http://127.0.0.1:18756";
const other = "http://localhost:18756";
const first = [142, 781, 3337, 29305];
const second = [9539, 493, 204, 6091];

function load({site = origin, top = site, seed = first, cache = new Map(), search = ""} = {}) {
    const result = {};
    const location = {origin:site, search, ancestorOrigins:site === top ? [] : [top],
        replace(url) {result.next = url;}, reload() {result.next = "reload";}};
    const element = {};
    const listeners = new Map();
    const frame = {contentWindow:{}, remove() {result.removed = true;}};
    const page = vm.createContext({
        location, result, element, frame,
        setTimeout(fn) {result.timeout = fn; return 1;},
        clearTimeout() {delete result.timeout;},
        sessionStorage:{
            getItem:k => cache.get(k) ?? null,
            setItem:(k,v) => cache.set(k,v), removeItem:k => cache.delete(k)
        },
        addEventListener:(name,callback) => listeners.set(name,callback),
        removeEventListener:name => listeners.delete(name)
    });
    vm.runInContext(`
        window = globalThis;
        parent = location.ancestorOrigins.length
            ? {postMessage(data, target) {result.message = {data, target};}} : window;
        globalThis.CanvasRenderingContext2D = class {
            fillRect() {}
            getImageData(x,y,w,h) {
                const width = Math.abs(w), height = Math.abs(h);
                const data = new Uint8ClampedArray(width*height*4);
                for (let n=0; n<data.length; n+=4) data.set([180,80,100,255],n);
                return {data,width,height};
            }
        };
        globalThis.HTMLCanvasElement = class {
            getContext() {return new CanvasRenderingContext2D();}
        };
        document = {
            getElementById: () => element,
            createElement: tag => tag === "canvas" ? new HTMLCanvasElement() : frame,
            body: {appendChild() {}}
        };
    `,page);
    if (seed) vm.runInContext(source.replace("__SESSION_WORDS__", seed.join(",")),page);
    vm.runInContext(fixture,page);
    return {element, result, frame, listeners, sample: () => vm.runInContext("sample()",page),
        install: () => vm.runInContext(source.replace("__SESSION_WORDS__", first.join(",")),page)};
}

const cache = new Map();
const visit = load({cache});
assert.equal(visit.result.next, "/graphics?reload");
const reload = load({cache, search:"?reload"});
assert.equal(reload.frame.src, other + "/graphics");
assert.equal(reload.sample(), visit.sample());
assert.notEqual(reload.sample(), load({seed:second}).sample());
const child = load({site:other, top:origin});
assert.notEqual(child.sample(), reload.sample());
assert.notEqual(child.sample(), load({site:other}).sample());
const {data,target} = child.result.message;
assert.equal(target, origin);
const receive = reload.listeners.get("message");
receive({source:{}, origin:other, data});
receive({source:reload.frame.contentWindow, origin:"https://unrelated.example", data});
assert.equal(reload.element.textContent, undefined);
receive({source:reload.frame.contentWindow, origin:other, data});
assert.equal(reload.element.textContent, "Canvas separado por origen");
assert.equal(reload.result.removed, true);
assert.equal(reload.result.timeout, undefined);
assert.equal(cache.size, 0);

function latePass(enable) {
    const page = load({cache,search:"?legacy",seed:null});
    assert.equal(page.sample(),null);
    if (enable) page.install();
    page.listeners.get("load")();
    page.result.timeout();
    return page;
}
assert.equal(latePass(true).result.next,"reload");
assert.equal(latePass(true).element.textContent,"Canvas activo al finalizar · primera lectura sin proteger");
assert.equal(latePass(false).element.textContent,"Canvas sin variación al finalizar · primera lectura sin proteger");
assert.equal(cache.size,0);

const disabled = load({seed:null, search:"?reload", cache});
assert.equal(disabled.sample(), null);
assert.equal(disabled.element.textContent, "Canvas sin variación");
const restored = load({cache, search:"?reload"});
assert.equal(restored.result.next, "/graphics?reload");
assert.equal(restored.sample(), visit.sample());
const changed = load({cache, seed:second, search:"?reload"});
assert.equal(changed.element.textContent, "Revisar Canvas · recarga");
assert.equal(cache.size, 0);
console.log("PASS synthetic Canvas reads, crop, reload, session, frame origins, opt-out and restore");
