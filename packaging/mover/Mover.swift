// The installer: Wemute moves itself into Applications and opens itself.
//
// Double-clicked on the disk image, Wemute does not start there (slow, and updates would belong to
// a copy that disappears). src/wemute/relocate.py hands over to this small native window, which
// copies the app out, checks the copy, opens it and ejects the image. Nothing is downloaded.
// A copy macOS runs from a hidden place (opened in Downloads, say) gets the same window with a button.
//
// Compiled into the app by scripts/build-macos.sh. The moving logic follows ThunderTalk's
// mover/Mover.swift. Checks: --into <folder> [--headless] and --render <folder>, or
// WEMUTE_INSTALL_INTO=<folder>: that copy is not opened and no running app is touched.

import AppKit
import Security
import SwiftUI

let bundleID = "com.wemute.app"
let teamID = "VA85NH6QKH"
let systemIsChinese = (Locale.preferredLanguages.first ?? "").lowercased().hasPrefix("zh")

let words: [String: [String]] = [
    "title": ["Install Wemute", "安装 Wemute"],
    "sub": ["It goes into Applications and opens by itself.", "会放进“应用程序”，装好自动打开。"],
    "install": ["Install", "安装"],
    "later": ["Not now", "暂时不装"],
    "installing": ["Installing Wemute", "正在安装 Wemute"],
    "copying": ["Moving into Applications…", "正在放进“应用程序”…"],
    "checking": ["Checking the copy…", "正在核对文件…"],
    "done": ["Installed", "装好了"],
    "opening": ["Opening Wemute…", "正在打开 Wemute…"],
    "askquit": ["Wemute is open", "Wemute 正开着"],
    "askquit.sub": ["It has to quit before this version can replace it.", "先退出它，才能换成这个版本。"],
    "quitinstall": ["Quit and Install", "退出并安装"],
    "failed": ["Not installed yet", "还没装好"],
    "retry": ["Try Again", "重试"],
    "folder": ["Open Applications", "打开“应用程序”"],
    "quit": ["Quit", "退出"],
    "e.space": ["There is not enough free space on this Mac. Free up about 2 GB, then try again.", "磁盘空间不够。请先腾出约 2 GB，再重试。"],
    "e.trust": ["The copy did not pass its security check. Please download Wemute again.", "文件没有通过安全检查，请重新下载 Wemute。"],
    "e.running": ["Wemute is still open. Quit it, then try again.", "Wemute 还没退出。请先退出它，再重试。"],
    "e.copy": ["Wemute could not be copied into Applications. Try again, or restart the Mac first.", "没能放进“应用程序”。请重试，或者重启 Mac 后再装。"],
    "e.open": ["Wemute is in Applications, but did not open. Open it from there.", "Wemute 已经在“应用程序”里，但没能自动打开。请从那里打开它。"],
]

func say(_ key: String, _ zh: Bool) -> String { (words[key] ?? [key, key])[zh ? 1 : 0] }

enum Trouble: String, Error { case space, trust, copy }
enum Phase: Equatable { case welcome, copying, checking, askQuit, done, failed(String) }

// MARK: - Files

/// Where the app really is: macOS may run a downloaded app from a hidden read-only copy.
func original(_ app: URL) -> URL {
    typealias Resolve = @convention(c) (CFURL, UnsafeMutablePointer<Unmanaged<CFError>?>?) -> Unmanaged<CFURL>?
    guard app.path.contains("/AppTranslocation/"),
          let library = dlopen("/System/Library/Frameworks/Security.framework/Security", RTLD_LAZY),
          let symbol = dlsym(library, "SecTranslocateCreateOriginalPathForURL") else { return app }
    return unsafeBitCast(symbol, to: Resolve.self)(app as CFURL, nil)?.takeRetainedValue() as URL? ?? app
}

/// "/Volumes/Wemute" when the app sits on a read-only image there.
func diskImage(_ app: URL) -> String? {
    let parts = app.pathComponents
    guard parts.count > 3, parts[1] == "Volumes" else { return nil }
    let volume = "/Volumes/" + parts[2]
    let values = try? URL(fileURLWithPath: volume).resourceValues(forKeys: [.volumeIsReadOnlyKey])
    return values?.volumeIsReadOnly == true ? volume : nil
}

