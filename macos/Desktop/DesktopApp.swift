import AppKit
import WebKit

@main
struct AcervoDesktopApplication {
    static func main() {
        let application = NSApplication.shared
        let delegate = DesktopDelegate()
        application.delegate = delegate
        application.run()
        withExtendedLifetime(delegate) {}
    }
}

/// Acervo Desktop: the interface and the server in one application, for one person on one Mac. It
/// starts the server it carries, shows what that serves, and takes it down when it closes.
@MainActor
final class DesktopDelegate: NSObject, NSApplicationDelegate, NSWindowDelegate {
    private var main: WebWindow!
    private var server: ServerProcess?
    private let updates = Updates(build: AppVersion.build)
    /// Everything this application writes, and all there is to back up or delete. Another folder can be
    /// named when starting it (`-DataFolder <path>`), so a test never opens somebody's words.
    private let data = UserDefaults.standard.string(forKey: "DataFolder")
        .map { URL(fileURLWithPath: $0, isDirectory: true) }
        ?? URL.applicationSupportDirectory.appendingPathComponent("Acervo Desktop", isDirectory: true)
    private lazy var bridge = DesktopBridge(
        state: DesktopState(
            version: AppVersion.label,
            dataFolder: (data.path as NSString).abbreviatingWithTildeInPath
        ),
        showData: { [weak self] in self?.showData() }
    )

    func applicationDidFinishLaunching(_ notification: Notification) {
        main = WebWindow(
            title: "Acervo", frameName: "AcervoDesktopMainWindow", bridge: bridge, background: paper,
            bringForward: { window in
                NSApp.activate(ignoringOtherApps: true)
                window.makeKeyAndOrderFront(nil)
            }
        )
        main.window.delegate = self
        installMenus()
        startServer()
        main.show()
        // Whether or not the server starts: a newer version may be what makes it.
        if !AppVersion.isDevelopmentBuild { updates.watch { [weak self] in self?.offer($0) } }
    }

    func applicationShouldHandleReopen(_ sender: NSApplication, hasVisibleWindows flag: Bool) -> Bool {
        main.show()
        return true
    }

    // MARK: - The server

    private func startServer() {
        main.webView.loadHTMLString(startingPage, baseURL: nil)
        guard let carried = Bundle.main.url(forResource: "server", withExtension: nil) else {
            return main.showLoadError("This copy of Acervo Desktop is incomplete. Download it again.")
        }
        let launch = ServerLaunch(
            carried: carried, data: data, version: AppVersion.name, build: AppVersion.build
        )
        do {
            server = try ServerProcess(
                launch,
                answered: { [weak self] in self?.serverAnswered($0) },
                ended: { [weak self] in self?.serverEnded() }
            )
        } catch {
            main.showLoadError("Acervo could not start. The reason was: \(error.localizedDescription)")
        }
    }

    private func serverAnswered(_ answer: ServerAnswer) {
        switch answer {
        case .ready(let url, let session):
            bridge.session = session
            main.webView.load(URLRequest(url: url))
        case .refused("already_open", _):
            giveWayToTheOtherCopy()
        case .refused(_, let message):
            main.showLoadError(message)
        case .silent:
            main.showLoadError(
                "Acervo could not start. Your words have not been changed. Try opening it again; if it "
                    + "still does not start, server-output.log in Help ▸ Show Data in Finder says why."
            )
        }
    }

    private func giveWayToTheOtherCopy() {
        let alert = NSAlert()
        alert.messageText = "Acervo Desktop is already open"
        alert.informativeText = "Two copies cannot use the same words at once, so this one will close."
        alert.runModal()
        NSRunningApplication.runningApplications(withBundleIdentifier: Bundle.main.bundleIdentifier ?? "")
            .first { $0 != .current }?
            .activate()
        NSApp.terminate(nil)
    }

    private func serverEnded() {
        let alert = NSAlert()
        alert.messageText = "Acervo stopped unexpectedly"
        alert.informativeText = "Everything you saved is still there."
        alert.addButton(withTitle: "Open Again")
        alert.addButton(withTitle: "Quit")
        main.show()
        if alert.runModal() == .alertFirstButtonReturn { startServer() } else { NSApp.terminate(nil) }
    }

    // MARK: - Newer versions

    private func offer(_ release: DesktopRelease) {
        let alert = updateAlert(release, current: AppVersion.name)
        alert.beginSheetModal(for: main.window) { [weak self] answer in
            if alert.suppressionButton?.state == .on { self?.updates.skip(release) }
            if answer == .alertFirstButtonReturn { NSWorkspace.shared.open(release.page) }
        }
    }

