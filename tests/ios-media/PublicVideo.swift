#if DEBUG && targetEnvironment(simulator)
import Foundation
import WebKit

// Only the opt-in simulator test copies this file into an isolated Xcode project.
private struct Reading: Decodable {
    let outcome: String
    let time, duration, edge: Double
    let width, frames, decoded, presented: Int
    let ended, live, indefinite, currentBroadcast: Bool
}

private struct Observation: Encodable {
    let service, key: String
    let tab: UInt64
    var result = "navigation"
    var samples = 0
    var videoSamples = 0
    var playerAt = -1.0
    var firstProgressAt = -1.0
    var progress = 0.0
    var maxStall = 0.0
    var maxInterval = 0.0
    var duration = 0.0
    var frames = 0
    var decoded = 0
    var presented = 0
    var labelSamples = 0
    var indefiniteSamples = 0
    var currentSamples = 0
    var edgeUpdates = 0
    var edgeAdvance = 0.0
    var leadProgress = 0.0
    var timeToSignal = -1.0
    var liveSeconds = 0.0
    var liveProgress = 0.0
    var liveFrameUpdates = 0
    var frameIncreases = 0
    var liveSignals = 0
    var jumps = 0
    var width = 0
    var live = false
    var ended = false
}

private let clips: [(String,Double)] = [
    ("jNQXAC9IVRw", 19.02), ("0Bmhjf0rKe8", 16.72), ("93hq0YU3Gqk", 18.08),
    ("kkwiQmGWK4c", 38.90), ("OQSNhk5ICTI", 209.18)
]
private let channels = [
    "crittervision", "wildlifecam", "birdgardensofnaples", "californiabirbs",
    "theworldbirdsanctuary", "wolfconservationcenter", "dalscone",
    "hoothouselivestream", "alveus", "city_cat_tv"
]
private let gates: Set<String> = ["verification", "authentication", "consent", "warning"]

@MainActor
extension Browser {
    // Separate from the public sample. Exercise the installed scripts against
    // local DOM fixtures, including the case the player cannot be used.
    private func checkLocalVideo(_ observer: String, _ tab: UInt64, _ done: URL) async throws {
        let fixture = String(decoding:try Engine.resource("qa-local.js"),as:UTF8.self)
        for name in ["matching","different","restricted","twitch"] {
            let local = "http://127.0.0.1:18756/player?sample=" + name
            send("go",local)
            for _ in 0..<400 {
                if activePage?.url?.absoluteString == local && activePage?.title == "Prueba multimedia"
                    && activePage?.isLoading == false { break }
                try await Task.sleep(nanoseconds:100_000_000)
            }
            guard current?.id == tab, ready, installed == total, !filterError,
                  let page = activePage, page.url?.absoluteString == local,
                  page.title == "Prueba multimedia", !page.isLoading,
                  !page.configuration.websiteDataStore.isPersistent,
                  let script = page.configuration.userContentController.userScripts.first?.source,
                  script.contains("adPlacements"), script.contains("ytm-ad-slot-renderer")
            else { throw BrowserError.badState }
            let js = fixture.replacingOccurrences(of:"/* MOCHI_OBSERVE */",with:observer)
                .replacingOccurrences(of:"/* MOCHI_POLICY */",with:script)
            let result = try await page.callAsyncJavaScript(js,
                arguments:["caseName":name,"isTwitch":name=="twitch"],in:nil,contentWorld:.defaultClient)
            let code = result as? String
            if code != "ok" {
                let problem = String((code ?? "invalid").filter { $0.isLetter }.prefix(40))
                try "FAIL local \(name) \(problem)\n".write(to:done,atomically:true,encoding:.utf8)
                return
            }
            _ = try await page.evaluateJavaScript("document.getElementById('go').click(); true")
            for _ in 0..<150 {
                if page.title == "Vídeo activo" { break }
                try await Task.sleep(nanoseconds:100_000_000)
            }
            guard current?.id == tab, page.title == "Vídeo activo" else { throw BrowserError.badState }
        }
        try "PASS 4 local WebKit video scenarios, warnings, ad slots, tracking and protected playback\n"
            .write(to:done,atomically:true,encoding:.utf8)
    }

