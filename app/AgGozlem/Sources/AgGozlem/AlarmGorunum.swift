import Charts
import SwiftUI

// MARK: - Alarm akışı

struct AlarmAkisi: View {
    @Bindable var durum: Durum

    var body: some View {
        let liste = Array(durum.gecmisAlarmlar.prefix(400))
        VStack(spacing: 0) {
            HStack {
                Label("Alarmlar", systemImage: "bell.badge")
                    .font(.headline)
                Spacer()
                Text(durum.yontem.ad)
                    .font(.caption.weight(.semibold))
                    .padding(.horizontal, 7).padding(.vertical, 2)
                    .background(durum.yontem.renk.opacity(0.18), in: Capsule())
            }
            .padding(.horizontal, 12).padding(.vertical, 9)
            Divider()
            if liste.isEmpty {
                ContentUnavailableView("Henüz alarm yok", systemImage: "checkmark.shield",
                                       description: Text(durum.canli
                                           ? (durum.veri.meta.canli?.model == true
                                              ? "Eşiği aşan bir sapma olursa burada görünecek."
                                              : "Öğrenme modunda alarm üretilmez; model eğitilince izleme başlar.")
                                           : "Oynat düğmesine basın veya zaman çizelgesinde ileri gidin."))
            } else {
                List(liste, selection: Binding(get: { durum.seciliAlarm }, set: { a in
                    durum.seciliAlarm = a
                    if let a { durum.seciliCihaz = a.cihaz; durum.seciliAlarm = a }
                })) { a in
                    AlarmSatiri(durum: durum, alarm: a).tag(a)
                }
                .listStyle(.inset)
            }
        }
    }
}

struct AlarmSatiri: View {
    var durum: Durum
    let alarm: Alarm

    var body: some View {
        // Canlı modda veri yenilenince eski numaralar geçersiz kalabilir.
        if durum.veri.cihazlar.indices.contains(alarm.cihaz) { guvenliGovde }
    }

    @ViewBuilder private var guvenliGovde: some View {
        let cihaz = durum.veri.cihazlar[alarm.cihaz]
        let devamEdiyor = Double(alarm.son) > durum.zaman
        VStack(alignment: .leading, spacing: 3) {
            HStack(spacing: 6) {
                Circle().fill(Tema.alarm).frame(width: 7, height: 7)
                    .opacity(devamEdiyor ? 1 : 0.45)
                Text(durum.saat(Double(alarm.bas)))
                    .font(.system(.callout, design: .monospaced).weight(.semibold))
                Text(cihaz.ip).font(.system(.callout, design: .monospaced))
                Spacer()
                if durum.etiketleriGoster { EtiketCipi(durum: durum, alarm: alarm) }
            }
            HStack(spacing: 8) {
                Text(cihaz.rol.isEmpty ? "Bilinmeyen rol" : cihaz.rol).lineLimit(1)
                Spacer()
                Text(devamEdiyor ? "sürüyor" : Bicim.sure(alarm.son - alarm.bas))
                Text("tepe %\(Bicim.sayi(alarm.tepe, 1))")
                    .monospacedDigit()
            }
            .font(.caption)
            .foregroundStyle(.secondary)
        }
        .padding(.vertical, 2)
    }
}

struct EtiketCipi: View {
    var durum: Durum
    let alarm: Alarm

    var body: some View {
        if let t = alarm.baskinTur {
            let ad = durum.veri.meta.turler[t]
            Label(ad, systemImage: "checkmark")
                .font(.caption2.weight(.bold))
                .foregroundStyle(.white)
                .padding(.horizontal, 6).padding(.vertical, 2)
                .background(Tema.tur(ad), in: Capsule())
                .help("Gerçek etikete göre bu alarm \(ad) saldırısına denk geliyor.")
        } else {
            Text("etiket yok")
                .font(.caption2.weight(.semibold))
                .foregroundStyle(Tema.dikkat)
                .padding(.horizontal, 6).padding(.vertical, 2)
                .background(Tema.dikkat.opacity(0.14), in: Capsule())
                .help("Bu süre için saldırı etiketi yok: yanlış alarm olabilir ya da etiketlerde eksik olabilir.")
        }
    }
}

// MARK: - Cihaz ayrıntısı

struct CihazDetayi: View {
    @Bindable var durum: Durum

    var body: some View {
        if let c = durum.seciliCihaz {
            HStack(alignment: .top, spacing: 0) {
                VStack(alignment: .leading, spacing: 8) {
                    CihazBasligi(durum: durum, c: c)
                    PuanGrafigi(durum: durum, c: c)
                }
                .padding(12)
                Divider()
                SapmaPaneli(durum: durum, c: c)
                    .frame(width: 380)
                    .padding(12)
            }
        } else {
            ContentUnavailableView("Bir cihaz seçin", systemImage: "cursorarrow.click.2",
                                   description: Text("Haritadaki bir düğüme, soldaki listeye veya bir alarma tıklayın."))
        }
    }
}

struct CihazBasligi: View {
    @Bindable var durum: Durum
    let c: Int