/// Signed by our Developer ID team, with every file intact.
func isOurs(_ app: URL) -> Bool {
    var code: SecStaticCode?, need: SecRequirement?
    let rule = "anchor apple generic and identifier \"\(bundleID)\" and certificate leaf[subject.OU] = \"\(teamID)\""
    guard SecStaticCodeCreateWithPath(app as CFURL, [], &code) == errSecSuccess, let code,
          SecRequirementCreateWithString(rule as CFString, [], &need) == errSecSuccess else { return false }
    let flags = SecCSFlags(rawValue: kSecCSStrictValidate | kSecCSCheckNestedCode | kSecCSCheckAllArchitectures)
    return SecStaticCodeCheckValidity(code, flags, need) == errSecSuccess
}

/// The signature's own fingerprint: equal means the same build.
func fingerprint(_ app: URL) -> Data? {
    var code: SecStaticCode?, info: CFDictionary?
    guard SecStaticCodeCreateWithPath(app as CFURL, [], &code) == errSecSuccess, let code,
          SecCodeCopySigningInformation(code, [], &info) == errSecSuccess else { return nil }
    return (info as? [String: Any])?[kSecCodeInfoUnique as String] as? Data
}

func version(_ app: URL) -> String {
    NSDictionary(contentsOf: app.appendingPathComponent("Contents/Info.plist"))?["CFBundleShortVersionString"] as? String ?? "0"
}

func size(_ app: URL) -> Int64 {
    var total: Int64 = 0
    for case let file as URL in FileManager.default.enumerator(at: app, includingPropertiesForKeys: [.fileSizeKey]) ?? .init() {
        total += Int64((try? file.resourceValues(forKeys: [.fileSizeKey]))?.fileSize ?? 0)
    }
    return total
}

final class Count { var bytes: Int64 = 0; let tell: (Int64) -> Void; init(_ tell: @escaping (Int64) -> Void) { self.tell = tell } }

/// A full copy (links, attributes, permissions) that reports the bytes finished so far.
func copy(_ from: URL, _ to: URL, _ tell: @escaping (Int64) -> Void) -> Bool {
    let state = copyfile_state_alloc(), count = Unmanaged.passRetained(Count(tell))
    defer { copyfile_state_free(state); count.release() }
    let step: copyfile_callback_t = { what, stage, _, _, to, context in
        if stage == COPYFILE_ERR { return COPYFILE_QUIT }
        if what == COPYFILE_RECURSE_FILE, stage == COPYFILE_FINISH, let to, let context {
            var info = stat()
            let count = Unmanaged<Count>.fromOpaque(context).takeUnretainedValue()
            if lstat(to, &info) == 0, info.st_mode & S_IFMT == S_IFREG { count.bytes += info.st_size; count.tell(count.bytes) }
        }
        return COPYFILE_CONTINUE
    }
    copyfile_state_set(state, UInt32(COPYFILE_STATE_STATUS_CB), unsafeBitCast(step, to: UnsafeRawPointer.self))
    copyfile_state_set(state, UInt32(COPYFILE_STATE_STATUS_CTX), count.toOpaque())
    return copyfile(from.path, to.path, state, copyfile_flags_t(COPYFILE_ALL | COPYFILE_RECURSIVE | COPYFILE_NOFOLLOW)) == 0
}

// MARK: - The move

@MainActor final class Mover: ObservableObject {
    @Published var phase = Phase.welcome
    @Published var done: Int64 = 0
    @Published var total: Int64 = 0
    let app: URL, image: String?, folder: URL, quiet: Bool, zh: Bool
    private var last = Date.distantPast

    init(app: URL, folder: URL? = nil, zh: Bool = systemIsChinese) {
        self.app = app; self.zh = zh
        image = diskImage(original(app))
        quiet = folder != nil
        let shared = URL(fileURLWithPath: "/Applications")
        // The person's own Applications folder on a Mac where they may not write to the shared one.
        self.folder = folder ?? (FileManager.default.isWritableFile(atPath: shared.path) ? shared
            : FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent("Applications"))
    }

    var target: URL { folder.appendingPathComponent("Wemute.app") }
    var fraction: Double {
        switch phase {
        case .checking, .done: return 1
        default: return total > 0 ? min(1, Double(done) / Double(total)) : 0
        }
    }
    var running: [NSRunningApplication] {
        quiet ? [] : NSRunningApplication.runningApplications(withBundleIdentifier: bundleID).filter { $0.processIdentifier != getpid() }
    }

