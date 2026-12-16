import AppKit
import SwiftUI
import UniformTypeIdentifiers

@main
struct AgGozlemUygulamasi: App {
    @NSApplicationDelegateAdaptor(UygulamaTemsilcisi.self) var temsilci

    var body: some Scene {
        WindowGroup("Ağ Gözlem") {
            KokGorunum()
                .frame(minWidth: 1180, minHeight: 760)
        }
        .defaultSize(width: 1440, height: 900)
        .windowToolbarStyle(.unified(showsTitle: true))
    }
}

final class UygulamaTemsilcisi: NSObject, NSApplicationDelegate {
    func applicationDidFinishLaunching(_ notification: Notification) {
        // `swift run` ile başlatıldığında da normal bir uygulama gibi öne gelsin
        NSApp.setActivationPolicy(.regular)
        NSApp.activate(ignoringOtherApps: true)
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }
}

enum Kaynak: String, CaseIterable, Identifiable {
    case kayit, canli
    var id: String { rawValue }
    var ad: String { self == .kayit ? "CICIDS2017 kaydı" : "Canlı laboratuvar" }
}

struct KokGorunum: View {
    @State private var durum: Durum?
    @State private var hata: String?
    @State private var canliBekleniyor = false
    @AppStorage("veriKaynagi") private var kaynakHam =
        ProcessInfo.processInfo.environment["AGGOZLEM_KAYNAK"] ?? Kaynak.kayit.rawValue

    private var kaynak: Kaynak { Kaynak(rawValue: kaynakHam) ?? .kayit }

    var body: some View {
        Group {
            if let durum {
                AnaGorunum(durum: durum)
            } else if canliBekleniyor {
                VStack(spacing: 0) {
                    KaynakSecici().padding(12)
                    CanliKurulumRehberi(yol: canliYolu.path)
                    Spacer()
                }
            } else if let hata {
                ContentUnavailableView {
                    Label("Veri yüklenemedi", systemImage: "exclamationmark.triangle")
                } description: {
                    Text(hata)
                } actions: {
                    Button("Veri dosyası seç…") { dosyaSec() }
                    KaynakSecici()
                }
            } else {
                ProgressView("Veri yükleniyor…")
            }
        }
        .task(id: kaynakHam) { await calistir() }
    }

    private var canliYolu: URL {
        if let e = ProcessInfo.processInfo.environment["AGGOZLEM_CANLI_VERI"] { return URL(fileURLWithPath: e) }
        return FileManager.default.homeDirectoryForCurrentUser
            .appendingPathComponent("Documents/ag-anormallik/data/canli/veri.json")
    }

    private func calistir() async {
        durum = nil
        hata = nil
        canliBekleniyor = false
        guard kaynak == .canli else {
            yukle(adayYollar())
            return
        }
        // Canlı mod: toplayıcının veri dosyasını izle, değiştikçe yeniden yükle.
        var sonDegisim: Date?
        while !Task.isCancelled {
            let ozn = try? FileManager.default.attributesOfItem(atPath: canliYolu.path)
            if let d = ozn?[.modificationDate] as? Date {
                if d != sonDegisim, let veri = try? JSONDecoder().decode(Veri.self, from: Data(contentsOf: canliYolu)) {
                    sonDegisim = d
                    canliBekleniyor = false
                    if let durum, durum.canli { durum.yenile(veri) } else { durum = Durum(veri: veri) }
                }
            } else {
                canliBekleniyor = true
            }
            try? await Task.sleep(for: .seconds(2))
        }
    }

    private func adayYollar() -> [URL] {
        var y: [URL] = []
        if let u = Bundle.main.url(forResource: "veri", withExtension: "json") { y.append(u) }
        if let e = ProcessInfo.processInfo.environment["AGGOZLEM_VERI"] { y.append(URL(fileURLWithPath: e)) }
        y.append(FileManager.default.homeDirectoryForCurrentUser
            .appendingPathComponent("Documents/ag-anormallik/data/processed/uygulama/veri.json"))
        return y
    }

    private func yukle(_ yollar: [URL]) {
        for u in yollar where FileManager.default.fileExists(atPath: u.path) {
            do {
                let v = try JSONDecoder().decode(Veri.self, from: Data(contentsOf: u))
                let d = Durum(veri: v)
                baslangicAyarlari(d)
                durum = d
                return
            } catch {
                hata = "\(u.lastPathComponent) okunamadı: \(error.localizedDescription)"
                return
            }
        }
        hata = "veri.json bulunamadı. Önce `src/uygulama_verisi.py` çalıştırılmalı."
    }

