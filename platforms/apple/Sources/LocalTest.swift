#if DEBUG
import Foundation
import WebKit
#if os(macOS)
import AppKit
#else
import UIKit
#endif

// Only a debug build started with --local-test can use this loopback scenario.
// No remote web content can start it or supply commands.
@MainActor
extension Browser {
    private struct Problem: Error, CustomStringConvertible { let description: String }

    private func check(_ condition: Bool, _ reason: String) throws {
        if !condition { throw Problem(description: reason) }
    }

    private func waitFor(_ description: String, _ test: () -> Bool) async throws {
        for _ in 0..<500 {
            if test() { return }
            if !fatalMessage.isEmpty || filterError || reply?.sheet.name == "error" { break }
            try await Task.sleep(nanoseconds:100_000_000)
        }
        let summary = "rules \(installed) / \(total), loading \(current?.loading == true), title \(activePage?.title ?? "-")"
        throw Problem(description:"\(description) - \(summary) - \(current?.error ?? "") \(fatalMessage) \(toast)")
    }

    private func capture(_ name: String, in out: URL) async throws {
        try await Task.sleep(nanoseconds:700_000_000)
        #if os(macOS)
        NSApp.activate(ignoringOtherApps:true)
        let main = NSApp.windows.first(where:{ $0.isVisible && $0.contentView != nil && $0.frame.width>690 })
        let modal = main?.attachedSheet ?? NSApp.windows.first(where:{ $0.isVisible && $0.sheetParent != nil })
        guard let view = (modal ?? main)?.contentView,
              let rep = view.bitmapImageRepForCachingDisplay(in:view.bounds) else {
            throw Problem(description:"No se pudo leer la ventana de Mochi")
        }
        view.cacheDisplay(in:view.bounds,to:rep)
        let bytes = rep.representation(using:.png,properties:[:])
        #else
        let windows = UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }.flatMap { $0.windows }
        guard let win = windows.first(where:{ $0.isKeyWindow }) else {
            throw Problem(description:"No se pudo leer la ventana del simulador")
        }
        let bytes = UIGraphicsImageRenderer(bounds:win.bounds).image { _ in
            win.drawHierarchy(in:win.bounds,afterScreenUpdates:true)
        }.pngData()
        #endif
        guard let bytes, bytes.count>1000 else { throw Problem(description:"Imagen vacía") }
        try bytes.write(to:out.appendingPathComponent(name+".png"),options:.atomic)
    }

    #if os(macOS)
    private func findView<T: NSView>(_ type: T.Type, in root: NSView) -> T? {
        if let match = root as? T { return match }
        for child in root.subviews {
            if let match = findView(type,in:child) { return match }
        }
        return nil
    }

    private func testFirstWindow() async throws -> NSWindow {
        guard let win = NSApp.windows.first(where: { $0.isVisible && $0.frame.width > 700 }),
              let root = win.contentView, let bar = findView(EmptyTabControls.self,in:root),
              let search = findView(HomeSurface.self,in:root),
              let input = findView(NSTextField.self,in:bar),
              let menu = NSApp.mainMenu?.items.compactMap({ $0.submenu }).first(where: { $0.title == "Navegación" })
        else { throw Problem(description:"Falta la página de inicio del Mac") }
        let buttons = bar.subviews.compactMap { $0 as? NSButton }
        guard let plus = buttons.first(where: { $0.title == "Nueva pestaña" }),
              let clear = buttons.first(where: { $0.title == "Borrar dirección" }),
              let shortcut = menu.items.firstIndex(where: { $0.keyEquivalent == "l" }) else {
            throw Problem(description:"Falta un control de la barra de direcciones")
        }
        try check(input.frame.width >= 350 && search.bounds.width >= 700,"Inicio recortado")
        menu.performActionForItem(at:shortcut)
        guard let editor = input.currentEditor() as? NSTextView else {
            throw Problem(description:"Acceso a la barra de direcciones")
        }
        editor.insertText("hola",replacementRange:NSRange(location:0,length:0))
        try check(!clear.isHidden && address == "hola","Escritura en la barra")
        clear.performClick(nil)
        try check(clear.isHidden && address.isEmpty && input.stringValue.isEmpty,"Borrar dirección")

        #if arch(arm64)
        guard let shield = buttons.first(where: { $0.title == "Protección" }) else {
            throw Problem(description:"Falta el acceso a protección")
        }
        shield.performClick(nil)
        try await waitFor("Panel de privacidad al iniciar") {
            self.reply?.sheet.name == "privacy" && win.attachedSheet?.isVisible == true
        }
        dismissPanel()
        try await waitFor("Cerrar panel de privacidad") { win.attachedSheet == nil }
        send("new")
        #else
        plus.performClick(nil)
        #endif
        try check(current?.id == 2,"Nueva pestaña desde el inicio")
        return win
    }

    private func testHomeSearch(_ win: NSWindow,_ url: String) async throws {
        try await waitFor("Inicio tras abrir otra pestaña") {
            guard let root = win.contentView else { return false }
            return self.findView(EmptyTabControls.self,in:root) == nil &&
                (self.findView(HomeSurface.self,in:root)?.bounds.width ?? 0) > 690
        }
        guard let root = win.contentView, let home = findView(HomeSurface.self,in:root),
              let input = findView(NSTextField.self,in:home) else {
            throw Problem(description:"Falta la búsqueda de inicio")
        }
        let buttons = home.subviews.compactMap { $0 as? NSButton }
        try check(buttons.count == 8 && input.frame.width > 400,"Accesos de inicio y campo de búsqueda")
        guard let privacy = buttons.first(where:{ $0.title == "Privacidad" }) else {
            throw Problem(description:"Falta el acceso de privacidad")
        }
        privacy.performClick(nil)
        try await waitFor("Acceso de privacidad desde el inicio") {
            self.reply?.sheet.name == "privacy" && win.attachedSheet?.isVisible == true
        }
        dismissPanel()
        try await waitFor("Cerrar privacidad") { win.attachedSheet == nil }
        // Exercise the same pending queue as a URL submitted before first
        // preparation finishes. The WebKit lookup completes asynchronously.
        retryFilters()
        try check(!ready && activePage == nil,"Preparación pendiente en una pestaña nueva")
        input.stringValue = url
        try check(input.sendAction(input.action,to:input.target),"Acción de búsqueda")
        try check(!ready && activePage == nil,"La página debe esperar a la protección")
    }
    #endif

    func runLocalTest() async {
        let files = FileManager.default
        #if os(macOS)
        guard let location = ProcessInfo.processInfo.environment["MOCHI_QA_PATH"] else { return }
        let folder = URL(fileURLWithPath:location,isDirectory:true)
        #else
        let folder = files.urls(for:.documentDirectory,in:.userDomainMask)[0].appendingPathComponent("MochiQA")
        #endif
        let result = folder.appendingPathComponent("result.txt")
        do {
            try files.createDirectory(at:folder,withIntermediateDirectories:true)
            try await waitFor("Protección") { ready && installed == total && installed > 100_000 }
            try check(current?.home == true,"Inicio")
            try await capture("inicio",in:folder)
            let url = "http://127.0.0.1:18756/home"
            #if os(macOS)
            let window = try await testFirstWindow()
            try await testHomeSearch(window,url)
            #else
            send("new")
            send("go",url)
            #endif
            try await waitFor("Bloqueo de anuncio y píxel") {
                self.current?.loading == false && self.activePage?.title == "Filtro activo"
            }
            try check(activePage?.configuration.websiteDataStore.isPersistent == false,"Sesión temporal")
            try check(current?.id == 2 && current?.address == url, "Dirección")
            send("star")
            try check(reply?.state.prefs.bookmarks.count == 1, "Favorito")
            send("panel","privacy")
            try await capture("proteccion",in:folder)
            send("toggle","site")
            try check(reply?.state.prefs.paused == ["127.0.0.1"], "Excepción por sitio")
            try await waitFor("Excepción, acceso de ambos recursos") {
                self.current?.loading == false && self.activePage?.title == "Filtro en pausa"
            }
            send("toggle","site")
            try await waitFor("Recuperación de filtros") {
                self.current?.loading == false && self.activePage?.title == "Filtro activo"
            }
            dismissPanel()
            try await Task.sleep(nanoseconds:650_000_000)
            send("read")
            try await waitFor("Artículo") { self.article.contains { $0.text.contains("Prueba de lectura") } }
            try await capture("lectura",in:folder)
            dismissPanel()
            send("close")
            try check(current?.id == 1 && current?.home == true, "Cerrar")
            send("restore")
            try await waitFor("Reapertura") { self.activePage?.title == "Filtro activo" && self.current?.loading == false }
            try check(current?.id == 3 && current?.address == url, "Restaurar")
            send("panel","settings")
            send("provider","brave")
            try check(reply?.state.prefs.provider == "brave","Buscador")
            try check(reply?.state.history.count == 1,"Historial")
            dismissPanel()
            try await Task.sleep(nanoseconds:650_000_000)
            send("go","http://127.0.0.1:18756/player")
            try await waitFor("Página de vídeo") {
                self.activePage?.title == "Prueba multimedia" && self.current?.loading == false
            }
            _ = try await activePage?.evaluateJavaScript("document.getElementById('go').click(); true")
            try await waitFor("Vídeo bloqueado o sin imagen") { self.activePage?.title == "Vídeo activo" }
            send("go","http://127.0.0.1:18756/twitch-break?manual")
            try await waitFor("Prueba de pausa de Twitch") {
                self.activePage?.title == "Pausa local" && self.current?.loading == false
            }
            _ = try await activePage?.evaluateJavaScript("document.querySelector('header button').click(); true")
            try await waitFor("Recuperación del vídeo") {
                self.activePage?.title == "Directo protegido" || self.activePage?.title == "Error de pausa"
            }
            let report = try await activePage?.evaluateJavaScript("JSON.stringify(window.breakReport)") as? String ?? ""
            try report.write(to:folder.appendingPathComponent("twitch-local.json"),atomically:true,encoding:.utf8)
            try check(activePage?.title == "Directo protegido","Fallo de pausa local \(report)")
            send("go","http://127.0.0.1:18756/eme")
            try await waitFor("Comprobación de EME sin licencias") {
                self.activePage?.title == "EME completado" && self.current?.loading == false
            }
            let eme = try await activePage?.evaluateJavaScript("JSON.stringify(window.emeReport)") as? String ?? ""
            try eme.write(to:folder.appendingPathComponent("eme.json"),atomically:true,encoding:.utf8)
            try "PASS \(total) rules, WebKit, third-party requests, pause, reader, tabs, bookmarks, history, video frames, simulated Twitch break, EME \(eme)\n"
                .write(to:result,atomically:true,encoding:.utf8)
        } catch {
            try? "FAIL \(error)\n".write(to:result,atomically:true,encoding:.utf8)
        }
    }
}
#endif
