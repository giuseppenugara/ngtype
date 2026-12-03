// Ngtype – finestra nativa per macOS.
// Avvia server.py (dentro l'app), mostra l'interfaccia in una WKWebView,
// salva i PDF senza passare dalla finestra di stampa e spegne il motore quando chiudi.
import Cocoa
import UniformTypeIdentifiers
import WebKit

final class AppDelegate: NSObject, NSApplicationDelegate, WKUIDelegate, WKNavigationDelegate, WKScriptMessageHandler, NSWindowDelegate {
    var window: NSWindow!
    var webView: WKWebView!
    var server: Process?
    let versoServer = Pipe()
    let daServer = Pipe()
    var porta = 0
    var chiusuraInCorso = false
    var pdfInCorso: (url: URL, nome: String)?
    var urlApp: URL { URL(string: "http://127.0.0.1:\(porta)/")! }

    func applicationDidFinishLaunching(_ notification: Notification) {
        signal(SIGPIPE, SIG_IGN)
        costruisciMenu()
        costruisciFinestra()
        DispatchQueue.global().async {
            let ok = self.avviaServer()
            DispatchQueue.main.async {
                if ok { self.webView.load(URLRequest(url: self.urlApp)) }
                else {
                    self.avviso("Ngtype non parte",
                                "Non riesco ad avviare il motore dell'app. Controlla che Python 3 sia installato (nel Terminale: xcode-select --install) e guarda il file ~/Library/Logs/Ngtype.log.")
                    NSApp.terminate(nil)
                }
            }
        }
    }

    // MARK: motore Python
    func trovaPython() -> String? {
        let candidati = ["/opt/homebrew/bin/python3", "/usr/local/bin/python3",
                         "/Library/Frameworks/Python.framework/Versions/Current/bin/python3", "/usr/bin/python3"]
        return candidati.first { FileManager.default.isExecutableFile(atPath: $0) }
    }

    /// Dove sta il database: la cartella scritta da crea-app.sh (accanto ai sorgenti, come KDP Book Creator).
    func cartellaDati() -> String {
        // La cartella scritta nell'app da crea-app.sh, se esiste su questo Mac (o se si può crearla);
        // altrimenti (app copiata su un altro Mac) Documenti/Ngtype/database.
        let fm = FileManager.default
        if let d = Bundle.main.object(forInfoDictionaryKey: "NgtypeDati") as? String, !d.isEmpty {
            var cartella: ObjCBool = false
            if fm.fileExists(atPath: d, isDirectory: &cartella), cartella.boolValue { return d }
            let su = (d as NSString).deletingLastPathComponent
            if fm.fileExists(atPath: su, isDirectory: &cartella), cartella.boolValue, fm.isWritableFile(atPath: su) { return d }
        }
        let documenti = fm.urls(for: .documentDirectory, in: .userDomainMask).first
            ?? fm.homeDirectoryForCurrentUser.appendingPathComponent("Documents")
        return documenti.appendingPathComponent("Ngtype/database").path
    }

    @objc func mostraDatabase(_ sender: Any?) {
        let cartella = URL(fileURLWithPath: cartellaDati())
        let db = cartella.appendingPathComponent("ngtype.db")
        if FileManager.default.fileExists(atPath: db.path) {
            NSWorkspace.shared.activateFileViewerSelecting([db])
        } else {
            NSWorkspace.shared.open(cartella)
        }
    }