    func start() async {
        done = 0; phase = .copying
        let app = self.app, target = self.target
        // The same build is there already (the image was opened again): open that one.
        let same = await Task.detached { () -> Bool in
            guard FileManager.default.fileExists(atPath: target.path), let mine = fingerprint(app) else { return false }
            return mine == fingerprint(target) && isOurs(target)
        }.value
        if same {
            if let open = running.first { open.activate(); return leave() }
            return await open()
        }
        if !running.isEmpty { phase = .askQuit; return }
        await place()
    }

    /// The person's own click: Wemute quits the way it does from its menu.
    func quitAndPlace() async {
        done = 0; phase = .copying
        running.forEach { $0.terminate() }
        for _ in 0..<60 where !running.isEmpty { try? await Task.sleep(nanoseconds: 500_000_000) }
        if !running.isEmpty { phase = .failed("e.running"); return }
        await place()
    }

    private func place() async {
        let app = self.app, target = self.target, folder = self.folder
        do {
            try? FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
            // Never an older version over a newer one.
            let newer = await Task.detached { FileManager.default.fileExists(atPath: target.path)
                && version(target).compare(version(app), options: .numeric) == .orderedDescending && isOurs(target) }.value
            if !newer {
                total = await Task.detached { size(app) }.value
                let free = (try? folder.resourceValues(forKeys: [.volumeAvailableCapacityForImportantUsageKey]))?.volumeAvailableCapacityForImportantUsage
                if let free, free > 0, free < total * 2 { throw Trouble.space }
                let staged = folder.appendingPathComponent(".Wemute-installing-\(getpid()).app")
                defer { try? FileManager.default.removeItem(at: staged) }
                let copied = await Task.detached { copy(app, staged) { bytes in
                    Task { @MainActor [weak self] in
                        guard let self, Date().timeIntervalSince(self.last) > 0.03 || bytes >= self.total else { return }
                        self.last = Date(); self.done = max(self.done, bytes)
                    }
                } }.value
                guard copied else { throw Trouble.copy }
                phase = .checking
                guard await Task.detached(operation: { isOurs(staged) }).value else { throw Trouble.trust }
                // macOS asked about the download when it was opened, and the copy is intact: once is enough.
                await Task.detached {
                    let strip = Process()
                    strip.executableURL = URL(fileURLWithPath: "/usr/bin/xattr")
                    strip.arguments = ["-dr", "com.apple.quarantine", staged.path]
                    strip.standardError = FileHandle.nullDevice
                    if (try? strip.run()) != nil { strip.waitUntilExit() }
                }.value
                do {
                    if FileManager.default.fileExists(atPath: target.path) {
                        _ = try FileManager.default.replaceItemAt(target, withItemAt: staged)   // the old one stays if this fails
                    } else { try FileManager.default.moveItem(at: staged, to: target) }
                } catch { throw Trouble.copy }
            }
            await open()
        } catch { phase = .failed("e." + ((error as? Trouble) ?? .copy).rawValue) }
    }

    private func open() async {
        phase = .done
        if quiet { return }
        try? await Task.sleep(nanoseconds: 700_000_000)
        let how = NSWorkspace.OpenConfiguration()
        how.activates = true
        how.createsNewApplicationInstance = true          // this window belongs to the same bundle id
        guard let opened = try? await NSWorkspace.shared.openApplication(at: target, configuration: how) else { phase = .failed("e.open"); return }
        // Stay until Wemute is really on screen, so there is never a moment with nothing there.
        for _ in 0..<300 where !onScreen(opened.processIdentifier) && !opened.isTerminated { try? await Task.sleep(nanoseconds: 100_000_000) }
        if opened.isTerminated { phase = .failed("e.open"); return }
        for window in NSApp.windows {
            await NSAnimationContext.runAnimationGroup { $0.duration = 0.3; window.animator().alphaValue = 0 }
        }
        leave()
    }

    private func onScreen(_ pid: pid_t) -> Bool {
        let all = CGWindowListCopyWindowInfo([.optionOnScreenOnly, .excludeDesktopElements], kCGNullWindowID) as? [[String: Any]] ?? []
        return all.contains { window in
            window[kCGWindowOwnerPID as String] as? pid_t == pid && window[kCGWindowLayer as String] as? Int == 0
                && ((window[kCGWindowBounds as String] as? [String: Any])?["Width"] as? Double ?? 0) > 300
        }
    }

