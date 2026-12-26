// The Mac app: one window showing the game's own pages, served by the Python in the bundle.
// The server is a child process (serve.py) on 127.0.0.1, behind a key only this window has.
import AppKit
import WebKit

/// The game's server, and whether it's still going.
final class GameServer {
    static let cookieName = "footsim_key"
    private static let firstPort: UInt16 = 47641  // fixed, so the pages' localStorage survives

    let port = GameServer.freePort(from: GameServer.firstPort)
    let secret = (0..<4).map { _ in String(UInt64.random(in: 0...UInt64.max), radix: 36) }.joined()
    var origin: URL { URL(string: "http://127.0.0.1:\(port)")! }

    static let support = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
        .appendingPathComponent("Footsim", isDirectory: true)
    static let log = support.appendingPathComponent("server.log")

    private let process = Process()
    private let lifeline = Pipe()  // closes with the app, which is how the server knows to stop

    func start() throws {
        let resources = Bundle.main.resourceURL!
        let saves = GameServer.support.appendingPathComponent("saves", isDirectory: true)
        try FileManager.default.createDirectory(at: saves, withIntermediateDirectories: true)
        FileManager.default.createFile(atPath: GameServer.log.path, contents: nil)
        let log = try FileHandle(forWritingTo: GameServer.log)

        process.executableURL = resources.appendingPathComponent("python/bin/python3.13")
        // -I: nothing from the user's own Python set-up; -u: the log as it happens
        process.arguments = ["-I", "-u", resources.appendingPathComponent("serve.py").path]
        process.environment = [
            "FOOTSIM_SAVES_DIR": saves.path,
            "FOOTSIM_PHONE_PORT": String(port),
            "FOOTSIM_PHONE_SECRET": secret,
            "HOME": NSHomeDirectory(),
            "TMPDIR": NSTemporaryDirectory(),
            "LANG": "en_US.UTF-8",
        ]
        process.standardInput = lifeline
        process.standardOutput = log
        process.standardError = log
        try process.run()
    }

    func stop() {
        try? lifeline.fileHandleForWriting.close()
        let deadline = Date().addingTimeInterval(5)
        while process.isRunning && Date() < deadline { usleep(20_000) }
        if process.isRunning { process.terminate() }
    }

    /// Calls back on the main queue once the server answers, or with what went wrong.
    func whenReady(timeout: TimeInterval = 60, _ done: @escaping (String?) -> Void) {
        let deadline = Date().addingTimeInterval(timeout)
        var request = URLRequest(url: origin.appendingPathComponent("api/health"))
        request.timeoutInterval = 2
        request.cachePolicy = .reloadIgnoringLocalCacheData
        func attempt() {
            URLSession.shared.dataTask(with: request) { _, response, _ in
                if (response as? HTTPURLResponse)?.statusCode == 200 {
                    DispatchQueue.main.async { done(nil) }
                } else if !self.process.isRunning || Date() > deadline {
                    let said = (try? String(contentsOf: GameServer.log, encoding: .utf8)) ?? ""
                    DispatchQueue.main.async { done(said.isEmpty ? "It didn't start in time." : said) }
                } else {
                    DispatchQueue.global().asyncAfter(deadline: .now() + 0.1) { attempt() }
                }
            }.resume()
        }
        attempt()
    }

    private static func freePort(from first: UInt16) -> UInt16 {
        for candidate in first..<(first + 50) where canBind(candidate) { return candidate }
        return first
    }

    private static func canBind(_ port: UInt16) -> Bool {
        let fd = socket(AF_INET, SOCK_STREAM, 0)
        guard fd >= 0 else { return false }
        defer { close(fd) }
        var yes: Int32 = 1
        setsockopt(fd, SOL_SOCKET, SO_REUSEADDR, &yes, socklen_t(MemoryLayout<Int32>.size))
        var address = sockaddr_in()
        address.sin_len = UInt8(MemoryLayout<sockaddr_in>.size)
        address.sin_family = sa_family_t(AF_INET)
        address.sin_port = port.bigEndian
        address.sin_addr.s_addr = inet_addr("127.0.0.1")
        return withUnsafePointer(to: &address) {
            $0.withMemoryRebound(to: sockaddr.self, capacity: 1) {
                bind(fd, $0, socklen_t(MemoryLayout<sockaddr_in>.size)) == 0
            }
        }
    }
}

final class AppDelegate: NSObject, NSApplicationDelegate, WKNavigationDelegate, WKUIDelegate {
    private let server = GameServer()
    private var window: NSWindow!
    private var web: WKWebView!
    private let status = NSTextField(wrappingLabelWithString: "Starting the game…")
    private let spinner = NSProgressIndicator()
    private var awake: NSObjectProtocol?