    /// Sunum için açılış ayarları: AGGOZLEM_SAAT=14:05 (yerel), AGGOZLEM_CIHAZ=192.168.10.15,
    /// AGGOZLEM_OYNAT=1 (otomatik oynat), AGGOZLEM_SEKME=0/1/2
    private func baslangicAyarlari(_ d: Durum) {
        let env = ProcessInfo.processInfo.environment
        if let s = env["AGGOZLEM_SAAT"] {
            let p = s.split(separator: ":").compactMap { Int($0) }
            if p.count >= 2 {
                var takvim = Calendar(identifier: .gregorian)
                takvim.timeZone = d.tz
                let gun = takvim.startOfDay(for: d.tarih(0))
                let hedef = gun.addingTimeInterval(Double(p[0] * 3600 + p[1] * 60 + (p.count > 2 ? p[2] : 0)))
                d.git(hedef.timeIntervalSince(d.tarih(0)))
            }
        }
        if env["AGGOZLEM_OYNAT"] == "1" { d.oynatDurdur() }
        if let ip = env["AGGOZLEM_CIHAZ"], let c = d.veri.cihazlar.firstIndex(where: { $0.ip == ip }) {
            d.seciliCihaz = c
        }
    }

    private func dosyaSec() {
        let p = NSOpenPanel()
        p.allowedContentTypes = [.json]
        if p.runModal() == .OK, let u = p.url { hata = nil; yukle([u]) }
    }
}

struct AnaGorunum: View {
    @Bindable var durum: Durum
    @State private var sekme = Int(ProcessInfo.processInfo.environment["AGGOZLEM_SEKME"] ?? "") ?? 0

    var body: some View {
        TabView(selection: $sekme) {
            CanliGorunum(durum: durum)
                .tabItem { Label("Canlı izleme", systemImage: "point.3.connected.trianglepath.dotted") }
                .tag(0)
            if !durum.canli {
                DeneyGorunum(durum: durum)
                    .tabItem { Label("Deney sonuçları", systemImage: "chart.bar.xaxis") }
                    .tag(1)
            }
            HakkindaGorunum(durum: durum)
                .tabItem { Label("Nasıl çalışır?", systemImage: "questionmark.circle") }
                .tag(2)
        }
    }
}

/// Canlı veri dosyası henüz yokken gösterilen kurulum adımları.
struct CanliKurulumRehberi: View {
    let yol: String

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            Label("Canlı veri bekleniyor", systemImage: "antenna.radiowaves.left.and.right")
                .font(.title2.weight(.semibold))
            Text("Uygulama şu dosyayı bekliyor: \(yol)").font(.caption).foregroundStyle(.secondary)
            Adim(no: 1, baslik: "Laboratuvar makinelerini başlatın",
                 metin: "UTM'de lab-sunucu ve lab-istemci çalışıyor olmalı. Adresler değiştiyse: ./lab/kesfet.sh")
            Adim(no: 2, baslik: "Ağı dinlemeye başlayın (şifre ister)",
                 metin: "Proje klasöründe: sudo ./lab/izle.sh")
            Adim(no: 3, baslik: "Toplayıcıyı başlatın",
                 metin: "Proje klasöründe: .venv/bin/python src/canli.py izle — normal trafiği öğrenir; yeterli veri birikince .venv/bin/python src/canli.py egit")
            Text("Dosya oluştuğu anda görünüm kendiliğinden açılır.").font(.caption).foregroundStyle(.secondary)
        }
        .frame(maxWidth: 620, alignment: .leading)
        .padding(30)
    }
}

/// Veri kaynağı seçimi: kaydedilmiş CICIDS2017 günü ya da canlı laboratuvar.
struct KaynakSecici: View {
    @AppStorage("veriKaynagi") private var kaynakHam =
        ProcessInfo.processInfo.environment["AGGOZLEM_KAYNAK"] ?? Kaynak.kayit.rawValue

    var body: some View {
        Picker("Veri kaynağı", selection: $kaynakHam) {
            ForEach(Kaynak.allCases) { k in Text(k.ad).tag(k.rawValue) }
        }
        .pickerStyle(.segmented)
        .labelsHidden()
        .help("Kaydedilmiş CICIDS2017 Cuma gününü yeniden oynat ya da laboratuvar ağını canlı izle")
    }
}