    /// Ends, and ejects the disk image once this program no longer runs from it.
    private func leave() {
        if let image {
            let eject = Process()
            eject.executableURL = URL(fileURLWithPath: "/bin/sh")
            eject.currentDirectoryURL = URL(fileURLWithPath: "/")
            eject.arguments = ["-c", "for i in 1 2 3 4 5 6; do sleep 1; /usr/bin/hdiutil detach \"$0\" >/dev/null 2>&1 && exit; done", image]
            try? eject.run()
        }
        NSApp.terminate(nil)
    }

    /// "Not now": Wemute runs from where it is.
    func stay() {
        setenv("WEMUTE_STAY", "1", 1)
        setenv("PYINSTALLER_RESET_ENVIRONMENT", "1", 1)
        let program = app.appendingPathComponent("Contents/MacOS/Wemute").path
        var arguments: [UnsafeMutablePointer<CChar>?] = [strdup(program), nil]
        execv(program, &arguments)
        NSApp.terminate(nil)
    }
}

// MARK: - The window ("Ice", the colours of qml/Theme.qml)

struct Ice {
    let dark: Bool
    private func pick(_ light: UInt32, _ night: UInt32) -> Color {
        let hex = dark ? night : light
        return Color(red: Double(hex >> 16 & 255) / 255, green: Double(hex >> 8 & 255) / 255, blue: Double(hex & 255) / 255)
    }
    var base: Color { pick(0xF2F5FB, 0x0D1220) }
    var text: Color { pick(0x182033, 0xF1F4FB) }
    var secondary: Color { pick(0x5B6478, 0xA4ADC2) }
    var teal: Color { pick(0x0F8F7E, 0x14AA96) }
    var error: Color { pick(0xD14343, 0xFF8A80) }
    var pill: Color { pick(0xFFFFFF, 0x22283A) }
    var track: Color { dark ? .white.opacity(0.1) : Color(red: 0.12, green: 0.2, blue: 0.43).opacity(0.1) }
    var top: Color { pick(0x3D5CFF, 0x3D5CFF) }
    var bottom: Color { pick(0x2440E8, 0x2440E8) }
    var end: Color { pick(0x6FA8FF, 0x6FA8FF) }
    var glows: [Color] { dark ? [top.opacity(0.3), Color(red: 0.08, green: 0.67, blue: 0.59).opacity(0.2), Color(red: 0.47, green: 0.35, blue: 1).opacity(0.2)]
        : [pick(0xDFE7FF, 0), pick(0xD9F3EF, 0), pick(0xE9E4FF, 0)] }
}

let paneSize = CGSize(width: 460, height: 380)

struct Pill: ButtonStyle {
    let ice: Ice
    var primary = true
    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .font(.system(size: 14, weight: .semibold, design: .rounded))
            .foregroundColor(primary ? .white : ice.text)
            .padding(.horizontal, 22).frame(minWidth: 112, minHeight: 38)
            .background(RoundedRectangle(cornerRadius: 13, style: .continuous)
                .fill(primary ? AnyShapeStyle(LinearGradient(colors: [ice.top, ice.bottom], startPoint: .top, endPoint: .bottom)) : AnyShapeStyle(ice.pill)))
            .shadow(color: primary ? ice.bottom.opacity(0.3) : .black.opacity(0.08), radius: primary ? 9 : 3, y: primary ? 5 : 1)
            .scaleEffect(configuration.isPressed ? 0.97 : 1).opacity(configuration.isPressed ? 0.85 : 1)
            .animation(.easeOut(duration: 0.12), value: configuration.isPressed)
            .contentShape(Rectangle())
    }
}

struct Tick: Shape {
    func path(in r: CGRect) -> Path {
        var path = Path()
        path.move(to: CGPoint(x: r.minX + r.width * 0.12, y: r.midY))
        path.addLine(to: CGPoint(x: r.minX + r.width * 0.4, y: r.maxY - r.height * 0.2))
        path.addLine(to: CGPoint(x: r.maxX - r.width * 0.08, y: r.minY + r.height * 0.16))
        return path
    }
}

struct Pane: View {
    @ObservedObject var it: Mover
    @State private var breathe = false
    @Environment(\.colorScheme) private var scheme
    @Environment(\.accessibilityReduceMotion) private var still

    private var ice: Ice { Ice(dark: scheme == .dark) }
    private var done: Bool { it.phase == .done }
    private var working: Bool { it.phase == .copying || it.phase == .checking }
    private func w(_ key: String) -> String { say(key, it.zh) }

