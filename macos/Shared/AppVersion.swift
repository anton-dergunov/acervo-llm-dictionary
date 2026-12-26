import Foundation

enum AppVersion {
    static var name: String {
        Bundle.main.infoDictionary?["CFBundleShortVersionString"] as? String ?? "0.0.0"
    }

    static var build: String {
        Bundle.main.infoDictionary?["CFBundleVersion"] as? String ?? "0"
    }

    static var label: String { "\(name) (\(build))" }

    static var isDevelopmentBuild: Bool {
        build == "0" || !Bundle.main.bundlePath.hasSuffix(".app")
    }
}