    func avviaServer() -> Bool {
        guard let py = trovaPython(),
              let script = Bundle.main.path(forResource: "server", ofType: "py", inDirectory: "app") else { return false }
        let logURL = FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent("Library/Logs/Ngtype.log")
        if !FileManager.default.fileExists(atPath: logURL.path) { FileManager.default.createFile(atPath: logURL.path, contents: nil) }
        let log = try? FileHandle(forWritingTo: logURL)
        log?.seekToEndOfFile()

        let p = Process()
        p.executableURL = URL(fileURLWithPath: py)
        p.arguments = ["-I", "-B", "-X", "utf8", script, "--app"]
        var env = ProcessInfo.processInfo.environment
        env["PYTHONUTF8"] = "1"
        env["NGTYPE_DATI"] = cartellaDati()
        p.environment = env
        p.standardInput = versoServer
        p.standardOutput = daServer
        p.standardError = log
        do { try p.run() } catch { return false }
        server = p

        // la prima riga del motore è "PORTA 12345"
        var letto = Data()
        let limite = Date().addingTimeInterval(15)
        while Date() < limite, p.isRunning {
            let d = daServer.fileHandleForReading.availableData
            if d.isEmpty { break }
            letto.append(d)
            if let riga = String(data: letto, encoding: .utf8), let fine = riga.firstIndex(of: "\n") {
                let parti = riga[..<fine].split(separator: " ")
                if parti.count == 2, parti[0] == "PORTA", let n = Int(parti[1]) { porta = n; return true }
                return false
            }
        }
        return false
    }

    func fermaServer() {
        guard let p = server, p.isRunning else { return }
        try? versoServer.fileHandleForWriting.close()     // il motore chiude il database ed esce
        for _ in 0..<20 where p.isRunning { Thread.sleep(forTimeInterval: 0.1) }
        if p.isRunning { p.terminate() }
    }