    private var title: String {
        switch it.phase {
        case .welcome: return w("title")
        case .copying, .checking: return w("installing")
        case .askQuit: return w("askquit")
        case .done: return w("done")
        case .failed: return w("failed")
        }
    }
    private var line: String {
        switch it.phase {
        case .welcome: return w("sub")
        case .copying: return w("copying")
        case .checking: return w("checking")
        case .askQuit: return w("askquit.sub")
        case .done: return w("opening")
        case .failed(let key): return w(key)
        }
    }

    var body: some View {
        ZStack {
            ice.base
            RadialGradient(colors: [ice.glows[0], .clear], center: .topLeading, startRadius: 0, endRadius: 320)
            RadialGradient(colors: [ice.glows[1], .clear], center: .topTrailing, startRadius: 0, endRadius: 280)
            RadialGradient(colors: [ice.glows[2], .clear], center: .bottom, startRadius: 0, endRadius: 300)
            VStack(spacing: 0) {
                Image(nsImage: NSApp.applicationIconImage).resizable().frame(width: 124, height: 124)
                    .shadow(color: ice.top.opacity(working ? (breathe ? 0.5 : 0.18) : 0.22), radius: working && breathe ? 26 : 16, y: 8)
                    .overlay(badge, alignment: .bottomTrailing)
                    .accessibilityHidden(true)
                Text(title).font(.system(size: 24, weight: .bold, design: .rounded)).foregroundColor(ice.text)
                    .id(title).transition(.opacity).padding(.top, 14)
                Text(line).font(.system(size: 13.5, weight: .medium, design: .rounded))
                    .foregroundColor({ if case .failed = it.phase { return ice.error }; return ice.secondary }())
                    .multilineTextAlignment(.center).lineSpacing(3).frame(maxWidth: 360)
                    .fixedSize(horizontal: false, vertical: true)
                    .id(line).transition(.opacity).padding(.top, 7)
                controls.frame(height: 40).padding(.top, 22)
            }
            .padding(.top, 14)
        }
        .frame(width: paneSize.width, height: paneSize.height)
        .animation(.easeInOut(duration: 0.25), value: it.phase)
        .onAppear { if !still { withAnimation(.easeInOut(duration: 1.3).repeatForever(autoreverses: true)) { breathe = true } } }
    }

    private var badge: some View {
        ZStack {
            Circle().fill(ice.teal).overlay(Circle().strokeBorder(ice.base, lineWidth: 3))
            Tick().trim(from: 0, to: done ? 1 : 0)
                .stroke(Color.white, style: StrokeStyle(lineWidth: 3, lineCap: .round, lineJoin: .round)).padding(11)
                .animation(still ? nil : .easeOut(duration: 0.3).delay(0.2), value: done)
        }
        .frame(width: 40, height: 40).scaleEffect(done ? 1 : 0.2).opacity(done ? 1 : 0).offset(x: 3, y: 3)
        .animation(still ? nil : .spring(response: 0.4, dampingFraction: 0.66), value: done)
    }

    @ViewBuilder private var controls: some View {
        switch it.phase {
        case .welcome:
            HStack(spacing: 10) {
                Button(w("later")) { it.stay() }.buttonStyle(Pill(ice: ice, primary: false))
                Button(w("install")) { Task { await it.start() } }.buttonStyle(Pill(ice: ice)).keyboardShortcut(.defaultAction)
            }
        case .copying, .checking, .done:
            ZStack(alignment: .leading) {
                Capsule().fill(ice.track)
                Capsule().fill(LinearGradient(colors: done ? [ice.teal, ice.teal] : [ice.top, ice.end], startPoint: .leading, endPoint: .trailing))
                    .frame(width: max(8, 280 * it.fraction)).animation(.linear(duration: 0.15), value: it.fraction)
            }
            .frame(width: 280, height: 8)
            .accessibilityElement().accessibilityLabel(line).accessibilityValue("\(Int(it.fraction * 100))%")
        case .askQuit:
            HStack(spacing: 10) {
                Button(w("later")) { NSApp.terminate(nil) }.buttonStyle(Pill(ice: ice, primary: false))
                Button(w("quitinstall")) { Task { await it.quitAndPlace() } }.buttonStyle(Pill(ice: ice)).keyboardShortcut(.defaultAction)
            }
        case .failed:
            HStack(spacing: 10) {
                Button(w("folder")) { NSWorkspace.shared.open(it.folder) }.buttonStyle(Pill(ice: ice, primary: false))
                Button(w("retry")) { Task { await it.start() } }.buttonStyle(Pill(ice: ice)).keyboardShortcut(.defaultAction)
            }
        }
    }
}

