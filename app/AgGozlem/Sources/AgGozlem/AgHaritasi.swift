import SwiftUI

/// Düğümlerin sabit yerleşimi (0–1 aralığında). İç ağ, etki alanı denetleyicisi
/// merkezde olacak şekilde bir elips üzerinde; güvenlik duvarı ve dış dünya sağda.
private let sabitKonum: [String: CGPoint] = [
    "192.168.10.3": CGPoint(x: 0.27, y: 0.50),
    "192.168.10.50": CGPoint(x: 0.55, y: 0.20),
    "192.168.10.51": CGPoint(x: 0.55, y: 0.80),
    "192.168.10.1": CGPoint(x: 0.64, y: 0.50),
    "172.16.0.1": CGPoint(x: 0.77, y: 0.38),
    "172.16.0.2": CGPoint(x: 0.77, y: 0.64),
    "İnternet": CGPoint(x: 0.92, y: 0.18),
    "205.174.165.73": CGPoint(x: 0.92, y: 0.52),
    "Yayın / çoklu yayın": CGPoint(x: 0.92, y: 0.86),
]

private let istemciler = ["192.168.10.5", "192.168.10.8", "192.168.10.9", "192.168.10.12",
                          "192.168.10.14", "192.168.10.15", "192.168.10.16", "192.168.10.17",
                          "192.168.10.19", "192.168.10.25"]

private func konum(_ ad: String, _ i: Int, _ n: Int) -> CGPoint {
    if let p = sabitKonum[ad] { return p }
    let merkez = sabitKonum["192.168.10.3"]!
    let k = istemciler.firstIndex(of: ad) ?? (istemciler.count + i)
    let toplam = max(istemciler.count, 1)
    let aci = Double.pi * (0.62 + 1.76 * Double(k % toplam) / Double(toplam - 1))
    return CGPoint(x: merkez.x + 0.20 * cos(aci), y: merkez.y - 0.33 * sin(aci))
}

/// CICIDS2017 dışındaki ağlar (canlı laboratuvar) için genel yerleşim:
/// iç ağ cihazları bir çember üzerinde, dış ağ ve yayın düğümleri sağda bir sütunda.
private let genelMerkez = CGPoint(x: 0.38, y: 0.5)

private func cicidsMi(_ d: [Dugum]) -> Bool { d.contains { $0.ad == "192.168.10.3" } }

private func genelKonum(_ dugumler: [Dugum], _ i: Int) -> CGPoint {
    let dis = dugumler.indices.filter { !dugumler[$0].ic }
    if let k = dis.firstIndex(of: i) {
        let n = dis.count
        return CGPoint(x: 0.88, y: n == 1 ? 0.5 : 0.22 + 0.56 * Double(k) / Double(n - 1))
    }
    let ic = dugumler.indices.filter { dugumler[$0].ic }
    let k = ic.firstIndex(of: i) ?? 0, n = max(ic.count, 1)
    if n == 1 { return genelMerkez }
    let aci = 2 * Double.pi * Double(k) / Double(n) + Double.pi / 2
    return CGPoint(x: genelMerkez.x + 0.2 * cos(aci), y: genelMerkez.y - 0.3 * sin(aci))
}

struct AgHaritasi: View {
    @Bindable var durum: Durum

