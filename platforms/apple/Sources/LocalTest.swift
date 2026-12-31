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
            send("new")
            let url = "http://127.0.0.1:18756/home"
            send("go",url)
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
            try "PASS \(total) rules, WebKit, third-party requests, pause, reader, tabs, bookmarks, history, video frames\n"
                .write(to:result,atomically:true,encoding:.utf8)
        } catch {
            try? "FAIL \(error)\n".write(to:result,atomically:true,encoding:.utf8)
        }
    }
}
#endif
