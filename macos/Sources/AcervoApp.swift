import AppKit
import WebKit

@main
struct AcervoApplication {
    static func main() {
        let application = NSApplication.shared
        let delegate = AppDelegate()
        application.delegate = delegate
        application.run()
        withExtendedLifetime(delegate) {}
    }
}

@MainActor
final class AppDelegate: NSObject, NSApplicationDelegate, NSWindowDelegate {
    private var main: WebWindow!
    private var interfaceServer: InterfaceServer?
    private var interfaceFailure: String?
    private var menuBar: MenuBarController!
    private let updates = UpdateService()
    /// The application's own settings, shown in the interface's Settings ▸ General.
    private lazy var hostSettings = HostSettings(updates: updates)
    private lazy var sessionBridge = SessionBridge(host: hostSettings)

    func applicationDidFinishLaunching(_ notification: Notification) {
        createWindow()
        installMenus()
        hostSettings.onChange = { [weak self] state in self?.main.tell(state) }
        menuBar = MenuBarController(
            openWindow: { [weak self] in self?.showWindow() },
            restartToUpdate: { [weak self] in self?.updates.restartNow() },
            checkForUpdates: { [weak self] in self?.checkForUpdates() }
        )
        // Started at login, Acervo is here for the menu bar; a window over whatever someone is doing
        // as they log in is an interruption nobody asked for. Opening it yourself always shows the
        // window. The interface is loaded either way.
        let startsQuietly = LaunchContext.startsInMenuBarOnly(
            launchEvent: NSAppleEventManager.shared().currentAppleEvent,
            showWindowAtLogin: AppSettings.shared.showWindowAtLogin
        )
        if startsQuietly {
            NSApp.setActivationPolicy(.accessory)
        } else {
            showWindow()
        }
        LoginItem.enableOnFirstLaunch()

        // An update never opens a window or takes focus; the menu bar carries it until it is wanted.
        updates.onUpdateMarkChanged = { [weak self] mark in self?.menuBar.setUpdateMark(mark) }
        menuBar.setUpdateMark(updates.currentMark)
        updates.start()
        // No server yet is the interface's sign-in screen, which asks for the address; signing in
        // stores it where the updater reads it.
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { false }

    func applicationShouldHandleReopen(_ sender: NSApplication, hasVisibleWindows flag: Bool) -> Bool {
        showWindow()
        return true
    }

    /// Hides the Dock icon once nothing of Acervo's is left on screen; the status item stays.
    func windowWillClose(_ notification: Notification) {
        AppActivation.returnToMenuBar(owning: [main.window])
    }

    private func createWindow() {
        var schemeHandler: (WKURLSchemeHandler, String)?
        // Loopback HTTP rather than the custom scheme, so the page has a real web origin and can
        // embed somebody else's player. See `InterfaceServer` for why the port never moves.
        //
        // The scheme handler stays registered for the tests and for anything still addressing it,
        // but it is deliberately *not* a fallback: its storage is a different origin, so falling
        // back would open on an empty replica and call it your vocabulary.
        if let interfaceRoot = WebInterface.bundledInterfaceDirectory() {
            let server = InterfaceServer(root: interfaceRoot)
            do {
                try server.start()
                interfaceServer = server
            } catch {
                if case .message(let said)? = error as? UpdateFailure {
                    interfaceFailure = said
                } else {
                    interfaceFailure = error.localizedDescription
                }
            }
            schemeHandler = (WebInterfaceSchemeHandler(root: interfaceRoot), WebInterface.scheme)
        }
        main = WebWindow(
            title: "Acervo", frameName: "AcervoMainWindow", bridge: sessionBridge, schemeHandler: schemeHandler,
            bringForward: { AppActivation.bringForward($0) }
        )
        main.window.delegate = self

        if let served = interfaceServer?.startURL {
            main.webView.load(URLRequest(url: served))
        } else if let failure = interfaceFailure {
            main.showLoadError(failure)
        } else {
            main.showLoadError("The bundled web interface is missing. Rebuild the application.")
        }
    }

    private func showWindow() { main.show() }

    private func installMenus() {
        let app = NSMenu()
        app.addItem(withTitle: "About Acervo", action: #selector(showAbout), keyEquivalent: "").target = self
        app.addItem(withTitle: "Check for Updates…", action: #selector(checkForUpdates), keyEquivalent: "").target = self
        app.addItem(.separator())
        app.addItem(withTitle: "Settings…", action: #selector(showSettingsMenu), keyEquivalent: ",").target = self
        app.addItem(.separator())
        app.addItem(withTitle: "Quit Acervo", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
        // Held so coming forward from the menu bar can put it back: the bar is rebuilt for whichever
        // application is frontmost, and a policy change alone does not make that happen.
        AppActivation.mainMenu = installMainMenu(app: app, vocabulary: main)
    }

    @objc private func showAbout() {
        NSApp.orderFrontStandardAboutPanel(options: [
            .applicationName: "Acervo",
            .applicationVersion: AppVersion.name,
            .version: AppVersion.build
        ])
    }

    /// Settings ▸ General shows the check as it happens. The check itself is the application's, so
    /// it runs even if the interface could not load.
    @objc private func checkForUpdates() {
        main.open("settings:general")
        Task { [weak self] in await self?.updates.check(force: true) }
    }

    @objc private func showSettingsMenu() { main.open("settings") }
}