    var body: some View {
        let dugumler = durum.veri.dugumler
        let kenarlar = durum.kenarlar()
        let etkinlik = dugumEtkinligi(kenarlar, n: dugumler.count)
        let durumlar = dugumler.indices.map { durum.dugumDurumu($0) }
        let seciliDugum = durum.seciliCihaz.map { durum.veri.cihazlar[$0].dugum }
        let cicids = cicidsMi(dugumler)

        GeometryReader { geo in
            let alan = geo.size
            let nokta: (Int) -> CGPoint = { i in
                let p = cicids ? konum(dugumler[i].ad, i, dugumler.count) : genelKonum(dugumler, i)
                return CGPoint(x: 40 + p.x * (alan.width - 80), y: 30 + p.y * (alan.height - 70))
            }
            ZStack {
                if cicids { BolgeArkaplani(alan: alan) } else { GenelBolge(alan: alan) }

                TimelineView(.animation(minimumInterval: 1 / 30, paused: !durum.oynuyor)) { zc in
                    let faz = zc.date.timeIntervalSinceReferenceDate
                    Canvas { ctx, _ in
                        for k in kenarlar {
                            ciz(k, ctx: &ctx, a: nokta(k.a), b: nokta(k.b),
                                alarmli: durumlar[k.a].0 == .alarm || durumlar[k.b].0 == .alarm, faz: faz)
                        }
                    }
                }

                ForEach(dugumler.indices, id: \.self) { i in
                    DugumGorunumu(durum: durum, d: i, hal: durumlar[i], etkinlik: etkinlik[i],
                                  secili: seciliDugum == i)
                        .position(nokta(i))
                }
            }
        }
        .clipped()
        .background(Color(nsColor: .textBackgroundColor).opacity(0.35))
        .overlay(alignment: .topLeading) { HaritaBasligi(durum: durum, kenarSayisi: kenarlar.count) }
        .overlay(alignment: .bottomLeading) { HaritaAciklamasi(etiket: durum.etiketleriGoster, turler: durum.veri.meta.turler) }
    }

    private func dugumEtkinligi(_ k: [Kenar], n: Int) -> [Int] {
        var e = Array(repeating: 0, count: n)
        for x in k { e[x.a] += x.baglanti; e[x.b] += x.baglanti }
        return e
    }

    private func ciz(_ k: Kenar, ctx: inout GraphicsContext, a: CGPoint, b: CGPoint, alarmli: Bool, faz: Double) {
        let dx = b.x - a.x, dy = b.y - a.y
        let kontrol = CGPoint(x: (a.x + b.x) / 2 - dy * 0.12, y: (a.y + b.y) / 2 + dx * 0.12)
        var yol = Path()
        yol.move(to: a)
        yol.addQuadCurve(to: b, control: kontrol)
        let kalinlik = 0.7 + 1.7 * log10(1 + Double(k.baglanti))
        let renk: Color
        if durum.etiketleriGoster, k.tur >= 0 {
            renk = Tema.tur(durum.veri.meta.turler[k.tur]).opacity(0.9)
        } else if alarmli {
            renk = Tema.alarm.opacity(0.55)
        } else {
            renk = Color.secondary.opacity(0.28)
        }
        ctx.stroke(yol, with: .color(renk.opacity(0.35)), lineWidth: kalinlik + 2)
        ctx.stroke(yol, with: .color(renk),
                   style: StrokeStyle(lineWidth: kalinlik, lineCap: .round,
                                      dash: durum.oynuyor ? [6, 7] : [], dashPhase: -faz * 18))
    }
}

private struct GenelBolge: View {
    let alan: CGSize

    var body: some View {
        let m = CGPoint(x: 40 + genelMerkez.x * (alan.width - 80), y: 30 + genelMerkez.y * (alan.height - 70))
        let w = 2 * (0.2 * (alan.width - 80) + 60)
        let h = 2 * (0.3 * (alan.height - 70) + 46)
        ZStack {
            Ellipse()
                .fill(Color.accentColor.opacity(0.045))
                .overlay(Ellipse().stroke(Color.accentColor.opacity(0.18), style: StrokeStyle(lineWidth: 1, dash: [4, 4])))
                .frame(width: w, height: h)
                .position(m)
            Text("İÇ AĞ · LABORATUVAR")
                .font(.caption2.weight(.semibold)).foregroundStyle(.tertiary)
                .position(x: m.x, y: min(m.y + h / 2 + 10, alan.height - 8))
            Text("DIŞ / YAYIN")
                .font(.caption2.weight(.semibold)).foregroundStyle(.tertiary)
                .position(x: 40 + 0.88 * (alan.width - 80), y: 14)
        }
    }
}

