import SwiftUI
import WebKit
#if os(macOS)
import AppKit
#else
import UIKit
#endif

/// WebKit handles HTML, media and declarative URL matching. Navigation state
/// and settings stay inside the main actor and the local Blood library.
@MainActor
final class Browser: NSObject, ObservableObject, WKNavigationDelegate, WKUIDelegate {
    @Published private(set) var reply: Response?
    @Published private(set) var activePage: WKWebView?
    @Published private(set) var ready = false
    @Published private(set) var installed = 0
    @Published private(set) var total = 0
    @Published private(set) var filterError = false
    @Published private(set) var article: [Block] = []
    @Published private(set) var fatalMessage = ""
    @Published var toast = ""
    @Published var findVisible = false
    @Published var editing = false
    @Published var address = ""
    @Published var query = ""
    @Published var selectedDialog: Dialog?

    enum Dialog: String, Identifiable {
        case tabs, panel, about
        var id: String { rawValue }
    }

    private lazy var dataStore = WKWebsiteDataStore.nonPersistent()
    private var engine: Engine?
    private var pages = [UInt64:WKWebView]()
    private var pending = [UInt64:Command]()
    private var selectedRules = [WKContentRuleList]()
    private var generation = 0
    private var acceptedCount = 0
    private var nextProgressUpdate: CFAbsoluteTime = 0
    #if os(iOS)
    private var firstFrame: CADisplayLink?
    #endif
    private var toastID = 0
    private var recentSites = [UInt64:String]()
    private var observers = [UInt64:NSKeyValueObservation]()
    private var titleObservers = [UInt64:NSKeyValueObservation]()
    var current: Tab? { reply?.state.selected }

    override init() {
        super.init()
        do {
            let base = try FileManager.default.url(for: .applicationSupportDirectory,in: .userDomainMask,
                                                   appropriateFor: nil,create:true)
            var directory = base.appendingPathComponent("MochiBrowser",isDirectory:true)
            #if DEBUG
            if ProcessInfo.processInfo.arguments.contains("--local-test") {
                directory = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
            }
            #endif
            let core = try Engine(directory:directory)
            let first = try core.event("sync")
            self.engine = core
            reply = first
        } catch {
            fatalMessage = error.localizedDescription
        }
        #if DEBUG
        if ProcessInfo.processInfo.arguments.contains("--local-test") {
            Task { await self.runLocalTest() }
        }
        #endif
    }

    func notify(_ text: String) {
        toastID += 1
        let ticket = toastID
        toast = text
        DispatchQueue.main.asyncAfter(deadline:.now()+3) { [weak self] in
            if self?.toastID == ticket { self?.toast = "" }
        }
    }

    func send(_ cmd: String, _ value: String = "", id: UInt64 = 0) {
        guard let core = engine else { return }
        do {
            let old = current
            let response = try core.event(cmd,value,id)
            let state = response.state
            guard let tab = state.selected else { throw BrowserError.badState }
            reply = response
            if response.action.save {
                do { try core.save(state.prefs) }
                catch { notify("No se pudieron guardar las preferencias.") }
            }
            if !state.notice.isEmpty && !["navigation","title","start","source","finish"].contains(cmd) {
                notify(state.notice)
            }
            if old?.id != tab.id || ["home","go","link","popup","restore"].contains(cmd) {
                query = ""
                editing = false
                findVisible = false
            }
            if !editing { address = tab.home ? "" : tab.address }
            if response.sheet.name.isEmpty {
                if selectedDialog == .panel || ["switch","new","close","go","link","restore","home"].contains(cmd) {
                    selectedDialog = nil
                }
            } else if cmd == "panel" || response.sheet.name == "error" {
                selectedDialog = .panel
            }
            if ["refresh","protection"].contains(response.action.effect) {
                for (id,web) in pages { configureScripts(web,id:id,prefs:state.prefs) }
                compileRules(state.prefs)
            }
            activePage = tab.home ? nil : pages[tab.id]
            performAction(response.action)
        } catch { notify(error.localizedDescription) }
    }

    func dismissPanel() {
        selectedDialog = nil
        if let panel=reply?.sheet, !panel.name.isEmpty {
            send(panel.name == "error" ? "home" : "panel")
        }
    }