    func applicationDidFinishLaunching(_ note: Notification) {
        NSApp.mainMenu = menu()
        NSApp.appearance = NSAppearance(named: .darkAqua)  // the game is always dark
        let pitch = NSColor(red: 0.043, green: 0.059, blue: 0.078, alpha: 1)

        window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 1360, height: 860),
                          styleMask: [.titled, .closable, .miniaturizable, .resizable],
                          backing: .buffered, defer: false)
        window.title = "Footsim"
        window.backgroundColor = pitch
        window.titlebarAppearsTransparent = true
        window.minSize = NSSize(width: 420, height: 600)
        window.collectionBehavior = [.fullScreenPrimary]
        window.isReleasedWhenClosed = false
        window.center()
        window.setFrameAutosaveName("Game")

        let config = WKWebViewConfiguration()
        config.mediaTypesRequiringUserActionForPlayback = []
        let pad = Pad(for: config)
        web = WKWebView(frame: window.contentView!.bounds, configuration: config)
        pad.feeds(web)
        web.autoresizingMask = [.width, .height]
        web.navigationDelegate = self
        web.uiDelegate = self
        web.underPageBackgroundColor = pitch
        web.isInspectable = true
        web.isHidden = true
        window.contentView!.addSubview(web)

        spinner.style = .spinning
        spinner.startAnimation(nil)
        status.alignment = .center
        status.isSelectable = true
        let stack = NSStackView(views: [spinner, status])
        stack.orientation = .vertical
        stack.spacing = 16
        stack.translatesAutoresizingMaskIntoConstraints = false
        window.contentView!.addSubview(stack)
        NSLayoutConstraint.activate([
            stack.centerXAnchor.constraint(equalTo: window.contentView!.centerXAnchor),
            stack.centerYAnchor.constraint(equalTo: window.contentView!.centerYAnchor),
            stack.widthAnchor.constraint(lessThanOrEqualTo: window.contentView!.widthAnchor, constant: -48),
        ])
        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps: true)

        // Sims and matches run for minutes: don't slow them down when another window is in front.
        awake = ProcessInfo.processInfo.beginActivity(options: .userInitiatedAllowingIdleSystemSleep,
                                                      reason: "A match or a simulation is running")
        do { try server.start() } catch { return fail(error.localizedDescription) }
        server.whenReady { [weak self] failure in
            if let failure { self?.fail(failure) } else { self?.open() }
        }
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ app: NSApplication) -> Bool { true }
    func applicationWillTerminate(_ note: Notification) { server.stop() }

    /// Give the web view the launch's key, then load the game.
    private func open() {
        let cookie = HTTPCookie(properties: [
            .domain: "127.0.0.1", .path: "/", .name: GameServer.cookieName, .value: server.secret,
        ])!
        web.configuration.websiteDataStore.httpCookieStore.setCookie(cookie) { [weak self] in
            guard let self else { return }
            self.web.load(URLRequest(url: self.server.origin, cachePolicy: .reloadIgnoringLocalCacheData))
        }
    }

    private func fail(_ message: String) {
        spinner.stopAnimation(nil)
        spinner.isHidden = true
        status.isHidden = false
        status.stringValue = "The game couldn't start.\n\n" + String(message.suffix(1500))
        web.isHidden = true
    }

    // MARK: The menu

    private func menu() -> NSMenu {
        let bar = NSMenu()
        func add(_ title: String, _ items: [NSMenuItem]) -> NSMenu {
            let holder = NSMenuItem(), menu = NSMenu(title: title)
            items.forEach(menu.addItem)
            holder.submenu = menu
            bar.addItem(holder)
            return menu
        }
        func item(_ title: String, _ action: Selector?, _ key: String = "",
                  _ keys: NSEvent.ModifierFlags = .command) -> NSMenuItem {
            let one = NSMenuItem(title: title, action: action, keyEquivalent: key)
            one.keyEquivalentModifierMask = keys
            return one
        }
        _ = add("Footsim", [
            item("About Footsim", #selector(NSApplication.orderFrontStandardAboutPanel(_:))),
            .separator(),
            item("Show Saves in Finder", #selector(showSaves)),
            .separator(),
            item("Hide Footsim", #selector(NSApplication.hide(_:)), "h"),
            item("Hide Others", #selector(NSApplication.hideOtherApplications(_:)), "h", [.command, .option]),
            .separator(),
            item("Quit Footsim", #selector(NSApplication.terminate(_:)), "q"),
        ])
        _ = add("Edit", [
            item("Undo", Selector(("undo:")), "z"), item("Redo", Selector(("redo:")), "z", [.command, .shift]),
            .separator(),
            item("Cut", #selector(NSText.cut(_:)), "x"), item("Copy", #selector(NSText.copy(_:)), "c"),
            item("Paste", #selector(NSText.paste(_:)), "v"),
            item("Select All", #selector(NSText.selectAll(_:)), "a"),
        ])
        _ = add("View", [
            item("Back", #selector(goBack), "["), item("Forward", #selector(goForward), "]"),
            item("Reload", #selector(reload), "r"),
            .separator(),
            item("Actual Size", #selector(actualSize), "0"), item("Zoom In", #selector(zoomIn), "="),
            item("Zoom Out", #selector(zoomOut), "-"),
            .separator(),
            item("Enter Full Screen", #selector(NSWindow.toggleFullScreen(_:)), "f", [.command, .control]),
        ])
        NSApp.windowsMenu = add("Window", [
            item("Minimize", #selector(NSWindow.performMiniaturize(_:)), "m"),
            item("Zoom", #selector(NSWindow.performZoom(_:))),
            item("Close", #selector(NSWindow.performClose(_:)), "w"),
        ])
        return bar
    }

    @objc private func showSaves() {
        NSWorkspace.shared.activateFileViewerSelecting([GameServer.support.appendingPathComponent("saves")])
    }
    @objc private func goBack() { web.goBack() }
    @objc private func goForward() { web.goForward() }
    @objc private func reload() { web.reload() }
    private static let zoom = "zoom"
    private func zoom(to size: CGFloat) {
        web.pageZoom = min(2, max(0.6, size))
        UserDefaults.standard.set(Double(web.pageZoom), forKey: AppDelegate.zoom)
    }
    @objc private func actualSize() { zoom(to: 1) }
    @objc private func zoomIn() { zoom(to: web.pageZoom + 0.1) }
    @objc private func zoomOut() { zoom(to: web.pageZoom - 0.1) }

    // MARK: WKNavigationDelegate

    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        spinner.stopAnimation(nil)
        spinner.isHidden = true
        status.isHidden = true
        web.isHidden = false
        let size = UserDefaults.standard.double(forKey: AppDelegate.zoom)
        if size > 0 { web.pageZoom = size }
        window.makeFirstResponder(web)
    }

    func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!,
                 withError error: Error) {
        fail(error.localizedDescription)
    }

    func webViewWebContentProcessDidTerminate(_ webView: WKWebView) { web.reload() }

    /// The game's own pages stay in the app; anything else opens in the browser.
    func webView(_ webView: WKWebView, decidePolicyFor action: WKNavigationAction,
                 decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        guard let url = action.request.url else { return decisionHandler(.cancel) }
        if url.host == "127.0.0.1" || url.scheme == "about" || url.scheme == "blob" {
            decisionHandler(.allow)
        } else {
            NSWorkspace.shared.open(url)
            decisionHandler(.cancel)
        }
    }

    // MARK: WKUIDelegate (the pages' alert / confirm / prompt)

    private func ask(_ message: String, cancel: Bool, field: NSTextField? = nil,
                     _ done: @escaping (Bool) -> Void) {
        let alert = NSAlert()
        alert.messageText = message
        alert.addButton(withTitle: "OK")
        if cancel { alert.addButton(withTitle: "Cancel") }
        alert.accessoryView = field
        alert.window.initialFirstResponder = field
        alert.beginSheetModal(for: window) { done($0 == .alertFirstButtonReturn) }
    }

    func webView(_ webView: WKWebView, runJavaScriptAlertPanelWithMessage message: String,
                 initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping () -> Void) {
        ask(message, cancel: false) { _ in completionHandler() }
    }

    func webView(_ webView: WKWebView, runJavaScriptConfirmPanelWithMessage message: String,
                 initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping (Bool) -> Void) {
        ask(message, cancel: true, completionHandler)
    }

    func webView(_ webView: WKWebView, runJavaScriptTextInputPanelWithPrompt prompt: String,
                 defaultText: String?, initiatedByFrame frame: WKFrameInfo,
                 completionHandler: @escaping (String?) -> Void) {
        let field = NSTextField(frame: NSRect(x: 0, y: 0, width: 240, height: 24))
        field.stringValue = defaultText ?? ""
        ask(prompt, cancel: true, field: field) { completionHandler($0 ? field.stringValue : nil) }
    }
}

let app = NSApplication.shared
let delegate = AppDelegate()
app.delegate = delegate
app.setActivationPolicy(.regular)
app.run()