@MainActor func makeWindow(_ it: Mover) -> NSWindow {
    let window = NSWindow(contentRect: NSRect(origin: .zero, size: paneSize),
                          styleMask: [.titled, .closable, .fullSizeContentView], backing: .buffered, defer: false)
    window.title = "Wemute"
    window.titlebarAppearsTransparent = true
    window.titleVisibility = .hidden
    window.isMovableByWindowBackground = true
    window.standardWindowButton(.miniaturizeButton)?.isHidden = true
    window.standardWindowButton(.zoomButton)?.isHidden = true
    window.isReleasedWhenClosed = false
    let host = NSHostingView(rootView: Pane(it: it).ignoresSafeArea())
    host.sizingOptions = []
    window.contentView = host
    window.setContentSize(paneSize)
    return window
}

// MARK: - Entry

final class Delegate: NSObject, NSApplicationDelegate {
    var begin: @MainActor () -> Void = {}
    @MainActor func applicationDidFinishLaunching(_ notification: Notification) { begin() }
    func applicationShouldTerminateAfterLastWindowClosed(_ app: NSApplication) -> Bool { true }
}

@main struct Main {
    @MainActor static func main() {
        let arguments = CommandLine.arguments
        func value(_ flag: String) -> String? {
            arguments.firstIndex(of: flag).flatMap { $0 + 1 < arguments.count ? arguments[$0 + 1] : nil }
        }
        let source = value("--app").map { URL(fileURLWithPath: $0) } ?? Bundle.main.bundleURL
        let test = value("--into") ?? ProcessInfo.processInfo.environment["WEMUTE_INSTALL_INTO"]
        let into = test.map { URL(fileURLWithPath: $0) }
        let app = NSApplication.shared, delegate = Delegate()
        app.delegate = delegate
        if value("--app") != nil { app.applicationIconImage = NSWorkspace.shared.icon(forFile: source.path) }
        app.setActivationPolicy(into != nil || value("--render") != nil ? .prohibited : .regular)
        delegate.begin = {
            if let into {
                Task {
                    let it = Mover(app: source, folder: into)
                    print("image:", it.image ?? "none")
                    await it.start()
                    print(it.phase == .done ? "installed \(version(it.target)) \(it.done)/\(it.total)" : "\(it.phase)")
                    exit(it.phase == .done ? 0 : 1)
                }
            } else if let folder = value("--render") {
                Task { await render(folder, source); exit(0) }
            } else {
                let it = Mover(app: source)
                let window = makeWindow(it)
                window.center()
                window.makeKeyAndOrderFront(nil)
                NSApp.activate(ignoringOtherApps: true)
                // On the disk image the double-click was the request; anywhere else there is a button.
                if it.image != nil { it.phase = .copying; Task { await it.start() } }
            }
        }
        let menu = NSMenu(), item = NSMenuItem(), sub = NSMenu()
        sub.addItem(withTitle: say("quit", systemIsChinese), action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
        item.submenu = sub
        menu.addItem(item)
        app.mainMenu = menu
        withExtendedLifetime(delegate) { app.run() }
    }
}

/// Pictures of every state, without touching anything.
@MainActor func render(_ folder: String, _ app: URL) async {
    let phases: [(String, Phase)] = [("1-welcome", .welcome), ("2-copying", .copying), ("3-running", .askQuit), ("4-failed", .failed("e.copy")), ("5-done", .done)]
    for (zh, dark) in [(true, false), (false, true)] {
        for (name, phase) in phases {
            let it = Mover(app: app, folder: URL(fileURLWithPath: folder), zh: zh)
            it.phase = phase; it.total = 100; it.done = 62
            let window = makeWindow(it)
            window.appearance = NSAppearance(named: dark ? .darkAqua : .aqua)
            window.layoutIfNeeded()
            try? await Task.sleep(nanoseconds: 700_000_000)
            guard let view = window.contentView, let picture = view.bitmapImageRepForCachingDisplay(in: view.bounds) else { continue }
            view.cacheDisplay(in: view.bounds, to: picture)
            try? picture.representation(using: .png, properties: [:])?.write(to: URL(fileURLWithPath: "\(folder)/\(zh ? "zh" : "en")-\(name).png"))
        }
    }
}