    private func measurePublicVideo(_ key: String, expected: Double?, tab: UInt64, js: String) async -> Observation {
        let yt = expected != nil
        let service = yt ? "youtube" : "twitch"
        let target = yt ? "https://www.youtube.com/watch?v=" + key : "https://www.twitch.tv/" + key
        var row = Observation(service:service, key:key, tab:tab)
        send("go",target)
        let start = Date()
        var requested = false
        var lastPlayhead: Double?
        var firstEdge: Double?
        var previousEdge: Double?
        var previous: Date?
        var firstFrame: Date?
        var lastAdvance: Date?
        var confirmed: Date?
        var lastPresented = 0
        var lastQuality = 0
        var lastDecoded = 0
        let deadline = expected.map { $0 + 65 } ?? 240
        while Date().timeIntervalSince(start) < deadline {
            try? await Task.sleep(nanoseconds:yt ? 390_000_000 : 880_000_000)
            guard current?.id == tab, ready, !filterError else { row.result = "sessionChanged"; break }
            if let origin = firstFrame, Date().timeIntervalSince(origin) > (expected ?? 125) + 25 { break }
            if firstFrame == nil {
                // A cold WKWebView and an already visible player have different
                // startup costs. Give the player time to start after it appears.
                let elapsed = Date().timeIntervalSince(start)
                let limit = row.playerAt < 0 ? 80 : min(100, row.playerAt + 42)
                if elapsed > (yt ? 42 : limit) { break }
            }
            guard let view = activePage, view.configuration.websiteDataStore.isPersistent == false else {
                if current?.error.isEmpty == false { row.result = "loadError"; break }
                continue
            }
            let reading: Reading
            do {
                guard let raw = try await view.callAsyncJavaScript(js,
                    arguments:["key":key, "service":service, "start":!requested],
                    in:nil, contentWorld:.defaultClient) else { continue }
                let bytes = try JSONSerialization.data(withJSONObject:raw)
                reading = try JSONDecoder().decode(Reading.self, from:bytes)
            } catch {
                if view.isLoading { continue }
                row.result = "observationError"
                continue
            }
            let now = Date()
            row.samples += 1
            row.result = reading.outcome
            if gates.contains(row.result) || ["ad","offline","unavailable","mediaError"].contains(row.result) { break }
            guard reading.outcome == "player" else { continue }
            if row.playerAt < 0 { row.playerAt = now.timeIntervalSince(start) }
            requested = true
            row.videoSamples += 1
            var movingEdge = false
            if reading.live { row.labelSamples += 1 }
            if reading.indefinite && reading.width > 0 {
                row.indefiniteSamples += 1
                if reading.currentBroadcast { row.currentSamples += 1 }
                if reading.edge > 0 {
                    if firstEdge == nil { firstEdge = reading.edge }
                    if let previousEdge, reading.edge > previousEdge + 0.25 {
                        row.edgeUpdates += 1
                        movingEdge = true
                    }
                    previousEdge = reading.edge
                    row.edgeAdvance = max(0, reading.edge - (firstEdge ?? reading.edge))
                }
            }
            let sliding = row.edgeUpdates >= 2 && row.edgeAdvance >= 12 && row.edgeAdvance <= 50
            let signalled = reading.live || reading.currentBroadcast || movingEdge
            if !yt && signalled && row.timeToSignal < 0 { row.timeToSignal = row.progress }
            let evidence = row.labelSamples >= 2 ||
                (row.indefiniteSamples >= 10 && (sliding || row.currentSamples >= 10))
            if let confirmed {
                row.liveSeconds = now.timeIntervalSince(confirmed)
                if signalled { row.liveSignals += 1 }
                let increase = max(reading.frames - lastQuality, reading.decoded - lastDecoded,
                                   reading.presented - lastPresented)
                if increase > 0 {
                    row.liveFrameUpdates += 1
                    row.frameIncreases += increase
                }
            }
            lastQuality = reading.frames
            lastDecoded = reading.decoded
            lastPresented = reading.presented
            row.ended = reading.ended
            row.frames = max(row.frames,reading.frames)
            row.decoded = max(row.decoded,reading.decoded)
            row.presented = max(row.presented,reading.presented)
            row.width = max(row.width,reading.width)
            row.duration = reading.duration
            if let previous {
                let delta = now.timeIntervalSince(previous)
                row.maxInterval = max(row.maxInterval,delta)
                if let lastPlayhead {
                    let gain = reading.time - lastPlayhead
                    if gain > 0.025 && gain < delta + 1 && reading.width > 0 {
                        row.progress += gain
                        if confirmed != nil { row.liveProgress += gain }
                        if firstFrame == nil {
                            firstFrame = now
                            row.firstProgressAt = now.timeIntervalSince(start)
                        }
                        lastAdvance = now
                    } else if let lastAdvance {
                        if gain < -0.25 || gain >= delta + 1 { row.jumps += 1 }
                        row.maxStall = max(row.maxStall,now.timeIntervalSince(lastAdvance))
                    }
                }
            }
            previous = now
            lastPlayhead = reading.time
            if let expected, reading.ended {
                let complete = abs(reading.duration - expected) < 2 && row.progress >= expected * 0.88 &&
                    max(row.presented,row.frames,row.decoded) >= 2
                row.result = complete && row.maxInterval < 3 && row.maxStall < 5 ? "complete" : "incomplete"
                break
            }
            if !yt, let firstFrame {
                // Observe the full lead-in, including every warning or ad.
                // Only count playback *after* confirmation as live time.
                if confirmed == nil {
                    row.leadProgress = row.progress
                    if evidence && !reading.ended {
                        confirmed = now
                        row.live = true
                    } else if now.timeIntervalSince(firstFrame) >= 68 {
                        row.result = "unconfirmedLive"
                        break
                    }
                }
                // WebKit may report decoded frames in batches. Keep watching
                // until two updates are observed, without seeking or reloading.
                let sufficient = row.liveSeconds >= 30 && row.liveProgress >= 30 &&
                    row.liveFrameUpdates >= 2 && row.liveSignals >= 2
                if row.liveSeconds >= 76 || sufficient {
                    let moving = !row.ended && row.liveProgress >= 30 && row.maxStall < 5 && row.maxInterval < 4
                    if !moving { row.result = "stalled" }
                    else if row.liveFrameUpdates < 2 { row.result = "unconfirmedFrames" }
                    else if row.liveSignals < 2 { row.result = "unconfirmedLive" }
                    else { row.result = "complete" }
                    break
                }
            }
            row.result = firstFrame == nil ? "noFrames" : "partial"
        }
        return row
    }