private struct BolgeArkaplani: View {
    let alan: CGSize

    private func p(_ ad: String) -> CGPoint {
        let k = sabitKonum[ad]!
        return CGPoint(x: 40 + k.x * (alan.width - 80), y: 30 + k.y * (alan.height - 70))
    }

    var body: some View {
        let m = p("192.168.10.3")
        let w = 2 * (0.20 * (alan.width - 80) + 46)
        let h = 2 * (0.33 * (alan.height - 70) + 34)
        ZStack {
            Ellipse()
                .fill(Color.accentColor.opacity(0.045))
                .overlay(Ellipse().stroke(Color.accentColor.opacity(0.18), style: StrokeStyle(lineWidth: 1, dash: [4, 4])))
                .frame(width: w, height: h)
                .position(m)
            Text("İÇ AĞ · 192.168.10.0/24")
                .font(.caption2.weight(.semibold)).foregroundStyle(.tertiary)
                .position(x: m.x, y: m.y + h / 2 + 10)
            Text("DIŞ DÜNYA")
                .font(.caption2.weight(.semibold)).foregroundStyle(.tertiary)
                .position(x: p("İnternet").x, y: 14)
            Rectangle().fill(Color.secondary.opacity(0.12))
                .frame(width: 1, height: alan.height)
                .position(x: (p("172.16.0.1").x + p("İnternet").x) / 2 + 6, y: alan.height / 2)
        }
    }
}

struct DugumGorunumu: View {
    var durum: Durum
    let d: Int
    let hal: (Durumu, Double?)
    let etkinlik: Int
    let secili: Bool

    var body: some View {
        // Canlı modda veri yenilenince eski numaralar geçersiz kalabilir.
        if durum.veri.dugumler.indices.contains(d) { guvenliGovde }
    }

    @ViewBuilder private var guvenliGovde: some View {
        let dugum = durum.veri.dugumler[d]
        let boyut = 18 + 7 * log10(1 + Double(etkinlik))
        let etiket = durum.etiketleriGoster ? durum.dugumEtiketi(d) : nil
        VStack(spacing: 3) {
            ZStack {
                if hal.0 == .alarm { NabizHalkasi(renk: Tema.alarm, boyut: boyut) }
                Circle()
                    .fill(hal.0.renk.gradient)
                    .frame(width: boyut, height: boyut)
                    .overlay(Circle().stroke(secili ? Color.accentColor : .white.opacity(0.7), lineWidth: secili ? 3 : 1))
                    .shadow(color: hal.0.renk.opacity(0.5), radius: hal.0 >= .dikkat ? 6 : 0)
                Image(systemName: ikon(dugum))
                    .font(.system(size: boyut * 0.42, weight: .semibold))
                    .foregroundStyle(.white)
            }
            Text(durum.canli && !dugum.rol.isEmpty ? dugum.rol : durum.kisaAd(dugum.ad))
                .font(.system(size: 10.5, weight: .semibold, design: dugum.ad.first?.isNumber == true ? .monospaced : .default))
                .padding(.horizontal, 4)
                .background(.background.opacity(0.75), in: RoundedRectangle(cornerRadius: 3))
            if let etiket {
                let tur = durum.veri.meta.turler[etiket]
                Text(tur).font(.system(size: 9, weight: .bold)).foregroundStyle(.white)
                    .padding(.horizontal, 5).padding(.vertical, 1)
                    .background(Tema.tur(tur), in: Capsule())
            }
        }
        .contentShape(Rectangle())
        .onTapGesture { sec() }
        .help(ipucu(dugum))
    }