    @objc private func checkForUpdates() {
        Task {
            let alert = NSAlert()
            switch await updates.check() {
            case .newer(let release):
                main.show()
                return offer(release)
            case .current:
                alert.messageText = "Acervo Desktop is up to date"
                alert.informativeText = "\(AppVersion.name) is the newest version."
            case .unknown(let reason):
                alert.messageText = "Acervo could not look for a newer version"
                alert.informativeText = reason
            }
            main.show()
            await alert.beginSheetModal(for: main.window)
        }
    }

    // MARK: - Closing

    /// Closing the window is quitting, asked for through the same question: a window closed first would
    /// leave nothing to come back to when the answer is to stay.
    func windowShouldClose(_ sender: NSWindow) -> Bool {
        NSApp.terminate(nil)
        return false
    }

    func applicationShouldTerminate(_ sender: NSApplication) -> NSApplication.TerminateReply {
        guard let session = server?.session else { return .terminateNow }
        Task {
            let unfinished = await UnfinishedWork.count(session)
            sender.reply(toApplicationShouldTerminate: unfinished == 0 || mayStop(unfinished))
        }
        return .terminateLater
    }

    func applicationWillTerminate(_ notification: Notification) { server?.stop() }

    private func mayStop(_ unfinished: Int) -> Bool {
        let question = UnfinishedWork.question(unfinished)
        let alert = NSAlert()
        alert.messageText = question.title
        alert.informativeText = question.detail
        alert.addButton(withTitle: "Keep Acervo Open")
        alert.addButton(withTitle: "Quit")
        main.show()
        return alert.runModal() == .alertSecondButtonReturn
    }

    // MARK: - Menus

    private func installMenus() {
        let app = NSMenu()
        app.addItem(withTitle: "About Acervo Desktop", action: #selector(showAbout), keyEquivalent: "").target = self
        app.addItem(withTitle: "Check for Updates…", action: #selector(checkForUpdates), keyEquivalent: "").target = self
        app.addItem(.separator())
        app.addItem(withTitle: "Settings…", action: #selector(showSettings), keyEquivalent: ",").target = self
        app.addItem(.separator())
        app.addItem(withTitle: "Hide Acervo Desktop", action: #selector(NSApplication.hide(_:)), keyEquivalent: "h")
        app.addItem(.separator())
        app.addItem(withTitle: "Quit Acervo Desktop", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")

        let help = NSMenu(title: "Help")
        help.addItem(withTitle: "Show Data in Finder", action: #selector(showData), keyEquivalent: "").target = self
        help.addItem(withTitle: "Licences", action: #selector(showLicences), keyEquivalent: "").target = self
        _ = installMainMenu(app: app, vocabulary: main, more: [help])
        NSApp.helpMenu = help
    }

    @objc private func showAbout() {
        NSApp.orderFrontStandardAboutPanel(options: [
            .applicationName: "Acervo Desktop",
            .applicationVersion: AppVersion.name,
            .version: AppVersion.build
        ])
    }

    @objc private func showSettings() { main.open("settings") }

    @objc private func showLicences() {
        if let list = Bundle.main.url(forResource: "Licences", withExtension: "txt") { NSWorkspace.shared.open(list) }
    }

    @objc private func showData() {
        try? FileManager.default.createDirectory(at: data, withIntermediateDirectories: true)
        NSWorkspace.shared.activateFileViewerSelecting([data])
    }
}

/// The interface's own ground, `--paper` in `web/src/styles.css`, light and dark.
private let paper = NSColor(name: nil) { appearance in
    appearance.bestMatch(from: [.aqua, .darkAqua]) == .darkAqua
        ? NSColor(srgbRed: 0x0C / 255, green: 0x14 / 255, blue: 0x13 / 255, alpha: 1)
        : NSColor(srgbRed: 0xED / 255, green: 0xF1 / 255, blue: 0xF0 / 255, alpha: 1)
}

/// What is on screen until the server answers: the interface's own opening (`web/src/Launch.tsx`), so
/// one turns into the other. The second line comes only when it is slow, which the first opening is:
/// macOS checks every file of a new application once.
let startingPage = """
<!DOCTYPE html><meta charset="utf-8"><style>
:root { --paper: #EDF1F0; --core: #0E6E64; --ink-3: #6D827C; }
@media (prefers-color-scheme: dark) { :root { --paper: #0C1413; --core: #52C1B1; --ink-3: #7C908B; } }
html, body { height: 100%; margin: 0; background: var(--paper); font-family: -apple-system; }
body { display: grid; place-content: center; justify-items: center; gap: 10px; }
h1 { font: 700 44px Georgia, serif; letter-spacing: -.03em; color: var(--core); margin: 0; }
p { font-size: 13px; color: var(--ink-3); margin: 0; opacity: 0; animation: note 300ms ease 400ms forwards; }
p + p { animation-delay: 6s; }
@keyframes note { to { opacity: 1; } }
</style><h1>Acervo</h1><p>Starting…</p><p>The first opening can take a minute or two.</p>
"""
