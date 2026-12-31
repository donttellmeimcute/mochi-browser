import XCTest

final class ReleaseTests: XCTestCase {
    // The app under test is the exact, ad-hoc-signed simulator archive, without
    // a test-only launch argument or custom web permissions.
    @MainActor
    func testInterface() {
        continueAfterFailure = false
        let app = XCUIApplication()
        app.launch()
        #if MOCHI_LAUNCH_CONTROL
        let input = app.textFields["control-field"]
        XCTAssertTrue(input.waitForExistence(timeout:45))
        input.tap()
        input.typeText("Mochi")
        XCTAssertEqual(input.value as? String, "Mochi")
        print("PASS iOS launch control: native text field")
        #else
        XCTAssertTrue(app.textFields["start-search"].waitForExistence(timeout:45))
        XCTAssertTrue(app.buttons["rules-ready"].waitForExistence(timeout:120))
        let input = app.textFields["start-search"]
        input.tap()
        input.typeText("http://127.0.0.1:18756/home")
        app.buttons["Ir"].firstMatch.tap()
        XCTAssertTrue(app.webViews.firstMatch.waitForExistence(timeout:30))
        XCTAssertTrue(app.webViews.staticTexts["Filtro activo"].firstMatch.waitForExistence(timeout:30))
        let graphics = app.webViews.links["Comprobar Canvas"].firstMatch
        XCTAssertTrue(graphics.waitForExistence(timeout:10))
        graphics.tap()
        XCTAssertTrue(app.webViews.staticTexts["Canvas separado por origen"].firstMatch.waitForExistence(timeout:30))
        print("PASS Canvas: stable reads, crop, reload and distinct local origins")
        app.buttons["Protección"].firstMatch.tap()
        XCTAssertTrue(app.switches.firstMatch.waitForExistence(timeout:10))
        print("PASS delivered iPhone app: home, controls, WebKit, script and pixel filter")
        #endif
        app.terminate()
    }

    @MainActor
    func testLaunch() {
        let app = XCUIApplication()
        let settings = XCTMeasureOptions()
        settings.iterationCount = 5
        measure(metrics:[XCTApplicationLaunchMetric(waitUntilResponsive:true)],options:settings) {
            app.launch()
        }
    }
}
