import AppKit

final class Launcher: NSObject, NSApplicationDelegate {
    let root = Bundle.main.bundleURL.deletingLastPathComponent()
    var quitting = false
    var started = false

    func launch(_ name: String, _ completion: @escaping (Bool, String) -> Void) {
        let task = Process()
        let pipe = Pipe()
        task.executableURL = root.appendingPathComponent(name + ".command")
        task.currentDirectoryURL = root
        task.standardError = pipe
        task.standardOutput = FileHandle.nullDevice
        task.terminationHandler = { process in
            let data = pipe.fileHandleForReading.readDataToEndOfFile()
            let detail = String(data:data,encoding:.utf8) ?? ""
            DispatchQueue.main.async { completion(process.terminationStatus == 0, detail) }
        }
        do { try task.run() } catch { completion(false,error.localizedDescription) }
    }
    @objc func openBrowser() {
        launch("start") { ok, detail in
            if ok { self.started = true; return }
            let alert = NSAlert()
            alert.messageText = "Agora couldn’t open"
            alert.informativeText = detail + "\nKeep the app in its Agora folder and run setup.command."
            alert.runModal()
            NSApp.terminate(nil)
        }
    }
    func applicationDidFinishLaunching(_ notification: Notification) {
        let bar = NSMenu()
        let app = NSMenu()
        let menu = bar.addItem(withTitle:"Agora",action:nil,keyEquivalent:"")
        menu.submenu = app
        app.addItem(withTitle:"Open Agora",action:#selector(openBrowser),keyEquivalent:"o").target = self
        app.addItem(.separator())
        app.addItem(withTitle:"Quit Agora",action:#selector(NSApplication.terminate(_:)),keyEquivalent:"q")
        NSApp.mainMenu = bar
        openBrowser()
        Timer.scheduledTimer(withTimeInterval: 8, repeats:true) { _ in
            if self.started && !FileManager.default.fileExists(atPath:self.root.appendingPathComponent(".agora/server.pid").path) {
                NSApp.terminate(nil)
            }
        }
    }
    func applicationShouldHandleReopen(_ sender: NSApplication, hasVisibleWindows flag: Bool) -> Bool {
        openBrowser()
        return true
    }
    func applicationShouldTerminate(_ sender: NSApplication) -> NSApplication.TerminateReply {
        if !started || quitting { return .terminateNow }
        quitting = true
        launch("stop") { _,_ in sender.reply(toApplicationShouldTerminate:true) }
        return .terminateLater
    }
}
let app = NSApplication.shared
let delegate = Launcher()
app.delegate = delegate
app.setActivationPolicy(.regular)
app.run()