    func runLocalTest() async {
        let directory = FileManager.default.urls(for:.documentDirectory,in:.userDomainMask)[0]
            .appendingPathComponent("MochiQA", isDirectory:true)
        let done = directory.appendingPathComponent("result.txt")
        do {
            try FileManager.default.createDirectory(at:directory, withIntermediateDirectories:true)
            let js = String(decoding:try Engine.resource("qa-public.js"), as:UTF8.self)
            for _ in 0..<1200 {
                if ready || filterError || !fatalMessage.isEmpty { break }
                try await Task.sleep(nanoseconds:100_000_000)
            }
            guard let tab = current?.id, ready, installed == total, total > 100000,
                  let prefs = reply?.state.prefs, prefs.ads, prefs.trackers, prefs.paused.isEmpty
            else { throw BrowserError.filters }
            let encoder = JSONEncoder()
            encoder.outputFormatting = [.prettyPrinted,.sortedKeys]
            var rows = [Observation]()
            guard let scope = ProcessInfo.processInfo.environment["MOCHI_MEDIA_SCOPE"],
                  ["both","youtube","twitch","local"].contains(scope) else { throw BrowserError.badState }
            if scope == "local" {
                try await checkLocalVideo(js,tab,done)
                return
            }
            var tasks = [[(String,Double?)]]()
            if scope != "twitch" { tasks.append(clips.map { ($0.0, Optional($0.1)) }) }
            if scope != "youtube" { tasks.append(channels.map { ($0, nil) }) }
            let count = tasks.reduce(0) { $0 + $1.count }
            for group in tasks {
                for (key,duration) in group {
                    let row = await measurePublicVideo(key, expected:duration, tab:tab, js:js)
                    rows.append(row)
                    try encoder.encode(rows).write(to:directory.appendingPathComponent("public-media.json"),options:.atomic)
                    if gates.contains(row.result) { break }
                }
            }
            let verified = rows.filter { $0.result == "complete" }.count
            let outcome = verified == count ? "PASS" : "INCOMPLETE"
            try "\(outcome) \(verified)/\(count) verified\n".write(to:done,atomically:true,encoding:.utf8)
        } catch {
            try? "FAIL unable to prepare the public playback test\n".write(to:done,atomically:true,encoding:.utf8)
        }
    }
}
#endif