    private func ikon(_ d: Dugum) -> String {
        switch d.ad {
        case "Dış ağ": return "globe"
        case "İnternet": return "globe"
        case "Yayın / çoklu yayın": return "dot.radiowaves.left.and.right"
        case "205.174.165.73": return "exclamationmark.triangle"
        case "192.168.10.3": return "server.rack"
        case "192.168.10.50", "192.168.10.51": return "server.rack"
        case "192.168.10.1", "172.16.0.1", "172.16.0.2": return "shield.lefthalf.filled"
        default:
            if d.rol.localizedCaseInsensitiveContains("sunucu") { return "server.rack" }
            if d.rol.localizedCaseInsensitiveContains("mac") { return "laptopcomputer" }
            return "desktopcomputer"
        }
    }

    private func ipucu(_ d: Dugum) -> String {
        var s = d.ad
        if !d.rol.isEmpty { s += "\n\(d.rol)" }
        s += "\nDurum: \(hal.0.ad)"
        if let p = hal.1 { s += " (normal günün %\(Bicim.sayi(p, 1))'inden daha olağan dışı)" }
        s += "\nSon \(durum.geriBakisDk) dk bağlantı: \(Bicim.tamsayi(etkinlik))"
        return s
    }

    private func sec() {
        let adaylar = durum.dugumCihazlari[d]
        guard !adaylar.isEmpty else { return }
        let p = durum.puanlar(durum.yontem)
        durum.seciliCihaz = adaylar.max { a, b in
            let pa = durum.guncelPencere(cihaz: a, t: durum.zaman).map { p[$0] } ?? -1
            let pb = durum.guncelPencere(cihaz: b, t: durum.zaman).map { p[$0] } ?? -1
            return pa < pb
        }
    }
}

struct NabizHalkasi: View {
    let renk: Color
    let boyut: Double
    @State private var buyu = false

    var body: some View {
        Circle()
            .stroke(renk, lineWidth: 2)
            .frame(width: boyut, height: boyut)
            .scaleEffect(buyu ? 2.1 : 1)
            .opacity(buyu ? 0 : 0.8)
            .onAppear {
                withAnimation(.easeOut(duration: 1.2).repeatForever(autoreverses: false)) { buyu = true }
            }
    }
}

struct HaritaBasligi: View {
    @Bindable var durum: Durum
    let kenarSayisi: Int

    var body: some View {
        HStack(spacing: 10) {
            Label("Ağ haritası", systemImage: "point.3.filled.connected.trianglepath.dotted")
                .font(.headline)
            Text("son")
                .foregroundStyle(.secondary)
            Picker("", selection: $durum.geriBakisDk) {
                Text("1 dk").tag(1); Text("3 dk").tag(3); Text("5 dk").tag(5); Text("15 dk").tag(15)
            }
            .labelsHidden().frame(width: 72)
            Text("içindeki bağlantılar · \(kenarSayisi) bağlantı çifti")
                .foregroundStyle(.secondary)
        }
        .font(.callout)
        .padding(8)
        .background(.regularMaterial, in: RoundedRectangle(cornerRadius: 8))
        .padding(10)
    }
}

struct HaritaAciklamasi: View {
    let etiket: Bool
    let turler: [String]

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            HStack(spacing: 10) {
                ForEach([Durumu.normal, .dikkat, .alarm, .sessiz], id: \.self) { d in
                    HStack(spacing: 4) { Circle().fill(d.renk).frame(width: 9, height: 9); Text(d.ad) }
                }
            }
            HStack(spacing: 10) {
                Text("Daire boyutu ve çizgi kalınlığı: bağlantı sayısı")
                if etiket {
                    ForEach(turler, id: \.self) { t in
                        HStack(spacing: 4) { Capsule().fill(Tema.tur(t)).frame(width: 14, height: 3); Text(t) }
                    }
                }
            }
            .foregroundStyle(.secondary)
        }
        .font(.caption2)
        .padding(8)
        .background(.regularMaterial, in: RoundedRectangle(cornerRadius: 8))
        .padding(10)
    }
}