    // MARK: finestra
    func costruisciFinestra() {
        let conf = WKWebViewConfiguration()
        conf.websiteDataStore = .nonPersistent()
        conf.userContentController.add(self, name: "ngtype")
        webView = WKWebView(frame: .zero, configuration: conf)
        webView.uiDelegate = self
        webView.navigationDelegate = self
        webView.setValue(false, forKey: "drawsBackground")

        window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 1240, height: 820),
                          styleMask: [.titled, .closable, .miniaturizable, .resizable],
                          backing: .buffered, defer: false)
        window.title = "Ngtype"
        window.minSize = NSSize(width: 640, height: 460)
        window.backgroundColor = NSColor(srgbRed: 0x14 / 255, green: 0x15 / 255, blue: 0x17 / 255, alpha: 1)
        window.titlebarAppearsTransparent = true
        window.appearance = NSAppearance(named: .darkAqua)
        window.contentView = webView
        window.delegate = self
        window.center()
        window.setFrameAutosaveName("NgtypeFinestra")
        window.collectionBehavior.insert(.fullScreenPrimary)
        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps: true)
    }

    // la finestra mostra solo la pagina dell'app
    func webView(_ webView: WKWebView, decidePolicyFor action: WKNavigationAction,
                 decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        let u = action.request.url
        let nostra = u?.scheme == "http" && u?.host == "127.0.0.1" && u?.port == porta && porta > 0
        decisionHandler(nostra ? .allow : .cancel)
    }

    func webView(_ webView: WKWebView, runJavaScriptAlertPanelWithMessage message: String,
                 initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping () -> Void) {
        avviso("Ngtype", message); completionHandler()
    }

    // MARK: PDF
    func userContentController(_ uc: WKUserContentController, didReceive message: WKScriptMessage) {
        guard message.frameInfo.isMainFrame, let j = message.body as? [String: Any] else { return }
        if j["op"] as? String == "salvaFile" { salvaFile(j); return }
        guard j["op"] as? String == "pdf" else { return }
        let nome = (j["nome"] as? String) ?? "Ngtype.pdf"
        let formato = (j["formato"] as? String) ?? "A4"
        let pannello = NSSavePanel()
        pannello.allowedContentTypes = [.pdf]
        pannello.nameFieldStringValue = nome
        pannello.canCreateDirectories = true
        pannello.prompt = "Salva PDF"
        pannello.beginSheetModal(for: window) { r in
            guard r == .OK, let url = pannello.url else { return }
            // il pannello si chiude prima che parta la stampa
            DispatchQueue.main.async { self.creaPdf(url, formato: formato) }
        }
    }

    /// Backup: la pagina passa il testo, qui si sceglie dove salvarlo.
    func salvaFile(_ j: [String: Any]) {
        guard let testo = j["testo"] as? String else { return }
        let pannello = NSSavePanel()
        pannello.nameFieldStringValue = (j["nome"] as? String) ?? "Ngtype backup.ngtype"
        pannello.canCreateDirectories = true
        pannello.prompt = "Salva backup"
        pannello.beginSheetModal(for: window) { r in
            guard r == .OK, let url = pannello.url else { return }
            let ok = (try? Data(testo.utf8).write(to: url, options: .atomic)) != nil
            self.webView.callAsyncJavaScript("fileSalvato(ok, msg)", arguments: ["ok": ok, "msg": ok ? url.lastPathComponent : "non riesco a scrivere il file."], in: nil, in: .page) { _ in }
        }
    }

    // «Importa backup…»: il campo file della pagina apre il pannello del Mac
    func webView(_ webView: WKWebView, runOpenPanelWith parameters: WKOpenPanelParameters,
                 initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping ([URL]?) -> Void) {
        let pannello = NSOpenPanel()
        pannello.allowsMultipleSelection = false
        pannello.canChooseDirectories = false
        pannello.canChooseFiles = true
        pannello.prompt = "Importa"
        pannello.beginSheetModal(for: window) { r in completionHandler(r == .OK ? pannello.urls : nil) }
    }

    func creaPdf(_ url: URL, formato: String) {
        let mm = 72.0 / 25.4
        let (larghezza, altezza, vert, oriz): (Double, Double, Double, Double) = {
            switch formato {
            case "A5": return (148 * mm, 210 * mm, 16 * mm, 15 * mm)
            case "Letter": return (612, 792, 22 * mm, 20 * mm)
            default: return (210 * mm, 297 * mm, 22 * mm, 20 * mm)
            }
        }()
        let info = NSPrintInfo()
        info.paperSize = NSSize(width: larghezza, height: altezza)
        info.orientation = .portrait
        info.topMargin = vert; info.bottomMargin = vert
        info.leftMargin = oriz; info.rightMargin = oriz
        info.horizontalPagination = .fit
        info.verticalPagination = .automatic
        info.isHorizontallyCentered = false
        info.isVerticallyCentered = false
        info.jobDisposition = .save
        info.dictionary()[NSPrintInfo.AttributeKey.jobSavingURL] = url
        try? FileManager.default.removeItem(at: url)   // il pannello ha già chiesto se sostituirlo

        let op = webView.printOperation(with: info)
        op.showsPrintPanel = false
        op.showsProgressPanel = true
        op.view?.frame = webView.bounds
        pdfInCorso = (url, url.lastPathComponent)
        op.runModal(for: window, delegate: self, didRun: #selector(stampaFinita(_:success:contextInfo:)), contextInfo: nil)
    }

    @objc func stampaFinita(_ op: NSPrintOperation, success: Bool, contextInfo: UnsafeMutableRawPointer?) {
        guard let pdf = pdfInCorso else { return }
        pdfInCorso = nil
        let ok = success && FileManager.default.fileExists(atPath: pdf.url.path)
        let msg = ok ? pdf.nome : "qualcosa è andato storto durante la creazione."
        webView.callAsyncJavaScript("pdfFatto(ok, msg)", arguments: ["ok": ok, "msg": msg], in: nil, in: .page) { _ in }
        if ok { NSWorkspace.shared.activateFileViewerSelecting([pdf.url]) }
    }

    // MARK: chiusura: prima si salva quello che hai scritto
    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }

    func applicationShouldTerminate(_ sender: NSApplication) -> NSApplication.TerminateReply {
        if chiusuraInCorso || porta == 0 { return .terminateNow }
        chiusuraInCorso = true
        var risposto = false
        let rispondi = {
            if risposto { return }
            risposto = true
            NSApp.reply(toApplicationShouldTerminate: true)
        }
        webView.callAsyncJavaScript("if (window.salvaOra) await window.salvaOra(); return true;", arguments: [:], in: nil, in: .page) { _ in
            rispondi()
        }
        DispatchQueue.main.asyncAfter(deadline: .now() + 4) { rispondi() }
        return .terminateLater
    }

    func windowShouldClose(_ sender: NSWindow) -> Bool {
        NSApp.terminate(nil)
        return false
    }

    func applicationWillTerminate(_ notification: Notification) { fermaServer() }

    func applicationShouldHandleReopen(_ sender: NSApplication, hasVisibleWindows flag: Bool) -> Bool {
        window.makeKeyAndOrderFront(nil); return true
    }

    func avviso(_ titolo: String, _ testo: String) {
        let a = NSAlert(); a.messageText = titolo; a.informativeText = testo; a.runModal()
    }

    // MARK: menu (serve per ⌘Z, ⌘C, ⌘V nel foglio)
    func costruisciMenu() {
        let barra = NSMenu()
        func voce(_ menu: NSMenu, _ titolo: String, _ azione: Selector?, _ tasto: String, _ mod: NSEvent.ModifierFlags = .command) {
            let v = NSMenuItem(title: titolo, action: azione, keyEquivalent: tasto)
            v.keyEquivalentModifierMask = mod
            menu.addItem(v)
        }
        let app = NSMenu()
        voce(app, "Informazioni su Ngtype", #selector(NSApplication.orderFrontStandardAboutPanel(_:)), "")
        app.addItem(.separator())
        voce(app, "Mostra il database nel Finder", #selector(mostraDatabase(_:)), "")
        app.addItem(.separator())
        voce(app, "Nascondi Ngtype", #selector(NSApplication.hide(_:)), "h")
        voce(app, "Nascondi altre", #selector(NSApplication.hideOtherApplications(_:)), "h", [.command, .option])
        app.addItem(.separator())
        voce(app, "Esci da Ngtype", #selector(NSApplication.terminate(_:)), "q")

        let modifica = NSMenu(title: "Modifica")
        voce(modifica, "Annulla", Selector(("undo:")), "z")
        voce(modifica, "Ripristina", Selector(("redo:")), "z", [.command, .shift])
        modifica.addItem(.separator())
        voce(modifica, "Taglia", #selector(NSText.cut(_:)), "x")
        voce(modifica, "Copia", #selector(NSText.copy(_:)), "c")
        voce(modifica, "Incolla", #selector(NSText.paste(_:)), "v")
        voce(modifica, "Seleziona tutto", #selector(NSText.selectAll(_:)), "a")

        let vista = NSMenu(title: "Vista")
        voce(vista, "Schermo intero", #selector(NSWindow.toggleFullScreen(_:)), "f", [.command, .control])

        let finestra = NSMenu(title: "Finestra")
        voce(finestra, "Riduci nel Dock", #selector(NSWindow.performMiniaturize(_:)), "m")
        voce(finestra, "Ridimensiona", #selector(NSWindow.performZoom(_:)), "")
        voce(finestra, "Chiudi", #selector(NSWindow.performClose(_:)), "w")

        for (titolo, sotto) in [("Ngtype", app), ("Modifica", modifica), ("Vista", vista), ("Finestra", finestra)] {
            let v = NSMenuItem(title: titolo, action: nil, keyEquivalent: "")
            v.submenu = sotto
            barra.addItem(v)
        }
        NSApp.mainMenu = barra
        NSApp.windowsMenu = finestra
    }
}

let app = NSApplication.shared
let delegato = AppDelegate()
app.delegate = delegato
app.setActivationPolicy(.regular)
app.run()
