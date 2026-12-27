import AppKit

/// A version of Acervo Desktop on the project's releases page.
struct DesktopRelease: Equatable {
    let version: String
    let build: String
    let notes: String
    let page: URL

    /// The newest one in GitHub's list of releases. They share the page with the starter vocabularies and are
    /// published as early versions, so GitHub's own "latest" is never one of them: they are told by their
    /// tag, `desktop-<version>-<build>` (`scripts/package_desktop_release.sh`).
    static func newest(in list: Data) throws -> DesktopRelease? {
        struct Listed: Decodable {
            struct Asset: Decodable { let name: String }
            let tag_name: String
            let html_url: URL
            let body: String?
            let draft: Bool
            let assets: [Asset]
        }
        return try JSONDecoder().decode([Listed].self, from: list).compactMap { listed -> DesktopRelease? in
            let parts = listed.tag_name.split(separator: "-").map(String.init)
            guard !listed.draft, parts.count == 3, parts[0] == "desktop", UInt64(parts[2]) != nil,
                  listed.html_url.scheme == "https",
                  // One still being uploaded has nothing to download yet.
                  listed.assets.contains(where: { $0.name.hasSuffix(".zip") }) else { return nil }
            return DesktopRelease(version: parts[1], build: parts[2], notes: listed.body ?? "", page: listed.html_url)
        }.max { BuildStamp.isNewer($1.build, than: $0.build) }
    }
}

/// Whether there is a newer Acervo Desktop. It only finds out: downloading it is the reader's.
@MainActor
final class Updates {
    enum Answer: Equatable {
        case newer(DesktopRelease)
        case current
        case unknown(String)
    }

    private enum Keys {
        static let skipped = "UpdateSkippedBuild"
        static let offered = "UpdateOfferedBuild"
        static let offeredAt = "UpdateOfferedAt"
    }

    private static let day: TimeInterval = 24 * 3600
    /// Another list can be named when starting the application (`-ReleasesURL <url>`), for a trial.
    static let releases = UserDefaults.standard.string(forKey: "ReleasesURL").flatMap(URL.init(string:))
        ?? URL(string: "https://api.github.com/repos/anton-dergunov/acervo-llm-dictionary/releases?per_page=100")!

    private let build: String
    private let list: URL
    private let defaults: UserDefaults
    private let session: URLSession
    private var timer: Timer?

    init(build: String, list: URL = Updates.releases, defaults: UserDefaults = .standard, session: URLSession = .shared) {
        self.build = build
        self.list = list
        self.defaults = defaults
        self.session = session
    }

    /// Ask now and once a day for as long as the application is open, and hand over what is worth saying.
    /// Not being able to ask is not: nobody asked for this.
    func watch(_ offer: @escaping @MainActor (DesktopRelease) -> Void) {
        Task { await ask(offer) }
        timer = Timer.scheduledTimer(withTimeInterval: Self.day, repeats: true) { [weak self] _ in
            Task { @MainActor in await self?.ask(offer) }
        }
    }

    private func ask(_ offer: @MainActor (DesktopRelease) -> Void) async {
        guard case .newer(let release) = await check(), isWorthOffering(release) else { return }
        defaults.set(release.build, forKey: Keys.offered)
        defaults.set(Date(), forKey: Keys.offeredAt)
        offer(release)
    }

    func check() async -> Answer {
        var request = URLRequest(url: list, cachePolicy: .reloadIgnoringLocalCacheData, timeoutInterval: 15)
        request.setValue("application/vnd.github+json", forHTTPHeaderField: "Accept")
        do {
            let (data, response) = try await session.data(for: request)
            guard let status = (response as? HTTPURLResponse)?.statusCode, status == 200 else {
                return .unknown("GitHub, where new versions are published, did not answer. Try again later.")
            }
            guard let newest = try DesktopRelease.newest(in: data),
                  BuildStamp.isNewer(newest.build, than: build) else { return .current }
            return .newer(newest)
        } catch let error as URLError {
            return .unknown(error.localizedDescription)
        } catch {
            return .unknown("GitHub's list of versions could not be read.")
        }
    }

    func skip(_ release: DesktopRelease) { defaults.set(release.build, forKey: Keys.skipped) }

    /// Not one the reader asked not to hear of, and the same one at most once a day however often
    /// Acervo is opened.
    func isWorthOffering(_ release: DesktopRelease, now: Date = Date()) -> Bool {
        if defaults.string(forKey: Keys.skipped) == release.build { return false }
        guard defaults.string(forKey: Keys.offered) == release.build,
              let last = defaults.object(forKey: Keys.offeredAt) as? Date else { return true }
        return now.timeIntervalSince(last) > Self.day - 3600
    }
}

/// The dialog about a newer version, with its notes.
@MainActor
func updateAlert(_ release: DesktopRelease, current: String) -> NSAlert {
    let alert = NSAlert()
    alert.messageText = "Acervo Desktop \(release.version) is available"
    alert.informativeText = "You have \(current). Download the new version and put it in place of this one. "
        + "Your words stay where they are."
    alert.addButton(withTitle: "Open Download Page")
    alert.addButton(withTitle: "Later")
    alert.showsSuppressionButton = true
    alert.suppressionButton?.title = "Don’t tell me about this version again"

    let scroll = NSTextView.scrollableTextView()
    scroll.frame = NSRect(x: 0, y: 0, width: 420, height: 160)
    scroll.borderType = .bezelBorder
    if let text = scroll.documentView as? NSTextView {
        text.isEditable = false
        text.textContainerInset = NSSize(width: 6, height: 6)
        text.textStorage?.setAttributedString(releaseNotes(release.notes))
    }
    alert.accessoryView = scroll
    return alert
}

/// GitHub's notes are Markdown: its links and emphasis are kept, and its lists read well as they are.
func releaseNotes(_ markdown: String) -> NSAttributedString {
    let plain = markdown.replacingOccurrences(of: "\r\n", with: "\n")
    let read = (try? AttributedString(
        markdown: plain, options: .init(interpretedSyntax: .inlineOnlyPreservingWhitespace)
    )) ?? AttributedString(plain)
    let notes = NSMutableAttributedString(read)
    let whole = NSRange(location: 0, length: notes.length)
    notes.enumerateAttribute(.inlinePresentationIntent, in: whole) { value, range, _ in
        let intent = InlinePresentationIntent(rawValue: (value as? NSNumber)?.uintValue ?? 0)
        let size = NSFont.systemFontSize
        notes.addAttribute(
            .font,
            value: intent.contains(.stronglyEmphasized) ? NSFont.boldSystemFont(ofSize: size) : .systemFont(ofSize: size),
            range: range
        )
    }
    notes.addAttribute(.foregroundColor, value: NSColor.textColor, range: whole)
    return notes
}
