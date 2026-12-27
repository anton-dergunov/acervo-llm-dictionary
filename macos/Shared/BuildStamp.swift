import Foundation

/// A build number is the moment it was built (`scripts/version.sh`), so the higher one is the newer.
enum BuildStamp {
    static func isNewer(_ offered: String, than current: String) -> Bool {
        guard let offered = UInt64(offered) else { return false }
        guard let current = UInt64(current) else { return true }
        return offered > current
    }
}
