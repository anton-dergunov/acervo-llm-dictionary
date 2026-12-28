import Foundation

/// What the interface needs to be signed in, as the server minted it for this opening.
struct ServerSession: Codable, Equatable {
    var baseUrl: String
    var email: String
    var token: String
    var userId: String
}

/// The one line the server says about being started (`src/acervo/standalone.py`).
enum ServerAnswer: Equatable {
    case ready(url: URL, session: ServerSession)
    case refused(code: String, message: String)
    /// It ended, or said something else, before answering.
    case silent

    init(line: Data) {
        struct Ready: Decodable { let url: URL; let session: ServerSession }
        struct Refused: Decodable { let code: String; let message: String }
        struct Said: Decodable { let ready: Ready?; let refused: Refused? }
        guard let said = try? JSONDecoder().decode(Said.self, from: line) else { self = .silent; return }
        if let ready = said.ready {
            self = .ready(url: ready.url, session: ready.session)
        } else if let refused = said.refused {
            self = .refused(code: refused.code, message: refused.message)
        } else {
            self = .silent
        }
    }
}

/// How to start the server the application carries, and where it may write.
struct ServerLaunch {
    let executable: URL
    let arguments: [String]
    let environment: [String: String]
    /// What the server prints. The logs worth reading are beside the database; this is for a start so
    /// broken that it never opened them.
    let output: URL

    /// - Parameters:
    ///   - carried: `Contents/Resources/server`: the interpreter, and the tree its code expects.
    ///   - data: The one folder everything is written to. Nothing in the application itself may
    ///     change, or its signature stops matching and macOS refuses to open it.
    init(carried: URL, data: URL, version: String, build: String) {
        let app = carried.appendingPathComponent("app")
        let python = carried.appendingPathComponent("python")
        let server = data.appendingPathComponent("server")
        executable = python.appendingPathComponent("bin/python3.12")
        arguments = ["-m", "acervo.standalone"]
        output = data.appendingPathComponent("server-output.log")
        environment = [
            // Nothing of this Mac's own: a developer's Python, or macOS's `git` stand-in that offers
            // to install Xcode's tools, must not be found.
            "PATH": python.appendingPathComponent("bin").path,
            "HOME": NSHomeDirectory(),
            "TMPDIR": NSTemporaryDirectory(),
            "LANG": "en_US.UTF-8",
            "PYTHONPATH": app.appendingPathComponent("src").path,
            "PYTHONNOUSERSITE": "1",
            // Without it `-m` looks for modules in whatever folder the application was started from.
            "PYTHONSAFEPATH": "1",
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONUNBUFFERED": "1",
            "HF_HOME": app.appendingPathComponent("huggingface").path,
            "HF_HUB_OFFLINE": "1",
            // The map's layout is compiled the first time it is needed, and kept beside the library otherwise.
            "NUMBA_CACHE_DIR": server.appendingPathComponent("compiled").path,
            "ACERVO_APP_VERSION": version,
            "ACERVO_APP_BUILD": build,
            "ACERVO_WEB_PATH": app.appendingPathComponent("web").path,
            "ACERVO_PROMPTS_PATH": app.appendingPathComponent("prompts").path,
            "ACERVO_STROKES_PATH": app.appendingPathComponent("strokes").path,
            "ACERVO_ACCENTS_PATH": app.appendingPathComponent("accents").path,
            "ACERVO_LOOP_BEDS_PATH": app.appendingPathComponent("loop-beds").path,
            "ACERVO_DB_PATH": server.appendingPathComponent("acervo.db").path,
            "ACERVO_CALL_LOG_PATH": server.appendingPathComponent("model-calls.log").path,
            "ACERVO_JOB_LOG_PATH": server.appendingPathComponent("jobs.log").path,
            "ACERVO_ACTIVITY_LOG_PATH": server.appendingPathComponent("activity.log").path,
            "ACERVO_MEDIA_PATH": data.appendingPathComponent("media").path,
            "ACERVO_SNAPSHOTS_PATH": data.appendingPathComponent("snapshots").path,
            "ACERVO_DICTIONARIES_PATH": data.appendingPathComponent("dictionaries").path,
            "ACERVO_DOWNLOADS_PATH": data.appendingPathComponent("downloads").path,
        ]
    }

