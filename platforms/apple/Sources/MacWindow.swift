#if os(macOS)
import SwiftUI
import AppKit
import Combine

@main
struct MochiMac {
    @MainActor static func main() {
        let app = NSApplication.shared
        let delegate = BrowserWindow()
        app.setActivationPolicy(.regular)
        app.delegate = delegate
        withExtendedLifetime(delegate) { app.run() }
    }
}

// The first tab accepts input immediately. Hand the same Browser to the
// full SwiftUI interface once it needs a document, a panel or multiple tabs.
// This is a one-way transition so a later Home never loses its page history.
private extension Browser {
    var canShowFirstTab: Bool {
        guard let state = reply?.state, let tab = state.selected else { return false }
        return state.tabs.count == 1 && tab.home && tab.address.isEmpty &&
            selectedDialog == nil && !findVisible && toast.isEmpty && fatalMessage.isEmpty
    }
}

private final class StartPage: NSView {
    override var isFlipped: Bool { true }
    let bar: EmptyTabControls
    let home: HomeSurface
    let browser: Browser

    init(_ browser: Browser) {
        self.browser = browser
        bar = EmptyTabControls(browser)
        home = HomeSurface(browser:browser,links:Home(browser:browser).links)
        super.init(frame:NSRect(x:0,y:0,width:1140,height:760))
        addSubview(home)
        addSubview(bar)
        refresh()
    }
    required init?(coder: NSCoder) { nil }
    override func layout() {
        super.layout()
        bar.frame = NSRect(x:0,y:0,width:bounds.width,height:99)
        home.frame = NSRect(x:0,y:99,width:bounds.width,height:max(0,bounds.height-99))
    }
    func refresh() {
        bar.sync()
        home.update(Home(browser:browser).desktopStatus)
    }
}

@MainActor
private final class BrowserWindow: NSObject, NSApplicationDelegate {
    private let browser = Browser()
    private var window: NSWindow?
    private var notifications: AnyCancellable?
    private var updating = false

    func applicationDidFinishLaunching(_ notification: Notification) {
        let frame = NSRect(x:0,y:0,width:1140,height:760)
        let window = NSWindow(contentRect:frame,styleMask:[.titled,.closable,.miniaturizable,.resizable],
                              backing:.buffered,defer:false)
        self.window = window
        window.appearance = NSAppearance(named:.aqua)
        window.title = "Mochi"
        window.isReleasedWhenClosed = false
        window.contentMinSize = NSSize(width:730,height:540)
        window.center()
        window.setFrameAutosaveName("MochiBrowser")
        configureMenus()
        if browser.canShowFirstTab {
            window.contentView = StartPage(browser)
            notifications = browser.objectWillChange.sink { [weak self] _ in self?.schedule() }
        } else {
            displayBrowser(window)
        }
        window.makeKeyAndOrderFront(nil)
        NSApp.activate()
        browser.prepareIfNeeded()
    }

    private func schedule() {
        guard !updating else { return }
        updating = true
        DispatchQueue.main.async { [weak self] in
            guard let self, let window = self.window else { return }
            self.updating = false
            if self.browser.canShowFirstTab {
                (window.contentView as? StartPage)?.refresh()
            } else {
                self.displayBrowser(window)
            }
        }
    }

    private func displayBrowser(_ window: NSWindow) {
        notifications?.cancel()
        notifications = nil
        let view = NSHostingView(rootView:MainView(browser:browser))
        let frame = window.contentView?.bounds ?? .zero
        view.frame = frame
        view.sizingOptions = []
        view.autoresizingMask = [.width,.height]
        window.contentView = view
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }
    @objc private func command(_ item: NSMenuItem) {
        guard let name = item.representedObject as? String else { return }
        switch name {
        case "focus": NotificationCenter.default.post(name:.focusMochi,object:nil)
        case "history","bookmarks","privacy","settings": browser.send("panel",name)
        default: browser.send(name)
        }
    }

    private func configureMenus() {
        let bar = NSMenu()
        func menu(_ label: String) -> NSMenu {
            let menu = NSMenu(title:label)
            let item = NSMenuItem()
            bar.addItem(item)
            item.submenu = menu
            return menu
        }
        func add(_ menu: NSMenu,_ label: String,_ key: String,_ action: String) {
            let item = menu.addItem(withTitle:label,action:#selector(command(_:)),keyEquivalent:key.lowercased())
            if key != key.lowercased() { item.keyEquivalentModifierMask = [.command,.shift] }
            item.target = self
            item.representedObject = action
        }
        let app = menu("Mochi")
        app.addItem(withTitle:"Acerca de Mochi",action:#selector(NSApplication.orderFrontStandardAboutPanel(_:)),keyEquivalent:"")
        add(app,"Ajustes…",",","settings")
        app.addItem(.separator())
        app.addItem(withTitle:"Ocultar Mochi",action:#selector(NSApplication.hide(_:)),keyEquivalent:"h")
        let hideOthers = app.addItem(withTitle:"Ocultar otros",action:#selector(NSApplication.hideOtherApplications(_:)),keyEquivalent:"h")
        hideOthers.keyEquivalentModifierMask = [.command,.option]
        app.addItem(withTitle:"Mostrar todo",action:#selector(NSApplication.unhideAllApplications(_:)),keyEquivalent:"")
        app.addItem(.separator())
        app.addItem(withTitle:"Salir de Mochi",action:#selector(NSApplication.terminate(_:)),keyEquivalent:"q")
        let file = menu("Archivo")
        add(file,"Nueva pestaña","t","new")
        add(file,"Reabrir pestaña","T","restore")
        add(file,"Cerrar pestaña","W","close")
        file.addItem(withTitle:"Cerrar ventana",action:#selector(NSWindow.performClose(_:)),keyEquivalent:"w")
        let edit = menu("Edición")
        for (label,key,selector) in [("Deshacer","z","undo:"),("Rehacer","Z","redo:"),
            ("Cortar","x","cut:"),("Copiar","c","copy:"),("Pegar","v","paste:"),("Seleccionar todo","a","selectAll:")] {
            let item = edit.addItem(withTitle:label,action:NSSelectorFromString(selector),keyEquivalent:key.lowercased())
            if key == "Z" { item.keyEquivalentModifierMask = [.command,.shift] }
        }
        let navigation = menu("Navegación")
        add(navigation,"Escribir dirección","l","focus")
        add(navigation,"Recargar","r","reload")
        add(navigation,"Buscar en la página","f","find")
        add(navigation,"Guardar favorito","d","star")
        add(navigation,"Historial","y","history")
        add(navigation,"Favoritos","B","bookmarks")
        add(navigation,"Protección","P","privacy")
        let win = menu("Ventana")
        win.addItem(withTitle:"Minimizar",action:#selector(NSWindow.performMiniaturize(_:)),keyEquivalent:"m")
        win.addItem(withTitle:"Zoom",action:#selector(NSWindow.performZoom(_:)),keyEquivalent:"")
        let expand = win.addItem(withTitle:"Alternar pantalla completa",action:#selector(NSWindow.toggleFullScreen(_:)),keyEquivalent:"f")
        expand.keyEquivalentModifierMask = [.command,.control]
        NSApp.mainMenu = bar
        NSApp.windowsMenu = win
    }
}
#endif
