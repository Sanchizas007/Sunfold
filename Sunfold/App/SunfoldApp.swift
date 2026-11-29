import SwiftData
import SwiftUI

@main
struct SunfoldApp: App {
    @State private var settings = AppSettings.shared
    @State private var entitlements = Entitlements()
    @State private var fasting: FastingController

    private let container: ModelContainer

    init() {
        let container = DataStore.makeContainer()
        self.container = container

        #if DEBUG
        // Screenshot seeding, gated behind a launch argument. Runs before the
        // controller reads state so the first frame already has history.
        if DemoData.isRequested {
            DemoData.seed(into: container.mainContext)
        }
        #endif

        _fasting = State(initialValue: FastingController(context: container.mainContext))
    }

    var body: some Scene {
        WindowGroup {
            RootView()
                .environment(settings)
                .environment(entitlements)
                .environment(fasting)
                .modelContainer(container)
                .preferredColorScheme(settings.appearance.colorScheme)
                .tint(Palette.accentDeep)
                // Read through the observed settings, not through
                // `Localization`, so changing the language redraws every screen
                // at once instead of waiting for the next launch.
                .environment(\.locale, settings.language.locale)
                // Rebuild the tree outright when the language changes.
                //
                // The environment locale alone only refreshes what SwiftUI
                // localises itself — `Text("key")`. Strings built by hand
                // through `String.sunfold` are plain values with nothing for
                // SwiftUI to invalidate, so they survived the switch: picking
                // English left "Темна" sitting under an English "Theme" until
                // the next launch. Changing the identity forces every one of
                // them to be computed again.
                .id(settings.language)
        }
    }
}

struct RootView: View {
    @Environment(AppSettings.self) private var settings
    @Environment(Entitlements.self) private var entitlements
    @Environment(FastingController.self) private var fasting
    @Environment(\.scenePhase) private var scenePhase

    /// `.timer` for every real launch; the screenshot run asks for a tab by
    /// name so a whole set can be shot without tapping through the app.
    @State private var selectedTab: Tab = .fromDemoScreen(DemoData.requestedScreen)
    @State private var showingIntroPaywall = false

    enum Tab: Hashable {
        case timer, history, weight, settings

        static func fromDemoScreen(_ screen: DemoData.Screen?) -> Tab {
            switch screen {
            case .history: .history
            case .weight: .weight
            case .settings, .privacy: .settings
            default: .timer
            }
        }
    }

    var body: some View {
        TabView(selection: $selectedTab) {
            TimerScreen()
                .tabItem { Label("tab.timer", systemImage: "timer") }
                .tag(Tab.timer)

            HistoryScreen()
                .tabItem { Label("tab.history", systemImage: "calendar") }
                .tag(Tab.history)

            WeightScreen()
                .tabItem { Label("tab.weight", systemImage: "chart.line.uptrend.xyaxis") }
                .tag(Tab.weight)

            SettingsScreen()
                .tabItem { Label("tab.settings", systemImage: "gearshape") }
                .tag(Tab.settings)
        }
        .fullScreenCover(isPresented: .constant(!settings.hasCompletedOnboarding)) {
            OnboardingScreen()
        }
        .sheet(isPresented: $showingIntroPaywall) { PaywallScreen() }
        // The paywall is shown once, the moment onboarding ends, and only to an
        // install that was not given an opening period — which from 1.2 means
        // every new one.
        //
        // Until 1.2 nobody met the paywall at all: everything was open for a
        // week and the first padlock appeared long after most people had
        // stopped opening the app. Shown here it is dismissible, and the three
        // free days are the offer rather than a wall.
        .onChange(of: settings.hasCompletedOnboarding) { _, completed in
            guard completed, !entitlements.hasOpeningPeriod, !entitlements.isPro else { return }
            showingIntroPaywall = true
        }
        .task {
            // After RevenueCat is configured (the entitlements did that), so the
            // AppsFlyer ID can be handed to it at once.
            AppsFlyerService.start()
            await entitlements.refresh()
            fasting.downgradeProtocolIfAccessLapsed(hasFullAccess: entitlements.hasFullAccess)
            await NotificationService.shared.refreshStatus()
        }
        .onOpenURL { url in
            // sunfold://timer — tapping the widget or the Live Activity.
            guard url.scheme == "sunfold" else { return }
            switch url.host {
            case "history": selectedTab = .history
            case "weight": selectedTab = .weight
            default: selectedTab = .timer
            }
        }
        .onChange(of: scenePhase) { _, phase in
            guard phase == .active else { return }
            AppsFlyerService.start()
            // Everything that can go stale while the app is away: the fast may
            // have passed its goal, the access period may have lapsed, and a
            // purchase may have been made on another device.
            fasting.refreshOnForeground()
            entitlements.revalidate()
            Task {
                await entitlements.refresh()
                // A subscription can lapse while the app is away, so the check
                // belongs after the store has answered, not before.
                fasting.downgradeProtocolIfAccessLapsed(
                    hasFullAccess: entitlements.hasFullAccess
                )
            }
        }
    }
}
