import AppsFlyerLib
import Foundation
import RevenueCat

/// Counting installs and app opens against the ads that are run for Sunfold.
///
/// The linked package is the **Strict** build of the SDK, the one with no code
/// that can read the advertising identifier: the binary has no
/// AppTrackingTransparency and no AdSupport, the app never shows the tracking
/// prompt, and attribution is only what Apple allows without one —
/// SKAdNetwork and the Apple Ads token. The AppsFlyer ID is handed to
/// RevenueCat, so that the purchases RevenueCat sees are forwarded to
/// AppsFlyer from RevenueCat's server and the app carries no purchase-event
/// code of its own.
///
/// Nothing about a fast, a weight or a note is ever passed to it. A build with
/// no `AF_DEV_KEY` starts nothing and sends nothing.
@MainActor
enum AppsFlyerService {
    /// The App Store ID, without the "id".
    private static let appStoreID = "6801442221"
    private static var started = false

    private static var devKey: String? {
        guard let value = Bundle.main.object(forInfoDictionaryKey: "AFDevKey") as? String else { return nil }
        let trimmed = value.trimmingCharacters(in: .whitespacesAndNewlines)
        return trimmed.isEmpty || trimmed.hasPrefix("$(") ? nil : trimmed
    }

    /// Screenshot and demo runs must not register a simulator as an install.
    private static var allowed: Bool {
        #if DEBUG
        return !DemoData.isRequested
        #else
        return true
        #endif
    }

    /// Safe to call as often as the app comes to the front: the SDK is initialised once.
    static func start() {
        guard allowed, let devKey else { return }
        let appsFlyer = AppsFlyerLib.shared()
        if !started {
            // In the Strict build the properties are read-only; `initialize` is the way in.
            appsFlyer.initialize(devKey: devKey, appId: appStoreID)
            #if DEBUG
            appsFlyer.isDebug = true
            #endif
            started = true
        }
        appsFlyer.start()
        if Purchases.isConfigured {
            Purchases.shared.attribution.setAppsflyerID(appsFlyer.getAppsFlyerUID())
        }
    }
}