    func prepareIfNeeded() {
        // Let the interactive home render before touching WebKit. Navigation
        // still goes through the pending queue until all rules are installed.
        guard generation == 0, engine != nil else { return }
        #if os(iOS)
        guard firstFrame == nil else { return }
        let link = CADisplayLink(target: self, selector: #selector(homePresented(_:)))
        firstFrame = link
        link.add(to: .main, forMode: .common)
        #else
        scheduleRules()
        #endif
    }

    #if os(iOS)
    @objc private func homePresented(_ link: CADisplayLink) {
        link.invalidate()
        firstFrame = nil
        scheduleRules()
    }
    #endif

    private func scheduleRules() {
        DispatchQueue.main.async { [weak self] in
            guard let self, self.generation == 0, let prefs = self.reply?.state.prefs else { return }
            self.compileRules(prefs)
        }
    }

    func retryFilters() {
        if let prefs = reply?.state.prefs { compileRules(prefs) }
    }

    private func compileRules(_ prefs: Preferences) {
        guard let engine else { return }
        generation += 1
        let groups = engine.groups.filter { $0.kind == "ads" ? prefs.ads : prefs.trackers }
        if ready { ready = false }
        if filterError { filterError = false }
        total = groups.reduce(0) { $0 + $1.count }
        acceptedCount = 0
        nextProgressUpdate = CFAbsoluteTimeGetCurrent() + 0.1
        if installed != 0 { installed = 0 }
        loadNext(groups,index:0,rules:[],strict:prefs.aggressive,ticket:generation)
    }

    private func loadNext(_ groups: [FilterGroup],index: Int,rules: [WKContentRuleList],strict: Bool,ticket: Int) {
        guard generation == ticket else { return }
        if index == groups.count {
            selectedRules = rules
            ready = true
            for (id,web) in pages {
                applyRules(web,host:recentSites[id] ?? "")
            }
            let actions = Array(pending.values)
            pending.removeAll()
            actions.forEach(performAction)
            return
        }
        let group = groups[index]
        let includeFirst = group.extra && strict
        let key = "mochi-" + group.checksum + (includeFirst ? "-strict" : "")
        let store: WKContentRuleListStore = WKContentRuleListStore.default()
        func accept(_ filter: WKContentRuleList?) {
            guard self.generation == ticket else { return }
            guard let filter else {
                self.installed = self.acceptedCount
                self.filterError = true
                self.notify(BrowserError.filters.localizedDescription)
                return
            }
            // Reading all cached lists in a burst shouldn't invalidate the
            // complete SwiftUI view hierarchy once per list.
            self.acceptedCount += group.count
            let now = CFAbsoluteTimeGetCurrent()
            if index + 1 == groups.count || now >= self.nextProgressUpdate {
                self.installed = self.acceptedCount
                self.nextProgressUpdate = now + 0.1
            }
            self.loadNext(groups,index:index+1,rules:rules+[filter],strict:strict,ticket:ticket)
        }
        store.lookUpContentRuleList(forIdentifier:key) { [weak self] rule,_ in
            guard let self, self.generation == ticket else { return }
            if let rule { accept(rule); return }
            do {
                var json = String(decoding:try Engine.resource(group.name+".json"),as:UTF8.self)
                if includeFirst {
                    json = json.replacingOccurrences(of:"\"load-type\":[\"third-party\"],", with:"")
                }
                store.compileContentRuleList(forIdentifier:key,encodedContentRuleList:json) { result,_ in
                    accept(result)
                }
            } catch { accept(nil) }
        }
    }

    private func applyRules(_ web: WKWebView,host: String) {
        let user = web.configuration.userContentController
        user.removeAllContentRuleLists()
        if reply?.state.prefs.paused.contains(host) == true { return }
        for list in selectedRules { user.add(list) }
    }

    private func configureScripts(_ web: WKWebView,id: UInt64,prefs: Preferences) {
        let user = web.configuration.userContentController
        user.removeAllUserScripts()
        guard let script = engine?.script(prefs), !script.isEmpty else { return }
        user.addUserScript(WKUserScript(source:script,injectionTime:.atDocumentStart,forMainFrameOnly:false))
    }

    private func createPage(_ id: UInt64) -> WKWebView {
        if let web = pages[id] { return web }
        let config = WKWebViewConfiguration()
        config.websiteDataStore = dataStore
        config.preferences.javaScriptCanOpenWindowsAutomatically = false
        #if os(iOS)
        config.allowsInlineMediaPlayback = true
        #endif
        let web = WKWebView(frame:.zero,configuration:config)
        web.navigationDelegate = self
        web.uiDelegate = self
        web.allowsBackForwardNavigationGestures = true
        web.underPageBackgroundColor = .white
        if let prefs = reply?.state.prefs { configureScripts(web,id:id,prefs:prefs) }
        pages[id] = web
        titleObservers[id] = web.observe(\.title,options:[.new]) { [weak self] page,_ in
            DispatchQueue.main.async {
                guard let self, self.pages[id]===page, let title=page.title, !title.isEmpty else { return }
                self.send("title",String(title.prefix(300)),id:id)
            }
        }
        observers[id] = web.observe(\.url,options:[.new]) { [weak self] page,_ in
            DispatchQueue.main.async {
                guard let self, self.pages[id]===page, let uri=page.url?.absoluteString,
                      self.engine?.allowed(uri)==true else { return }
                self.send("source",uri,id:id)
                self.navigation(page,id:id)
            }
        }
        return web
    }

    private func performAction(_ action: Command) {
        let id = action.id
        let web = pages[id]
        let effect = action.effect
        if !ready && ["load","reload","refresh","protection"].contains(effect) {
            if effect=="load" || pending[id]==nil { pending[id] = action }
            return
        }
        switch effect {
        case "load":
            guard let url = URL(string:action.value), engine?.allowed(action.value)==true else {
                send("finish","Dirección no válida",id:id)
                return
            }
            let page = createPage(id)
            updateHost(page,id:id,url:url)
            if current?.id == id && current?.home == false { activePage = page }
            page.load(URLRequest(url:url))
        case "refresh","protection","reload":
            if let web, let url = web.url, current?.home == false {
                updateHost(web,id:id,url:url)
                web.reload()
            }
        case "close":
            pending.removeValue(forKey:id)
            observers.removeValue(forKey:id)?.invalidate()
            titleObservers.removeValue(forKey:id)?.invalidate()
            recentSites.removeValue(forKey:id)
            web?.navigationDelegate = nil
            web?.uiDelegate = nil
            web?.stopLoading()
            pages.removeValue(forKey:id)
        case "stop":
            if pending.removeValue(forKey:id) != nil {
                send("finish","OperationCanceled",id:id)
                send("home")
            } else { web?.stopLoading() }
        case "back": web?.goBack()
        case "forward": web?.goForward()
        case "zoom": web?.pageZoom = CGFloat((Double(action.value) ?? 100)/100)
        case "find": findVisible = true
        case "read":
            guard let web else { return }
            let url = web.url
            let js = "(document.querySelector('article,main,[role=main]') || document.body).outerHTML.slice(0,1000000)"
            web.evaluateJavaScript(js) { [weak self] result,_ in
                guard let self,self.current?.id==id,self.pages[id]?.url==url else { return }
                guard let html = result as? String,let blocks=try? self.engine?.reader(html) else {
                    self.notify("No se pudo leer la página.")
                    return
                }
                self.article = blocks
                self.send("panel","reader")
            }
        case "copy":
            #if os(macOS)
            NSPasteboard.general.clearContents()
            NSPasteboard.general.setString(action.value,forType:.string)
            #else
            UIPasteboard.general.string = action.value
            #endif
            notify("Enlace copiado")
        default: break
        }
    }

    func find(_ text: String, backwards: Bool = false) {
        let options = WKFindConfiguration()
        options.backwards = backwards
        options.wraps = true
        activePage?.find(text,configuration:options) { [weak self] result in
            if !result.matchFound { self?.notify("No se encontró el texto.") }
        }
    }

    private func updateHost(_ web: WKWebView, id: UInt64, url: URL) {
        let host = (url.host ?? "").lowercased().trimmingCharacters(in:CharacterSet(charactersIn:"."))
        if recentSites[id] != host {
            applyRules(web,host:host)
            recentSites[id] = host
        }
    }

    private func identifier(_ view: WKWebView) -> UInt64? { pages.first { $0.value === view }?.key }

    private func navigation(_ view: WKWebView,id: UInt64) {
        send("navigation",(view.canGoBack ? "b" : "")+(view.canGoForward ? "f" : ""),id:id)
    }

    func webView(_ webView: WKWebView,decidePolicyFor action: WKNavigationAction,
                 decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        guard let id = identifier(webView),let url = action.request.url else { decisionHandler(.cancel); return }
        if action.targetFrame?.isMainFrame == false {
            // Never forward a subframe URL to the browser command channel.
            decisionHandler(.allow)
            return
        }
        guard engine?.allowed(url.absoluteString)==true else { decisionHandler(.cancel); return }
        if action.targetFrame==nil {
            decisionHandler(.cancel)
            if action.navigationType == .linkActivated { send("popup",url.absoluteString,id:id) }
            return
        }
        updateHost(webView,id:id,url:url)
        decisionHandler(.allow)
    }

    func webView(_ webView: WKWebView, didStartProvisionalNavigation navigation: WKNavigation!) {
        guard let id = identifier(webView), let url=webView.url else { return }
        send("start",url.absoluteString,id:id)
    }

    func webView(_ webView: WKWebView,didFinish navigation: WKNavigation!) {
        guard let id=identifier(webView) else { return }
        if let url=webView.url {
            updateHost(webView,id:id,url:url)
            send("source",url.absoluteString,id:id)
        }
        send("title",String((webView.title ?? "").prefix(300)),id:id)
        self.navigation(webView,id:id)
        send("finish","",id:id)
    }

    func webView(_ webView: WKWebView,didFailProvisionalNavigation navigation: WKNavigation!,withError error: Error) {
        failed(webView,error)
    }
    func webView(_ webView: WKWebView, didFail navigation: WKNavigation!, withError error: Error) {
        failed(webView,error)
    }
    private func failed(_ web: WKWebView, _ error: Error) {
        guard let id=identifier(web) else { return }
        let ns=error as NSError
        if ns.domain == NSURLErrorDomain && ns.code == NSURLErrorCancelled {
            if !web.isLoading { send("finish","OperationCanceled",id:id) }
            return
        }
        send("finish",String(error.localizedDescription.prefix(180)),id:id)
    }

    func webViewWebContentProcessDidTerminate(_ webView: WKWebView) {
        if let id=identifier(webView) { send("finish","Se cerró el proceso de la página.",id:id) }
    }

    func webView(_ webView: WKWebView, requestMediaCapturePermissionFor origin: WKSecurityOrigin,
                 initiatedByFrame frame: WKFrameInfo, type: WKMediaCaptureType,
                 decisionHandler: @escaping (WKPermissionDecision) -> Void) {
        decisionHandler(.deny)
    }
}
