import AppKit
import WebKit

/// The window Acervo's interface is shown in, and what a web view leaves to its application: saving
/// and choosing files, opening links in the browser, saying why a page did not load, and carrying the
/// menus' commands to the interface. Both Mac apps use it; each decides for itself what to load.
@MainActor
final class WebWindow: NSObject, WKNavigationDelegate, WKUIDelegate, WKDownloadDelegate {
    let window: NSWindow
    let webView: AcervoWebView
    /// How this application comes forward: one of them lives in the menu bar, the other does not.
    private let bringForward: (NSWindow) -> Void
    /// Where each in-flight download is going, so the finished file can be revealed rather than lost.
    private var downloadDestinations: [ObjectIdentifier: URL] = [:]

    init(
        title: String,
        frameName: String,
        bridge: WKScriptMessageHandlerWithReply,
        schemeHandler: (WKURLSchemeHandler, String)? = nil,
        background: NSColor? = nil,
        bringForward: @escaping (NSWindow) -> Void
    ) {
        self.bringForward = bringForward
        let configuration = WKWebViewConfiguration()
        configuration.defaultWebpagePreferences.allowsContentJavaScript = true
        configuration.userContentController.addScriptMessageHandler(bridge, contentWorld: .page, name: "acervo")
        configuration.userContentController.addUserScript(WKUserScript(
            source: startupDiagnostics,
            injectionTime: .atDocumentStart,
            forMainFrameOnly: true
        ))
        if let (handler, scheme) = schemeHandler {
            configuration.setURLSchemeHandler(handler, forURLScheme: scheme)
        }
        webView = AcervoWebView(frame: .zero, configuration: configuration)
        window = NSWindow(
            contentRect: NSRect(x: 0, y: 0, width: 960, height: 680),
            styleMask: [.titled, .closable, .miniaturizable, .resizable],
            backing: .buffered,
            defer: false
        )
        super.init()
        webView.navigationDelegate = self
        // Without this the file input for importing a bundle opens no panel at all, silently.
        webView.uiDelegate = self
        window.title = title
        window.minSize = NSSize(width: 560, height: 420)
        window.contentView = webView
        window.isReleasedWhenClosed = false
        if let background {
            // WebKit paints white until a page has drawn, which flashes between two pages of another
            // colour. It has no public way to be told not to.
            window.backgroundColor = background
            webView.setValue(false, forKey: "drawsBackground")
        }
        window.setFrameAutosaveName(frameName)
        window.center()
    }

    func show() { bringForward(window) }

    func webView(
        _ webView: WKWebView,
        decidePolicyFor navigationAction: WKNavigationAction,
        decisionHandler: @escaping @MainActor @Sendable (WKNavigationActionPolicy) -> Void
    ) {
        // Exporting hands the page a blob to save. Allowing it instead of downloading it drops the
        // file on the floor with no error anywhere.
        if navigationAction.shouldPerformDownload {
            decisionHandler(.download)
        } else if navigationAction.navigationType == .linkActivated,
           let url = navigationAction.request.url,
           ["http", "https"].contains(url.scheme?.lowercased() ?? "") {
            NSWorkspace.shared.open(url)
            decisionHandler(.cancel)
        } else { decisionHandler(.allow) }
    }

    // MARK: - Saving and choosing files

    func webView(_ webView: WKWebView, navigationAction: WKNavigationAction, didBecome download: WKDownload) {
        download.delegate = self
    }

    func webView(_ webView: WKWebView, navigationResponse: WKNavigationResponse, didBecome download: WKDownload) {
        download.delegate = self
    }

    func download(
        _ download: WKDownload,
        decideDestinationUsing response: URLResponse,
        suggestedFilename: String,
        completionHandler: @escaping @MainActor @Sendable (URL?) -> Void
    ) {
        let panel = NSSavePanel()
        panel.nameFieldStringValue = suggestedFilename
        panel.canCreateDirectories = true
        show()
        panel.beginSheetModal(for: window) { [weak self] outcome in
            guard outcome == .OK, let url = panel.url else {
                completionHandler(nil)
                return
            }
            // The panel already asked about replacing; WKDownload refuses a destination that exists.
            try? FileManager.default.removeItem(at: url)
            self?.downloadDestinations[ObjectIdentifier(download)] = url
            completionHandler(url)
        }
    }

    func downloadDidFinish(_ download: WKDownload) {
        if let url = downloadDestinations.removeValue(forKey: ObjectIdentifier(download)) {
            NSWorkspace.shared.activateFileViewerSelecting([url])
        }
    }

    func download(_ download: WKDownload, didFailWithError error: Error, resumeData: Data?) {
        downloadDestinations.removeValue(forKey: ObjectIdentifier(download))
        let alert = NSAlert()
        alert.messageText = "The export could not be saved"
        alert.informativeText = error.localizedDescription
        alert.runModal()
    }

    func webView(
        _ webView: WKWebView,
        runOpenPanelWith parameters: WKOpenPanelParameters,
        initiatedByFrame frame: WKFrameInfo,
        completionHandler: @escaping @MainActor @Sendable ([URL]?) -> Void
    ) {
        let panel = NSOpenPanel()
        panel.canChooseFiles = true
        panel.canChooseDirectories = parameters.allowsDirectories
        panel.allowsMultipleSelection = parameters.allowsMultipleSelection
        panel.beginSheetModal(for: window) { outcome in
            completionHandler(outcome == .OK ? panel.urls : nil)
        }
    }

    func webView(_ webView: WKWebView, didFail navigation: WKNavigation!, withError error: Error) {
        showLoadError(error.localizedDescription)
    }

    func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) {
        showLoadError(error.localizedDescription)
    }

    func showLoadError(_ message: String) {
        let escaped = message
            .replacingOccurrences(of: "&", with: "&amp;")
            .replacingOccurrences(of: "<", with: "&lt;")
        webView.loadHTMLString("<main style='font:16px -apple-system;padding:48px'><h1>Unable to open Acervo</h1><p>\(escaped)</p></main>", baseURL: nil)
    }

    // MARK: - Commands

    @objc func exportVocabulary() { open("export") }
    @objc func importVocabulary() { open("import") }
    @objc func deleteAllWords() { open("delete") }

    /// Every confirmation, and every write, stays on the side that owns the vocabulary — and every
    /// setting is shown in its one Settings, which is the interface's.
    ///
    /// The name travels as an argument rather than inside the source. Today it is always a fixed name,
    /// so nothing can go wrong; a command that one day carries text somebody selected must
    /// not be able to close the string literal it was pasted into and run as script in the origin
    /// that holds the session.
    func open(_ command: String) {
        show()
        webView.callAsyncJavaScript(
            "window.acervo?.command(name)",
            arguments: ["name": command],
            in: nil,        // every frame
            in: .page,      // the page's own world, where `window.acervo` is installed
            // Fire and forget, as the call it replaced was: the menu asks, and the surface that owns
            // the vocabulary decides what to show. Naming the handler also picks this overload over
            // the `async throws` one, which a menu action cannot await.
            completionHandler: nil
        )
    }

    /// Hands the interface something the application knows. Sent as an argument, never spliced into
    /// source, for `open`'s reason.
    func tell(_ state: some Encodable) {
        guard let encoded = try? JSONEncoder().encode(state),
              let object = try? JSONSerialization.jsonObject(with: encoded) else { return }
        webView.callAsyncJavaScript(
            "window.acervo?.hostState(state)",
            arguments: ["state": object],
            in: nil,
            in: .page,
            completionHandler: nil
        )
    }
}