    var body: some View {
        // Canlı modda veri yenilenince eski numaralar geçersiz kalabilir.
        if durum.veri.cihazlar.indices.contains(c) { guvenliGovde }
    }

    @ViewBuilder private var guvenliGovde: some View {
        let cihaz = durum.veri.cihazlar[c]
        let (d, p) = durum.cihazDurumu(c)
        let kendiModeli = durum.yontem != .cihaz || cihaz.gecmis
        HStack(alignment: .firstTextBaseline, spacing: 10) {
            Text(cihaz.ip).font(.system(.title3, design: .monospaced).weight(.semibold))
            Text(cihaz.rol).foregroundStyle(.secondary).lineLimit(1)
            Text(d.ad + (p.map { " · %\(Bicim.sayi($0, 1))" } ?? ""))
                .font(.caption.weight(.semibold))
                .padding(.horizontal, 7).padding(.vertical, 2)
                .background(d.renk.opacity(0.18), in: Capsule())
            Spacer()
            if durum.yontem == .cihaz {
                Label(kendiModeli ? "Kendi normal profiliyle puanlanıyor" : "Geçmişi yok → ortak modelle puanlanıyor",
                      systemImage: kendiModeli ? "person.crop.circle.badge.checkmark" : "person.crop.circle.badge.questionmark")
                    .font(.caption).foregroundStyle(.secondary)
            }
            Toggle("3 yöntemi karşılaştır", isOn: $durum.tumYontemleriKarsilastir)
                .toggleStyle(.checkbox).font(.caption)
        }
    }
}

struct PuanGrafigi: View {
    var durum: Durum
    let c: Int

    private struct Nokta: Identifiable {
        let id: Int
        let t: Date
        let y: Double
        let yontem: String
    }

    var body: some View {
        // Canlı modda veri yenilenince eski numaralar geçersiz kalabilir.
        if durum.cihazPencereleri.indices.contains(c) { guvenliGovde }
    }

    @ViewBuilder private var guvenliGovde: some View {
        let pencereler = durum.cihazPencereleri[c]
        let tt = durum.veri.pencereler.t
        let yontemler = durum.tumYontemleriKarsilastir ? Yontem.allCases : [durum.yontem]
        let noktalar: [Nokta] = yontemler.flatMap { y in
            let p = durum.puanlar(y)
            return pencereler.map { w in
                Nokta(id: w * 4 + (Yontem.allCases.firstIndex(of: y) ?? 0),
                      t: durum.tarih(Double(tt[w])), y: seviye(p[w]), yontem: y.ad)
            }
        }
        let bloklar = etiketBloklari(pencereler)

        Chart {
            if durum.etiketleriGoster {
                ForEach(bloklar.indices, id: \.self) { i in
                    let b = bloklar[i]
                    RectangleMark(xStart: .value("Başlangıç", durum.tarih(Double(b.bas))),
                                  xEnd: .value("Bitiş", durum.tarih(Double(b.son))))
                        .foregroundStyle(Tema.tur(durum.veri.meta.turler[b.tur]).opacity(0.18))
                }
            }
            if let a = durum.seciliAlarm, a.cihaz == c {
                RectangleMark(xStart: .value("Başlangıç", durum.tarih(Double(a.bas))),
                              xEnd: .value("Bitiş", durum.tarih(Double(max(a.son, a.bas + 60)))))
                    .foregroundStyle(Color.accentColor.opacity(0.18))
            }
            ForEach(noktalar) { n in
                PointMark(x: .value("Zaman", n.t), y: .value("Seviye", n.y))
                    .symbolSize(10)
                    .foregroundStyle(by: .value("Yöntem", n.yontem))
            }
            ForEach(yontemler) { y in
                RuleMark(y: .value("Eşik", seviye(durum.esik(y))))
                    .foregroundStyle(y.renk.opacity(0.8))
                    .lineStyle(StrokeStyle(lineWidth: 1, dash: [5, 3]))
                    .annotation(position: .top, alignment: .leading) {
                        if !durum.tumYontemleriKarsilastir {
                            Text("alarm eşiği (%\(Bicim.sayi(durum.esikDegeri, 2)))")
                                .font(.caption2).foregroundStyle(.secondary)
                        }
                    }
            }
            RuleMark(x: .value("Şimdi", durum.tarih(durum.zaman)))
                .foregroundStyle(.primary.opacity(0.7))
        }
        .chartForegroundStyleScale(domain: Yontem.allCases.map(\.ad), range: Yontem.allCases.map(\.renk))
        .chartLegend(durum.tumYontemleriKarsilastir ? .visible : .hidden)
        .chartXScale(domain: durum.tarih(0)...durum.tarih(durum.sure))
        .chartYScale(domain: 0...3.4)
        .chartYAxis {
            AxisMarks(position: .leading, values: [0, 1, 2, 3]) { v in
                AxisGridLine()
                AxisValueLabel {
                    let etiket = ["%0", "%90", "%99", "%99,9"]
                    if let i = v.as(Double.self) { Text(etiket[Int(i)]) }
                }
            }
        }
        .chartYAxisLabel("Normal güne göre olağan dışılık")
        .chartXAxis {
            AxisMarks(values: durum.canli ? .stride(by: .minute, count: 15) : .stride(by: .hour)) { v in
                AxisGridLine()
                AxisValueLabel {
                    if let d = v.as(Date.self) {
                        Text(durum.saat(d.timeIntervalSince1970 - Double(durum.veri.meta.baslangic), saniyeli: false))
                    }
                }
            }
        }
        .chartOverlay { vekil in
            GeometryReader { geo in
                Rectangle().fill(.clear).contentShape(Rectangle())
                    .gesture(DragGesture(minimumDistance: 0).onChanged { g in
                        guard let alan = vekil.plotFrame else { return }
                        if let d: Date = vekil.value(atX: g.location.x - geo[alan].origin.x) {
                            durum.git(d.timeIntervalSince1970 - Double(durum.veri.meta.baslangic))
                        }
                    })
            }
        }
    }

