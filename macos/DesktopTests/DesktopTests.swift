import WebKit
import XCTest

/// Acervo Desktop's own half, against a shell script standing in for the server it carries. The real
/// one is tested in `tests/unit/server/test_standalone.py`, and the two together by
/// `scripts/check_desktop.py` on the built application.
@MainActor
final class DesktopTests: XCTestCase {
    private var folder: URL!

    override func setUp() async throws {
        folder = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
    }

    override func tearDown() async throws { try? FileManager.default.removeItem(at: folder) }

    private let ready = #"{"ready": {"url": "http://127.0.0.1:27704", "session": {"baseUrl": "http://127.0.0.1:27704", "email": "owner@acervo.example.com", "token": "t", "userId": "u"}}}"#

    private func script(_ text: String) -> ServerLaunch {
        ServerLaunch(
            executable: URL(fileURLWithPath: "/bin/sh"), arguments: ["-c", text], environment: [:],
            output: folder.appendingPathComponent("server-output.log")
        )
    }

    /// Starts it and waits for its answer.
    private func start(_ text: String, ended: @escaping @MainActor () -> Void = {}) async throws -> (ServerProcess, ServerAnswer) {
        let answered = expectation(description: "answered")
        var said: ServerAnswer?
        let server = try ServerProcess(script(text), answered: { said = $0; answered.fulfill() }, ended: ended)
        await fulfillment(of: [answered], timeout: 5)
        return (server, try XCTUnwrap(said))
    }

    func testAReadyServerHandsOverItsAddressAndSession() async throws {
        let (server, answer) = try await start("echo '\(ready)'; cat")
        guard case .ready(let url, let session) = answer else { return XCTFail("\(answer)") }
        XCTAssertEqual(url.absoluteString, "http://127.0.0.1:27704")
        XCTAssertEqual(session, server.session)
        server.stop()
    }

    func testLettingGoEndsTheServerAndIsNotACrash() async throws {
        let mark = folder.appendingPathComponent("ended")
        let (server, _) = try await start("echo '\(ready)'; cat; touch '\(mark.path)'") { XCTFail("not a crash") }
        server.stop()
        for _ in 0..<50 where !FileManager.default.fileExists(atPath: mark.path) {
            try await Task.sleep(for: .milliseconds(100))
        }
        XCTAssertTrue(FileManager.default.fileExists(atPath: mark.path), "the server outlived the application")
    }

    func testARefusalCarriesItsSentence() async throws {
        let (_, answer) = try await start(#"echo '{"refused": {"code": "other_version", "message": "Saved by another version."}}'; exit 1"#)
        XCTAssertEqual(answer, .refused(code: "other_version", message: "Saved by another version."))
    }

    func testAServerThatDiesWithoutAWordIsSilent() async throws {
        let (_, answer) = try await start("echo 'the reason' >&2; exit 3")
        XCTAssertEqual(answer, .silent)
        let output = folder.appendingPathComponent("server-output.log")
        XCTAssertEqual(try String(contentsOf: output, encoding: .utf8), "the reason\n")
        _ = try await start("exit 0")
        let previous = folder.appendingPathComponent("server-output.previous.log")
        XCTAssertEqual(try String(contentsOf: previous, encoding: .utf8), "the reason\n")
    }

    func testAServerThatEndsByItselfIsReported() async throws {
        let ended = expectation(description: "ended")
        let (server, _) = try await start("echo '\(ready)'; sleep 0.3") { ended.fulfill() }
        await fulfillment(of: [ended], timeout: 5)
        XCTAssertNil(server.session)
    }

    /// Changing a signed application breaks it, and a program found on this Mac is not one it carries.
    func testTheServerWritesOnlyToTheDataFolderAndFindsOnlyWhatIsCarried() {
        let carried = URL(fileURLWithPath: "/Applications/Acervo Desktop.app/Contents/Resources/server")
        let launch = ServerLaunch(carried: carried, data: folder, version: "1.2.3", build: "4")
        for name in ["DB", "MEDIA", "SNAPSHOTS", "DICTIONARIES", "DOWNLOADS", "CALL_LOG", "JOB_LOG", "ACTIVITY_LOG"] {
            XCTAssertTrue(launch.environment["ACERVO_\(name)_PATH"]?.hasPrefix(folder.path) == true, name)
        }
        XCTAssertEqual(launch.environment["PATH"], carried.appendingPathComponent("python/bin").path)
        XCTAssertEqual(launch.environment["PYTHONDONTWRITEBYTECODE"], "1")
        XCTAssertEqual(launch.environment["PYTHONSAFEPATH"], "1")
        XCTAssertTrue(launch.output.path.hasPrefix(folder.path))
    }

    func testTheBridgeSignsInWithoutAskingAndNamesTheFolder() throws {
        var shown = 0
        let bridge = DesktopBridge(
            state: DesktopState(version: "1 (2)", dataFolder: "~/Library/Application Support/Acervo Desktop"),
            showData: { shown += 1 }
        )
        XCTAssertTrue(try bridge.answer("loadSession", nil) is NSNull)
        let session = ["baseUrl": "http://127.0.0.1:27704", "email": "e", "token": "renewed", "userId": "u"]
        _ = try bridge.answer("saveSession", ["session": session])
        XCTAssertEqual(try bridge.answer("loadSession", nil) as? [String: String], session)
        let settings = try XCTUnwrap(bridge.answer("hostSettings", nil) as? [String: String])
        XCTAssertEqual(settings["dataFolder"], "~/Library/Application Support/Acervo Desktop")
        _ = try bridge.answer("showDataFolder", nil)
        XCTAssertEqual(shown, 1)
        XCTAssertThrowsError(try bridge.answer("checkForUpdates", nil))
    }

    func testTheQuestionSaysWhatStopsAndWhatContinues() {
        XCTAssertEqual(UnfinishedWork.question(1).title, "Acervo is still making something")
        XCTAssertEqual(UnfinishedWork.question(3).title, "Acervo is still making 3 things")
        XCTAssertTrue(UnfinishedWork.question(1).detail.contains("Settings ▸ Activity"))
    }
}
