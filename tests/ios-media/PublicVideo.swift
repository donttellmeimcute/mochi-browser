#if DEBUG && targetEnvironment(simulator)
import Foundation
import WebKit

// Only the opt-in simulator test copies this file into an isolated Xcode project.
private struct Reading: Decodable {
    let outcome: String
    let time, duration: Double
    let width, frames: Int
    let ended, live: Bool
}

private struct Observation: Encodable {
    let service, key: String
    let tab: UInt64
    var result = "navigation"
    var samples = 0
    var videoSamples = 0
    var progress = 0.0
    var maxStall = 0.0
    var maxInterval = 0.0
    var duration = 0.0
    var frames = 0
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
    private func measurePublicVideo(_ key: String, expected: Double?, tab: UInt64, js: String) async -> Observation {
        let yt = expected != nil
        let service = yt ? "youtube" : "twitch"
        let target = yt ? "https://www.youtube.com/watch?v=" + key : "https://www.twitch.tv/" + key
        var row = Observation(service:service, key:key, tab:tab)
        send("go",target)
        let start = Date()
        var requested = false
        var lastPlayhead: Double?
        var previous: Date?
        var firstFrame: Date?
        var lastAdvance: Date?
        while Date().timeIntervalSince(start) < (expected ?? 30) + 65 {
            try? await Task.sleep(nanoseconds:yt ? 390_000_000 : 880_000_000)
            guard current?.id == tab, ready, !filterError else { row.result = "sessionChanged"; break }
            if let origin = firstFrame, Date().timeIntervalSince(origin) > (expected ?? 30) + 25 { break }
            if firstFrame == nil && Date().timeIntervalSince(start) > 42 { break }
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
            requested = true
            row.videoSamples += 1
            row.live = row.live || reading.live
            row.ended = reading.ended
            row.frames = max(row.frames,reading.frames)
            row.width = max(row.width,reading.width)
            row.duration = reading.duration
            if let previous {
                let delta = now.timeIntervalSince(previous)
                row.maxInterval = max(row.maxInterval,delta)
                if let lastPlayhead {
                    let gain = reading.time - lastPlayhead
                    if gain > 0.025 && gain < delta + 1 && reading.width > 0 {
                        row.progress += gain
                        if firstFrame == nil { firstFrame = now }
                        lastAdvance = now
                    } else if let lastAdvance {
                        row.maxStall = max(row.maxStall,now.timeIntervalSince(lastAdvance))
                    }
                }
            }
            previous = now
            lastPlayhead = reading.time
            if let expected, reading.ended {
                let complete = abs(reading.duration - expected) < 2 && row.progress >= expected * 0.88
                row.result = complete && row.maxInterval < 3 && row.maxStall < 5 ? "complete" : "incomplete"
                break
            }
            if !yt, let firstFrame, now.timeIntervalSince(firstFrame) >= 30 {
                row.result = row.progress >= 25 && row.maxStall < 5 && row.maxInterval < 4 ? (row.live ? "complete" : "unconfirmedLive") : "stalled"
                break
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
            let tasks: [[(String,Double?)]] = [clips.map { ($0.0,Optional($0.1)) }, channels.map { ($0,nil) }]
            for group in tasks {
                for (key,duration) in group {
                    let row = await measurePublicVideo(key, expected:duration, tab:tab, js:js)
                    rows.append(row)
                    try encoder.encode(rows).write(to:directory.appendingPathComponent("public-media.json"),options:.atomic)
                    if gates.contains(row.result) { break }
                }
            }
            let verified = rows.filter { $0.result == "complete" }.count
            let outcome = verified == clips.count + channels.count ? "PASS" : "INCOMPLETE"
            try "\(outcome) \(verified)/15 verified\n".write(to:done,atomically:true,encoding:.utf8)
        } catch {
            try? "FAIL unable to prepare the public playback test\n".write(to:done,atomically:true,encoding:.utf8)
        }
    }
}
#endif