    private func etiketBloklari(_ pencereler: [Int]) -> [(bas: Int, son: Int, tur: Int)] {
        let tt = durum.veri.pencereler.t, et = durum.veri.pencereler.etiket
        var b: [(bas: Int, son: Int, tur: Int)] = []
        for w in pencereler where et[w] >= 0 {
            if let s = b.last, s.tur == et[w], tt[w] - s.son <= 60 {
                b[b.count - 1].son = tt[w] + 30
            } else {
                b.append((tt[w], tt[w] + 30, et[w]))
            }
        }
        return b
    }
}

struct SapmaPaneli: View {
    var durum: Durum
    let c: Int

    var body: some View {
        // Canlı modda veri yenilenince eski numaralar geçersiz kalabilir.
        if durum.veri.cihazlar.indices.contains(c) { guvenliGovde }
    }

    @ViewBuilder private var guvenliGovde: some View {
        let odak: Int? = {
            if let a = durum.seciliAlarm, a.cihaz == c { return a.tepePencere }
            return durum.guncelPencere(cihaz: c, t: durum.zaman)
        }()
        VStack(alignment: .leading, spacing: 8) {
            HStack {
                Label("Gözlenen sapmalar", systemImage: "waveform.path.ecg")
                    .font(.headline)
                Spacer()
                if let w = odak {
                    Text(durum.saat(Double(durum.veri.pencereler.t[w])))
                        .font(.caption.monospacedDigit()).foregroundStyle(.secondary)
                }
            }
            if let w = odak {
                let s = durum.sapmalar(pencere: w)
                let (_, kendi) = durum.profil(cihaz: c) ?? (Profil(medyan: [], p99: []), false)
                Text(kendi ? "Bu cihazın normal günündeki üst sınırla (p99) karşılaştırma"
                           : "Cihazın kendi geçmişi yok; bütün ağın normal üst sınırıyla karşılaştırma")
                    .font(.caption).foregroundStyle(.secondary)
                if s.isEmpty {
                    Label("Bu pencerede normal üst sınırı aşan özellik yok.", systemImage: "checkmark.circle")
                        .foregroundStyle(Tema.normal)
                        .padding(.top, 6)
                } else {
                    ScrollView {
                        VStack(alignment: .leading, spacing: 7) {
                            ForEach(s.prefix(6)) { SapmaSatiri(sapma: $0) }
                        }
                    }
                }
                Spacer(minLength: 0)
                Text("Bu göstergeler gözlenen değişimlerdir; modelin kararının kesin nedeni olarak yorumlanmamalıdır.")
                    .font(.caption2).foregroundStyle(.tertiary)
            } else {
                Text("Bu anda bu cihazdan bağlantı yok.")
                    .foregroundStyle(.secondary)
                Spacer()
            }
        }
    }
}

struct SapmaSatiri: View {
    let sapma: Sapma

    var body: some View {
        let oran = min(log10(sapma.kat ?? 1000) / 3, 1)
        VStack(alignment: .leading, spacing: 3) {
            HStack {
                Text(sapma.ad).font(.callout)
                Spacer()
                Text(sapma.kat.map { "\(Bicim.sayi($0, 1))×" } ?? "normalde yok")
                    .font(.callout.weight(.semibold).monospacedDigit())
                    .foregroundStyle(Tema.alarm)
            }
            GeometryReader { g in
                ZStack(alignment: .leading) {
                    Capsule().fill(.quaternary)
                    Capsule().fill(Tema.alarm.gradient).frame(width: max(g.size.width * oran, 4))
                }
            }
            .frame(height: 5)
            Text("şimdi \(deger(sapma.deger)) · normal üst sınır \(deger(sapma.normalUst))")
                .font(.caption2).foregroundStyle(.secondary)
        }
    }

    private func deger(_ x: Double) -> String {
        if sapma.ad.contains("bayt") { return Bicim.bayt(x) }
        if sapma.ad.contains("oranı") { return Bicim.yuzde(x) }
        return Bicim.sayi(x, x < 10 ? 2 : 0)
    }
}
