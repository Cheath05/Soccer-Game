// The controller, for a match played as one man (frontend/src/play/controller.ts): read here and handed
// to the page, as a web view only sees one itself while it has the keyboard. The Mac app has this file too
// (mac/build.sh).
import CoreHaptics
import GameController
import WebKit

/// Listens to the page's "pad" messages: "start" and "stop" while a match wants it, and
/// {rumble: how hard, ms: how long}. Everything here happens on the main queue, where the
/// controllers' own handlers are called too.
final class Pad: NSObject, WKScriptMessageHandler {
    private weak var web: WKWebView?
    private var wanted = false
    private var pad: GCController?
    private var sent = ""
    private var buttons = 0
    private var waiting = false
    private var shaker: CHHapticEngine?
    private var awake: NSObjectProtocol?
    /// The sticks alone are told of no more often than this: a DualSense says where they are
    /// hundreds of times a second. A button is told of at once.
    private static let often = 0.008

    init(for config: WKWebViewConfiguration) {
        super.init()
        config.userContentController.add(self, name: "pad")
        let center = NotificationCenter.default
        for name in [Notification.Name.GCControllerDidConnect, .GCControllerDidDisconnect,
                     .GCControllerDidBecomeCurrent] {
            center.addObserver(self, selector: #selector(changed), name: name, object: nil)
        }
    }

    func feeds(_ web: WKWebView) { self.web = web }

    func userContentController(_ controller: WKUserContentController,
                               didReceive message: WKScriptMessage) {
        if let word = message.body as? String {
            wanted = word == "start"
            sent = ""
            staysAwake()
            if wanted { changed() } else { shaker?.stop(); shaker = nil }
        } else if let shake = message.body as? [String: Double], let hard = shake["rumble"] {
            rumble(Float(min(1, max(0, hard))), for: min(2, max(0.02, (shake["ms"] ?? 100) / 1000)))
        }
    }

    /// Nobody touches the keyboard for a whole match, so a Mac would turn its screen off. (The
    /// iPhone and iPad app never lets it.)
    private func staysAwake() {
        #if os(macOS)
        if let awake { ProcessInfo.processInfo.endActivity(awake) }
        awake = wanted ? ProcessInfo.processInfo.beginActivity(
            options: [.userInitiated, .idleDisplaySleepDisabled],
            reason: "A match is being played with a controller") : nil
        #endif
    }

    /// One came or went, or another was picked up.
    @objc private func changed() {
        guard wanted else { return }
        let known = GCController.controllers()
        let now = [GCController.current, known.first { $0.extendedGamepad != nil }]
            .compactMap { $0 }.first { one in one.extendedGamepad != nil && known.contains(one) }
        if now !== pad {
            pad?.extendedGamepad?.valueChangedHandler = nil
            pad = now
            shaker?.stop()
            shaker = nil
        }
        pad?.extendedGamepad?.valueChangedHandler = { [weak self] _, _ in self?.moved() }
        tell()
    }

    private func moved() {
        guard wanted else { return }
        if down() != buttons { return tell() }
        if waiting { return }
        waiting = true
        DispatchQueue.main.asyncAfter(deadline: .now() + Pad.often) { [weak self] in
            self?.waiting = false
            self?.tell()
        }
    }

    /// A bit for each button that's down, by the browsers' own numbers for them.
    private func down() -> Int {
        guard let it = pad?.extendedGamepad else { return 0 }
        let all: [(GCControllerButtonInput?, Int)] = [
            (it.buttonA, 0), (it.buttonB, 1), (it.buttonX, 2), (it.buttonY, 3),
            (it.leftShoulder, 4), (it.rightShoulder, 5), (it.buttonOptions, 8), (it.buttonMenu, 9),
            (it.dpad.up, 12), (it.dpad.down, 13), (it.dpad.left, 14), (it.dpad.right, 15),
        ]
        var bits = all.reduce(0) { $1.0?.isPressed == true ? $0 | 1 << $1.1 : $0 }
        if it.leftTrigger.value > 0.3 { bits |= 1 << 6 }
        if it.rightTrigger.value > 0.3 { bits |= 1 << 7 }
        return bits
    }

    private func tell() {
        guard wanted, let web else { return }
        buttons = down()
        var said = "null,0,0,0,0,0"
        if let pad, let it = pad.extendedGamepad {
            // a string of JSON's own making: a name can have anything in it
            let name = (try? JSONEncoder().encode(pad.vendorName ?? pad.productCategory))
                .flatMap { String(data: $0, encoding: .utf8) } ?? "\"Controller\""
            // up is + here, and down is in a browser
            said = name + String(format: ",%d,%.3f,%.3f,%.3f,%.3f", buttons,
                                 it.leftThumbstick.xAxis.value, -it.leftThumbstick.yAxis.value,
                                 it.rightThumbstick.xAxis.value, -it.rightThumbstick.yAxis.value)
        }
        if said == sent { return }
        sent = said
        web.evaluateJavaScript("window.footsimPad?.(\(said))", completionHandler: nil)
    }

    private func rumble(_ hard: Float, for seconds: Double) {
        guard let pad else { return }
        do {
            if shaker == nil {
                shaker = pad.haptics?.createEngine(withLocality: .default)
                shaker?.resetHandler = { [weak self] in
                    DispatchQueue.main.async { self?.shaker = nil }
                }
                shaker?.isAutoShutdownEnabled = true
            }
            guard let shaker else { return }
            try shaker.start()
            let event = CHHapticEvent(
                eventType: .hapticContinuous,
                parameters: [CHHapticEventParameter(parameterID: .hapticIntensity, value: hard),
                             CHHapticEventParameter(parameterID: .hapticSharpness, value: 0.4)],
                relativeTime: 0, duration: seconds)
            try shaker.makePlayer(with: CHHapticPattern(events: [event], parameters: []))
                .start(atTime: CHHapticTimeImmediate)
        } catch {
            shaker = nil  // it can't be shaken: the match goes on without
        }
    }
}
