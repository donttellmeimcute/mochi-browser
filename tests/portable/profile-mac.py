"""Instrument a disposable checkout of the Mac project, outside the app bundle."""
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[2]
folder = Path(sys.argv[1]).resolve()
assert folder.is_relative_to(root / "build")


def replace(src, old, new):
    if src.count(old) != 1:
        raise ValueError(f"One insertion point expected for {old!r}")
    return src.replace(old, new)


source = folder / "Sources/MochiApp.swift"
browser = folder / "Sources/Browser.swift"
ui = source.read_text()
model = browser.read_text()
ui = replace(ui, "@main\nstruct MochiApp: App", "struct MochiApp: App")
ui = replace(ui, "override func draw(_ dirtyRect: NSRect) {",
             'override func draw(_ dirtyRect: NSRect) {\n        defer { LaunchTrace.mark("draw") }')
ui += """
// Only this diagnostic target uses this entry point. The regular GUI and
// an NSHostingController variant display the same browser and six shortcuts.
@MainActor
enum LaunchTrace {
    static let settings = ProcessInfo.processInfo.environment
    static let mode = settings["MOCHI_COMPARE"]!
    static let start = Double(settings["MOCHI_BEGIN"]!)!
    static var seen = Set<String>()
    static func mark(_ name: String) {
        let stamp = ProcessInfo.processInfo.systemUptime
        guard seen.insert(name).inserted else { return }
        let ms = ((stamp - start) * 10000).rounded() / 10
        FileHandle.standardOutput.write(Data("TRACE \\(name) \\(ms)\\n".utf8))
    }
}

@MainActor
final class HostedLaunch: NSObject, NSApplicationDelegate {
    var window: NSWindow?
    func applicationDidFinishLaunching(_ notification: Notification) {
        let browser = Browser()
        let surface = NSHostingController(rootView:MainView(browser:browser))
        let w = NSWindow(contentViewController:surface)
        w.setContentSize(NSSize(width:1140,height:760))
        w.title = "Mochi"
        w.center()
        window = w
        w.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps:true)
    }
}

@main
struct ProfileEntry {
    @MainActor static func main() {
        LaunchTrace.mark("main")
        if LaunchTrace.mode == "hosted" {
            let app = NSApplication.shared
            let delegate = HostedLaunch()
            app.setActivationPolicy(.regular)
            app.delegate = delegate
            withExtendedLifetime(delegate) { app.run() }
        } else {
            MochiApp.main()
        }
    }
}
"""
model = replace(model, "super.init()", 'super.init()\n        LaunchTrace.mark("browser")')
model = replace(model, 'reply = first', 'reply = first\n            LaunchTrace.mark("engine")')
model = replace(model, 'func prepareIfNeeded() {', '''func prepareIfNeeded() {
        LaunchTrace.mark("appear")''')
model = replace(model, "private func scheduleRules() {", """private func afterWindow(_ attempt: Int = 0) {
        if NSApp.windows.contains(where: { $0.isVisible && $0.frame.width >= 700 }) || attempt >= 60 {
            scheduleRules()
            return
        }
        DispatchQueue.main.asyncAfter(deadline:.now()+0.016) { [weak self] in
            self?.afterWindow(attempt+1)
        }
    }

    private func scheduleRules() {""")
model = replace(model, "#else\n        scheduleRules()\n        #endif",
                '#else\n        if LaunchTrace.mode == "baseline" { scheduleRules() } else { afterWindow() }\n        #endif')
model = replace(model, 'self.compileRules(prefs)', 'LaunchTrace.mark("rules")\n            self.compileRules(prefs)')
model = replace(model, 'func accept(_ filter: WKContentRuleList?) {',
                'LaunchTrace.mark("store")\n        func accept(_ filter: WKContentRuleList?) {')
model = replace(model, 'ready = true', 'ready = true\n            LaunchTrace.mark("ready")')
source.write_text(ui)
browser.write_text(model)

runner = (root / 'tests/portable/mac_startup.swift').read_text()
runner = runner.split("var times: [Double]")[0]
runner = replace(runner, "func run(_ index: Int)", "func run(_ index: Int, _ mode: String)")
runner = replace(runner, "    let start = system.systemUptime", """    let pipe = Pipe()
    program.standardOutput = pipe
    var env = system.environment
    env["MOCHI_COMPARE"] = mode
    let start = system.systemUptime
    env["MOCHI_BEGIN"] = String(start)
    program.environment = env""")
runner = replace(runner, "        program.waitUntilExit()", """        program.waitUntilExit()
        let bytes = pipe.fileHandleForReading.readDataToEndOfFile()
        let lines = String(decoding:bytes, as:UTF8.self).split(separator:"\\n").filter { $0.hasPrefix("TRACE ") }
        print("Measure",mode,index,lines.joined(separator:" "))""")
runner = replace(runner, "6.0 : 0.75", "3.0 : 1.25")
runner += """
let modes = ["baseline", "deferred", "hosted"]
var times: [String:[Double]] = [:]
for iteration in 0...9 {
    for i in 0..<3 {
        let mode = modes[(i + iteration) % 3]
        let elapsed = try run(iteration,mode)
        print("Window",mode,iteration,elapsed)
        if iteration > 0 { times[mode,default:[]].append(elapsed) }
    }
}
for mode in modes { print("Median",mode,times[mode]!.sorted()[4]) }
try JSONSerialization.data(withJSONObject:times,options:[.sortedKeys]).write(to:report)
"""
(folder / 'measure.swift').write_text(runner)
