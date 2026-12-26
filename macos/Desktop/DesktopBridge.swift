import AppKit
import WebKit

/// What Settings ▸ General shows of an application that carries its own server. Naming the folder is
/// what tells the interface there is no account and no server to choose.
struct DesktopState: Encodable, Equatable {
    let version: String
    let dataFolder: String
}

/// The interface's one way into Acervo Desktop. The session is the server's, minted for this opening
/// and held in memory only: there is nothing to sign in to and nothing to forget.
@MainActor
final class DesktopBridge: NSObject, WKScriptMessageHandlerWithReply {
    var session: ServerSession?
    private let state: DesktopState
    private let showData: () -> Void

    init(state: DesktopState, showData: @escaping () -> Void) {
        self.state = state
        self.showData = showData
    }

    func userContentController(
        _ userContentController: WKUserContentController,
        didReceive message: WKScriptMessage,
        replyHandler: @escaping @MainActor @Sendable (Any?, String?) -> Void
    ) {
        let envelope = message.body as? [String: Any]
        do {
            replyHandler(["data": try answer(envelope?["method"] as? String, envelope?["payload"])], nil)
        } catch {
            replyHandler(["error": error.localizedDescription], nil)
        }
    }

    func answer(_ method: String?, _ payload: Any?) throws -> Any {
        switch method {
        case "loadSession":
            return try session.map(object) ?? NSNull()
        case "saveSession":
            // A token the server renewed, so a window left open for a month stays signed in.
            struct Request: Decodable { let session: ServerSession }
            guard let payload, JSONSerialization.isValidJSONObject(payload) else { throw Unanswerable() }
            session = try JSONDecoder().decode(
                Request.self, from: JSONSerialization.data(withJSONObject: payload)
            ).session
            return NSNull()
        case "hostSettings":
            return try object(state)
        case "showDataFolder":
            showData()
            return NSNull()
        default:
            throw Unanswerable()
        }
    }

    private func object(_ value: some Encodable) throws -> Any {
        try JSONSerialization.jsonObject(with: JSONEncoder().encode(value))
    }

    private struct Unanswerable: LocalizedError {
        var errorDescription: String? { "Acervo Desktop has nothing to answer that with." }
    }
}
