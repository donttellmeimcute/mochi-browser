import Foundation

struct SavedLink: Codable { let title, address: String }
struct Preferences: Codable {
    let ads, trackers, fingerprint, aggressive: Bool
    let provider: String
    let paused: [String]
    let bookmarks: [SavedLink]
}
struct Tab: Decodable, Identifiable {
    let id: UInt64
    let address, host, title, error: String
    let home, loading, back, forward: Bool
    let zoom: Int
}
struct Session: Decodable {
    let active: UInt64
    let tabs: [Tab]
    let panel, notice: String
    let history: [SavedLink]
    let prefs: Preferences
    let can_restore: Bool
    var selected: Tab? { tabs.first { $0.id == active } }
}
struct Command: Decodable {
    let effect, value: String
    let id: UInt64
    let save: Bool
}
struct Item: Decodable {
    let title, detail, style, cmd, value: String
    let checked: Bool
}
struct Panel: Decodable {
    let name, title: String
    let rows: [Item]
}
struct Response: Decodable { let state: Session; let action: Command; let sheet: Panel }
struct Block: Decodable { let role, text: String }
struct FilterGroup: Decodable {
    let name, kind, checksum: String
    let extra: Bool
    let count: Int
}
private struct Sites: Decodable { let cosmetic, video: [String] }
private struct Input: Encodable { let cmd, value: String; let id: UInt64 }
enum BrowserError: LocalizedError {
    case missingData, engine, filters, badState
    var errorDescription: String? {
        switch self {
        case .missingData: return "No se encontraron todos los datos de Mochi."
        case .engine: return "El núcleo de navegación no pudo completar la operación."
        case .filters: return "WebKit no pudo preparar las reglas. Vuelve a intentarlo."
        case .badState: return "No se recibió una pestaña válida."
        }
    }
}

private extension Data {
    func withBytes<T>(_ callback: (UnsafePointer<UInt8>?, Int) -> T) -> T {
        withUnsafeBytes { callback($0.bindMemory(to: UInt8.self).baseAddress, $0.count) }
    }
}

/// The Blood handle, callback and output buffer all belong to the main thread.
@MainActor
final class Engine {
    private var handle: UInt64 = 0
    private var hasReaderEntities = false
    private let decoder = JSONDecoder()
    private let encoder = JSONEncoder()
    private let settingsURL: URL
    private let privacy, placements, cosmetic: String
    private let sites: Sites
    let groups: [FilterGroup]

    nonisolated static func resource(_ name: String) throws -> Data {
        guard let base = Bundle.main.resourceURL else { throw BrowserError.missingData }
        return try Data(contentsOf: base.appendingPathComponent("MochiData").appendingPathComponent(name),
                        options: .mappedIfSafe)
    }

    init(directory: URL) throws {
        try FileManager.default.createDirectory(at: directory, withIntermediateDirectories: true)
        settingsURL = directory.appendingPathComponent("preferencias.json")
        let seed = (0..<4).map { _ in String(UInt32.random(in: UInt32.min...UInt32.max)) }.joined(separator: ",")
        privacy = String(decoding: try Self.resource("privacy.js"), as: UTF8.self)
            .replacingOccurrences(of: "__SESSION_WORDS__", with: seed)
        placements = String(decoding: try Self.resource("placements.js"), as: UTF8.self)
        cosmetic = String(decoding: try Self.resource("video.js"), as: UTF8.self)
        sites = try decoder.decode(Sites.self, from: Self.resource("hosts.json"))
        groups = try decoder.decode([FilterGroup].self, from: Self.resource("filters.json"))
        // WebKit handles third-party matching on Apple platforms. Browser
        // commands and the reader never consult the native public suffix table.
        handle = mochi_open(nil, 0)
        guard blood_last_trap_code()==0, handle != 0 else { throw BrowserError.engine }
        if let prefs = try? Data(contentsOf: settingsURL, options: .mappedIfSafe), prefs.count <= 2_097_152 {
            _ = prefs.withBytes { mochi_config(handle,$0,$1) }
            guard blood_last_trap_code()==0 else { throw BrowserError.engine }
        }
    }

    deinit { if handle != 0 { _ = mochi_close(handle) } }

    func allowed(_ address: String) -> Bool {
        guard address.utf8.count <= 8192 else { return false }
        let result = Data(address.utf8).withBytes { mochi_web_url($0,$1) }
        return blood_last_trap_code()==0 && result
    }

    private func take<T: Decodable>(_ count: UInt64, _ type: T.Type) throws -> T {
        guard blood_last_trap_code()==0, count > 0, count <= 16_777_216 else { throw BrowserError.engine }
        var result = Data(count: Int(count))
        let copied = result.withUnsafeMutableBytes { raw in
            mochi_read(handle, raw.bindMemory(to: UInt8.self).baseAddress, raw.count)
        }
        guard blood_last_trap_code()==0, count == copied else { throw BrowserError.engine }
        return try decoder.decode(type, from: result)
    }

    func event(_ command: String, _ value: String = "", _ tab: UInt64 = 0) throws -> Response {
        let input = try encoder.encode(Input(cmd: command, value: value, id: tab))
        let length = input.withBytes { mochi_dispatch(handle,$0,$1) }
        let reply = try take(length,Response.self)
        guard reply.state.selected != nil else { throw BrowserError.badState }
        return reply
    }

    func save(_ prefs: Preferences) throws {
        let data = try encoder.encode(prefs)
        guard data.count <= 2_097_152 else { throw BrowserError.badState }
        try data.write(to: settingsURL, options: .atomic)
    }

    func reader(_ html: String) throws -> [Block] {
        if !hasReaderEntities {
            let entities = try Self.resource("html_entity_names.csv")
            let total = entities.withBytes { mochi_entities(handle,$0,$1) }
            guard blood_last_trap_code()==0, total == 2231 else { throw BrowserError.missingData }
            hasReaderEntities = true
        }
        let length = Data(html.utf8).withBytes { mochi_reader(handle,$0,$1) }
        return try take(length, [Block].self)
    }

    func script(_ prefs: Preferences) -> String {
        func confirmed(_ list: [String]) -> String {
            // Only compile constants from the app's resources into a web page.
            let allowed = list.filter { !prefs.paused.contains($0) }
            return String(decoding: (try? encoder.encode(allowed)) ?? Data("[]".utf8), as: UTF8.self)
        }
        var parts = prefs.fingerprint ? [privacy] : []
        if prefs.ads {
            parts.append(placements.replacingOccurrences(of: "__VIDEO_HOSTS__",with: confirmed(sites.video)))
            parts.append(cosmetic.replacingOccurrences(of: "__COSMETIC_HOSTS__",with: confirmed(sites.cosmetic)))
        }
        return parts.joined(separator: "\n")
    }
}
