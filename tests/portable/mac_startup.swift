import AppKit
import Foundation
import CoreGraphics

// Run on a disposable macOS runner, before installing or starting the debug build.
// Measure the release binary from the ZIP. A visible window is not proof of filter readiness.
let target = URL(fileURLWithPath:CommandLine.arguments[1])
let report = URL(fileURLWithPath:CommandLine.arguments[2])
let system = ProcessInfo.processInfo
guard system.environment["GITHUB_ACTIONS"] == "true", target.lastPathComponent == "Mochi" else {
    fatalError("Use a disposable macOS runner.")
}

func windowVisible(_ pid: Int32) -> Bool {
    let opts: CGWindowListOption = [.optionOnScreenOnly,.excludeDesktopElements]
    guard let windows = CGWindowListCopyWindowInfo(opts,kCGNullWindowID) as? [[String:Any]] else { return false }
    return windows.contains { entry in
        guard let owner = entry[kCGWindowOwnerPID as String] as? NSNumber,
              owner.int32Value == pid,
              let dimensions = entry[kCGWindowBounds as String] as? [String:Any],
              let width = dimensions["Width"] as? NSNumber, let height = dimensions["Height"] as? NSNumber
        else { return false }
        return width.intValue >= 700 && height.intValue >= 520
    }
}

func run(_ index: Int) throws -> Double {
    let program = Process()
    program.executableURL = target
    let start = system.systemUptime
    try program.run()
    let child = program.processIdentifier
    defer {
        if program.isRunning { program.terminate() }
        program.waitUntilExit()
    }
    while program.isRunning && system.systemUptime - start < 30 {
        if windowVisible(child) {
            let elapsed = ((system.systemUptime - start)*10000).rounded()/10
            // Give WebKit time to create the first local cache between process launches.
            Thread.sleep(forTimeInterval: index == 0 ? 6.0 : 0.75)
            guard program.isRunning else { fatalError("Mochi terminated unexpectedly") }
            return elapsed
        }
        Thread.sleep(forTimeInterval: 0.007)
    }
    fatalError("Mochi did not show its main window")
}

var times: [Double] = []
for i in 0..<8 { times.append(try run(i)) }
let median = times.dropFirst().sorted()[3]
let object: [String:Any] = ["first_window_ms":times[0], "restart_windows_ms":Array(times.dropFirst()),
                            "median_restart_ms":median]
let json = try JSONSerialization.data(withJSONObject:object,options:[.sortedKeys])
print("Mac startup", String(decoding:json,as:UTF8.self))
try json.write(to:report,options:.atomic)
