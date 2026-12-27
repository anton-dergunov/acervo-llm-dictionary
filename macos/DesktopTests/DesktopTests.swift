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

    // MARK: - Newer versions

    private func listed(_ tag: String, draft: Bool = false, asset: String = "Acervo.zip") -> String {
        """
        {"tag_name": "\(tag)", "html_url": "https://github.com/x/\(tag)", "body": "- **New**: a thing", \
        "draft": \(draft), "prerelease": true, "assets": [{"name": "\(asset)"}]}
        """
    }

    private func newest(_ releases: String...) throws -> DesktopRelease? {
        try DesktopRelease.newest(in: Data("[\(releases.joined(separator: ","))]".utf8))
    }

    func testTheNewestDesktopVersionIsFoundAmongEverythingElsePublished() throws {
        let found = try XCTUnwrap(newest(
            listed("vocabularies-2027.01.1"), listed("desktop-0.2.0-202701010000"),
            listed("desktop-0.10.0-202702010000"), listed("desktop-0.1.0-202612270005"),
            listed("desktop-0.11.0-202703010000", draft: true),
            listed("desktop-0.12.0-202704010000", asset: "SHA256SUMS")
        ))
        XCTAssertEqual(found.version, "0.10.0")
        XCTAssertEqual(found.build, "202702010000")
        XCTAssertEqual(found.page.absoluteString, "https://github.com/x/desktop-0.10.0-202702010000")
        XCTAssertNil(try newest(listed("vocabularies-2027.01.1")))
    }

    private func updates(build: String, answers status: Int = 200, _ body: String) -> Updates {
        Answering.answer = (status, Data(body.utf8))
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [Answering.self]
        let name = "updates-\(UUID().uuidString)"
        addTeardownBlock { UserDefaults().removePersistentDomain(forName: name) }
        return Updates(build: build, list: URL(string: "https://releases.example.com")!,
                       defaults: UserDefaults(suiteName: name)!, session: URLSession(configuration: configuration))
    }

    func testOnlyANewerBuildIsAnUpdateAndARefusalIsNotUpToDate() async {
        let list = "[\(listed("desktop-0.2.0-202701010000"))]"
        guard case .newer(let release) = await updates(build: "202612270005", list).check() else { return XCTFail() }
        XCTAssertEqual(release.version, "0.2.0")
        let same = await updates(build: "202701010000", list).check()
        XCTAssertEqual(same, .current)
        for (status, body) in [(403, list), (200, "<html>")] {
            guard case .unknown = await updates(build: "1", answers: status, body).check() else { return XCTFail() }
        }
    }

    func testAVersionIsOfferedOnceADayUntilItIsSkipped() async throws {
        let updates = updates(build: "1", "[\(listed("desktop-0.2.0-202701010000"))]")
        let release = try XCTUnwrap(newest(listed("desktop-0.2.0-202701010000")))
        let offered = expectation(description: "offered")
        updates.watch { XCTAssertEqual($0, release); offered.fulfill() }
        await fulfillment(of: [offered], timeout: 5)
        XCTAssertFalse(updates.isWorthOffering(release), "opened again the same day")
        XCTAssertTrue(updates.isWorthOffering(release, now: Date().addingTimeInterval(24 * 3600)))
        let later = try XCTUnwrap(newest(listed("desktop-0.3.0-202702010000")))
        XCTAssertTrue(updates.isWorthOffering(later))
        updates.skip(release)
        XCTAssertFalse(updates.isWorthOffering(release, now: .distantFuture))
        XCTAssertTrue(updates.isWorthOffering(later))
    }

    func testTheNotesAreReadAsMarkdown() {
        XCTAssertEqual(releaseNotes("- **New**: a [page](https://x.org)\r\n- Two").string, "- New: a page\n- Two")
    }

    func testTheQuestionSaysWhatStopsAndWhatContinues() {
        XCTAssertEqual(UnfinishedWork.question(1).title, "Acervo is still making something")
        XCTAssertEqual(UnfinishedWork.question(3).title, "Acervo is still making 3 things")
        XCTAssertTrue(UnfinishedWork.question(1).detail.contains("Settings ▸ Activity"))
    }
}

/// Answers every request with one prepared answer.
private final class Answering: URLProtocol {
    nonisolated(unsafe) static var answer = (200, Data())
    override class func canInit(with request: URLRequest) -> Bool { true }
    override class func canonicalRequest(for request: URLRequest) -> URLRequest { request }
    override func stopLoading() {}
    override func startLoading() {
        let (status, body) = Self.answer
        client?.urlProtocol(self, didReceive: HTTPURLResponse(
            url: request.url!, statusCode: status, httpVersion: nil, headerFields: nil)!, cacheStoragePolicy: .notAllowed)
        client?.urlProtocol(self, didLoad: body)
        client?.urlProtocolDidFinishLoading(self)
    }
}