    init(executable: URL, arguments: [String], environment: [String: String], output: URL) {
        self.executable = executable
        self.arguments = arguments
        self.environment = environment
        self.output = output
    }
}

/// The running server. It lives as long as this object holds the other end of its standard input,
/// which the system closes however the application ends.
@MainActor
final class ServerProcess {
    private let process = Process()
    private let lifeline = Pipe()
    private(set) var session: ServerSession?

    /// - Parameters:
    ///   - answered: The server's one answer, or `.silent` when it ended without one.
    ///   - ended: It ended by itself after saying it was ready.
    init(
        _ launch: ServerLaunch,
        answered: @escaping @MainActor (ServerAnswer) -> Void,
        ended: @escaping @MainActor () -> Void
    ) throws {
        let answer = Pipe()
        let log = try Self.freshLog(launch.output)
        process.executableURL = launch.executable
        process.arguments = launch.arguments
        process.environment = launch.environment
        process.currentDirectoryURL = launch.output.deletingLastPathComponent()
        process.standardInput = lifeline
        process.standardOutput = answer
        process.standardError = log
        process.terminationHandler = { [weak self] _ in
            Task { @MainActor in
                guard let self, self.session != nil else { return }
                self.session = nil
                ended()
            }
        }
        try process.run()

        let reading = answer.fileHandleForReading
        DispatchQueue.global(qos: .userInitiated).async {
            var line = Data()
            while !line.contains(0x0A) {
                let more = reading.availableData
                if more.isEmpty { break }
                line.append(more)
            }
            let said = ServerAnswer(line: line)
            Task { @MainActor [weak self] in
                if case .ready(_, let session) = said { self?.session = session }
                answered(said)
            }
        }
    }

    /// Let go of the server. It finishes what it is answering, for two seconds at most, and stops.
    func stop() {
        session = nil
        try? lifeline.fileHandleForWriting.close()
    }

    /// This opening's output, with the one before kept: the failure worth reading is often the last
    /// thing said before Acervo was opened again.
    private static func freshLog(_ url: URL) throws -> FileHandle {
        let files = FileManager.default
        try files.createDirectory(at: url.deletingLastPathComponent(), withIntermediateDirectories: true)
        let previous = url.deletingPathExtension().appendingPathExtension("previous.log")
        try? files.removeItem(at: previous)
        try? files.moveItem(at: url, to: previous)
        files.createFile(atPath: url.path, contents: nil)
        return try FileHandle(forWritingTo: url)
    }
}

/// What the server is still making, asked before quitting.
enum UnfinishedWork {
    static func count(_ session: ServerSession) async -> Int {
        struct Answer: Decodable {
            struct Jobs: Decodable { let jobs: [Job] }
            struct Job: Decodable {}
            let data: Jobs
        }
        guard let url = URL(string: session.baseUrl + "/api/acervo/v1/jobs?open=true") else { return 0 }
        var request = URLRequest(url: url, timeoutInterval: 2)
        request.setValue("Bearer \(session.token)", forHTTPHeaderField: "Authorization")
        // A server that does not answer has nothing left to lose by quitting.
        guard let (body, _) = try? await URLSession.shared.data(for: request),
              let answer = try? JSONDecoder().decode(Answer.self, from: body) else { return 0 }
        return answer.data.jobs.count
    }

    static func question(_ count: Int) -> (title: String, detail: String) {
        (
            count == 1 ? "Acervo is still making something" : "Acervo is still making \(count) things",
            "If you quit now, what is being made stops, and you can start it again in Settings ▸ Activity. "
                + "Anything still waiting its turn continues the next time you open Acervo."
        )
    }
}
