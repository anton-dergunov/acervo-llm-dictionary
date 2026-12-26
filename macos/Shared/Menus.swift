import AppKit

@MainActor
func makeEditMenu() -> NSMenu {
    let menu = NSMenu(title: "Edit")
    menu.addItem(withTitle: "Undo", action: Selector(("undo:")), keyEquivalent: "z")
    let redoItem = menu.addItem(withTitle: "Redo", action: Selector(("redo:")), keyEquivalent: "z")
    redoItem.keyEquivalentModifierMask = [.command, .shift]
    menu.addItem(.separator())
    menu.addItem(withTitle: "Cut", action: Selector(("cut:")), keyEquivalent: "x")
    menu.addItem(withTitle: "Copy", action: Selector(("copy:")), keyEquivalent: "c")
    menu.addItem(withTitle: "Paste", action: Selector(("paste:")), keyEquivalent: "v")
    menu.addItem(withTitle: "Select All", action: Selector(("selectAll:")), keyEquivalent: "a")
    return menu
}

/// The vocabulary itself is the web app's, so these items open the surface that already owns each
/// action rather than reimplementing it natively. A menu, not a second implementation.
@MainActor
func makeVocabularyMenu(target: AnyObject?) -> NSMenu {
    let menu = NSMenu(title: "Vocabulary")
    let export = menu.addItem(
        withTitle: "Export Vocabulary…", action: #selector(WebWindow.exportVocabulary), keyEquivalent: "e"
    )
    export.keyEquivalentModifierMask = [.command, .shift]
    let load = menu.addItem(
        withTitle: "Import Vocabulary…", action: #selector(WebWindow.importVocabulary), keyEquivalent: "i"
    )
    load.keyEquivalentModifierMask = [.command, .shift]
    menu.addItem(.separator())
    // No shortcut on deletion: it is the one action re-syncing cannot undo.
    menu.addItem(
        withTitle: "Delete All Words…", action: #selector(WebWindow.deleteAllWords), keyEquivalent: ""
    )
    for item in menu.items where item.action != nil { item.target = target }
    return menu
}

@MainActor
func makeWindowMenu() -> NSMenu {
    let menu = NSMenu(title: "Window")
    menu.addItem(withTitle: "Minimize", action: #selector(NSWindow.performMiniaturize(_:)), keyEquivalent: "m")
    menu.addItem(withTitle: "Close", action: #selector(NSWindow.performClose(_:)), keyEquivalent: "w")
    return menu
}

/// The menu bar: the application's own menu, the ones every Acervo has, and any more after them.
@MainActor
func installMainMenu(app: NSMenu, vocabulary: AnyObject?, more: [NSMenu] = []) -> NSMenu {
    let main = NSMenu()
    let window = makeWindowMenu()
    for menu in [app, makeEditMenu(), makeVocabularyMenu(target: vocabulary), window] + more {
        let item = NSMenuItem()
        item.submenu = menu
        main.addItem(item)
    }
    NSApp.mainMenu = main
    NSApp.windowsMenu = window
    return main
}
