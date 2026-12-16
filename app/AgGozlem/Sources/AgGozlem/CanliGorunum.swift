import Charts
import SwiftUI

struct CanliGorunum: View {
    @Bindable var durum: Durum

    var body: some View {
        NavigationSplitView {
            CihazListesi(durum: durum)
                .safeAreaInset(edge: .top) { KaynakSecici().padding(.horizontal, 10).padding(.bottom, 6) }
                .navigationSplitViewColumnWidth(min: 230, ideal: 260, max: 320)
        } detail: {
            VStack(spacing: 0) {
                KontrolCubugu(durum: durum)
                if durum.canli {
                    Divider()
                    CanliDurumSeridi(durum: durum)
                }
                Divider()
                VStack(alignment: .leading, spacing: 6) {
                    HStack(alignment: .center) {
                        Text(durum.canli ? "Son \(Int((durum.sure / 3600).rounded(.up))) saat" : "Günün akışı")
                            .font(.headline)
                        ZamanAciklamasi(durum: durum)
                        Spacer()
                        OzetRozetleri(durum: durum)
                    }
                    ZamanCizelgesi(durum: durum)
                        .frame(height: 96)
                }
                .padding(.horizontal, 14)
                .padding(.vertical, 8)
                Divider()
                HStack(spacing: 0) {
                    AgHaritasi(durum: durum)
                        .frame(maxWidth: .infinity, maxHeight: .infinity)
                    Divider()
                    AlarmAkisi(durum: durum)
                        .frame(width: 350)
                }
                .frame(minHeight: 340)
                Divider()
                CihazDetayi(durum: durum)
                    .frame(height: 280)
            }
        }
    }
}

// MARK: - Kontrol çubuğu

struct KontrolCubugu: View {
    @Bindable var durum: Durum

    var body: some View {
        HStack(spacing: 14) {
            if durum.canli {
                CanliIsareti(durum: durum)
            } else {
                Button {
                    durum.oynatDurdur()
                } label: {
                    Image(systemName: durum.oynuyor ? "pause.fill" : "play.fill")
                        .frame(width: 18)
                }
                .keyboardShortcut(.space, modifiers: [])
                .help("Oynat / duraklat (boşluk)")
                .controlSize(.large)
            }

            VStack(alignment: .leading, spacing: 0) {
                Text(durum.saat(durum.zaman))
                    .font(.system(size: 22, weight: .semibold, design: .monospaced))
                Text(durum.veri.meta.gun)
                    .font(.caption).foregroundStyle(.secondary)
                    .lineLimit(1).minimumScaleFactor(0.7)
            }
            .frame(width: 170, alignment: .leading)

            if durum.canli {
                Toggle("Şimdiyi takip et", isOn: $durum.canliTakip)
                    .toggleStyle(.checkbox)
                    .fixedSize()
                    .help("Açıkken görünüm her yeni veride en güncel ana atlar; kapatınca zaman çizelgesinde geçmişe bakabilirsiniz.")
            } else {
                Picker("", selection: $durum.hiz) {
                    Text("1×").tag(1.0)
                    Text("10×").tag(10.0)
                    Text("60×").tag(60.0)
                    Text("300×").tag(300.0)
                }
                .pickerStyle(.segmented)
                .labelsHidden()
                .frame(width: 180)
                .help("Kayıt hangi hızda yeniden oynatılsın? 60×: 1 sn = 1 dk")
            }

            Divider().frame(height: 30)

            Picker("Yöntem", selection: $durum.yontem) {
                ForEach(Yontem.allCases) { y in Text(y.ad).tag(y) }
            }
            .fixedSize()
            .help(durum.yontem.aciklama)

            EsikKontrolu(durum: durum)

            Toggle("Gerçek etiketler", isOn: $durum.etiketleriGoster)
                .toggleStyle(.switch)
                .fixedSize()
                .help("Veri setinin saldırı etiketlerini göster. Modeller bu etiketleri hiç görmez; yalnızca karşılaştırma içindir.")

            Spacer(minLength: 0)
        }
        .padding(.horizontal, 14)
        .padding(.vertical, 10)
    }
}

struct OzetRozetleri: View {
    var durum: Durum

    var body: some View {
        let o = durum.ozet
        let saat = max(durum.zaman / 3600, 1.0 / 60)
        HStack(spacing: 8) {
            Rozet(baslik: "Alarm", deger: Bicim.tamsayi(durum.gecmisAlarmlar.count), renk: Tema.alarm)
            if durum.etiketleriGoster {
                Rozet(baslik: "Yakalanan saldırı penceresi",
                      deger: o.toplamSaldiri == 0 ? "–" : Bicim.yuzde(Double(o.yakalananSaldiri) / Double(o.toplamSaldiri)),
                      renk: Tema.normal)
                Rozet(baslik: "Yanlış alarm / saat", deger: Bicim.sayi(Double(o.yanlis) / saat), renk: Tema.dikkat)
            }
        }
    }
}

struct Rozet: View {
    let baslik: String
    let deger: String
    let renk: Color

    var body: some View {
        VStack(alignment: .trailing, spacing: 1) {
            Text(deger).font(.system(.title3, design: .rounded).weight(.semibold)).foregroundStyle(renk)
            Text(baslik).font(.caption2).foregroundStyle(.secondary)
        }
        .fixedSize()
        .padding(.horizontal, 10).padding(.vertical, 4)
        .background(renk.opacity(0.09), in: RoundedRectangle(cornerRadius: 8))
    }
}

// MARK: - Günün zaman çizelgesi

struct ZamanCizelgesi: View {
    var durum: Durum

    var body: some View {
        let h = durum.alarmHistogrami(dilim: durum.canli ? 60 : 300)
        Chart {
            if durum.etiketleriGoster {
                ForEach(durum.veri.olaylar) { o in
                    RectangleMark(xStart: .value("Başlangıç", durum.tarih(Double(o.bas))),
                                  xEnd: .value("Bitiş", durum.tarih(Double(max(o.son, o.bas + 60)))))
                        .foregroundStyle(Tema.tur(o.tur).opacity(0.16))
                }
            }
            ForEach(h, id: \.t) { d in
                BarMark(x: .value("Zaman", durum.tarih(Double(d.t)), unit: .minute),
                        y: .value("Alarm", d.dogru + (durum.etiketleriGoster ? 0 : d.etiketsiz)), width: 3)
                    .foregroundStyle(durum.etiketleriGoster ? Tema.normal : durum.yontem.renk)
                if durum.etiketleriGoster {
                    BarMark(x: .value("Zaman", durum.tarih(Double(d.t)), unit: .minute),
                            y: .value("Alarm", d.etiketsiz), width: 3)
                        .foregroundStyle(Tema.dikkat)
                }
            }
            RuleMark(x: .value("Şimdi", durum.tarih(durum.zaman)))
                .foregroundStyle(.primary)
                .lineStyle(StrokeStyle(lineWidth: 1.5))
        }
        .chartXScale(domain: durum.tarih(0)...durum.tarih(durum.sure))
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
        .chartYAxis { AxisMarks(position: .leading, values: .automatic(desiredCount: 3)) }
        .chartYAxisLabel(durum.canli ? "Alarm penceresi / dk" : "Alarm penceresi / 5 dk")
        .chartOverlay { vekil in
            GeometryReader { geo in
                Rectangle().fill(.clear).contentShape(Rectangle())
                    .gesture(DragGesture(minimumDistance: 0).onChanged { g in
                        guard let alan = vekil.plotFrame else { return }
                        let x = g.location.x - geo[alan].origin.x
                        if let d: Date = vekil.value(atX: x) {
                            durum.git(d.timeIntervalSince1970 - Double(durum.veri.meta.baslangic))
                        }
                    })
            }
        }
    }
}

struct ZamanAciklamasi: View {
    var durum: Durum

    var body: some View {
        HStack(spacing: 10) {
            if durum.etiketleriGoster {
                Isaret(renk: Tema.normal, metin: "Doğru alarm")
                Isaret(renk: Tema.dikkat, metin: "Etiketsiz alarm")
                ForEach(durum.veri.meta.turler, id: \.self) { t in
                    Isaret(renk: Tema.tur(t).opacity(0.5), metin: t)
                }
            } else {
                Isaret(renk: durum.yontem.renk, metin: "Alarm")
            }
            Text("Sürükleyerek zamanda gezin").foregroundStyle(.tertiary)
        }
        .font(.caption2)
    }
}

struct Isaret: View {
    let renk: Color
    let metin: String

    var body: some View {
        HStack(spacing: 3) {
            RoundedRectangle(cornerRadius: 2).fill(renk).frame(width: 9, height: 9)
            Text(metin).foregroundStyle(.secondary)
        }
    }
}

// MARK: - Cihaz listesi

struct CihazListesi: View {
    @Bindable var durum: Durum

    var body: some View {
        let cihazlar = durum.veri.cihazlar
        let ic = cihazlar.indices.filter { cihazlar[$0].ic }
        let dis = cihazlar.indices.filter { !cihazlar[$0].ic && !cihazlar[$0].ip.contains(":") }
        let v6 = cihazlar.indices.filter { cihazlar[$0].ip.contains(":") }
        List(selection: $durum.seciliCihaz) {
            Section("İç ağ") { ForEach(ic, id: \.self) { CihazSatiri(durum: durum, c: $0).tag($0) } }
            Section("Dış adresler") { ForEach(dis, id: \.self) { CihazSatiri(durum: durum, c: $0).tag($0) } }
            Section("IPv6 (yerel)") { ForEach(v6, id: \.self) { CihazSatiri(durum: durum, c: $0).tag($0) } }
        }
        .listStyle(.sidebar)
        .onChange(of: durum.seciliCihaz) { durum.seciliAlarm = nil }
    }
}

struct CihazSatiri: View {
    var durum: Durum
    let c: Int

    var body: some View {
        // Canlı modda veri yenilenince eski numaralar geçersiz kalabilir.
        if durum.veri.cihazlar.indices.contains(c) { guvenliGovde }
    }

    @ViewBuilder private var guvenliGovde: some View {
        let cihaz = durum.veri.cihazlar[c]
        let (d, puan) = durum.cihazDurumu(c)
        HStack(spacing: 8) {
            Circle().fill(d.renk).frame(width: 9, height: 9)
                .overlay(Circle().stroke(d.renk.opacity(0.35), lineWidth: d == .alarm ? 4 : 0))
            VStack(alignment: .leading, spacing: 1) {
                HStack(spacing: 4) {
                    Text(cihaz.ad ?? cihaz.ip)
                        .font(cihaz.ad == nil ? .system(.body, design: .monospaced) : .body.weight(.medium))
                        .lineLimit(1)
                    if !cihaz.gecmis {
                        Text("geçmiş yok").font(.system(size: 9, weight: .medium))
                            .padding(.horizontal, 4).padding(.vertical, 1)
                            .background(.quaternary, in: Capsule())
                            .help("Eğitim gününde yeterli penceresi yok; cihaz bazlı yöntem bu cihazı ortak modelle puanlar.")
                    }
                }
                if cihaz.ad != nil {
                    Text(cihaz.ip).font(.caption2.monospaced()).foregroundStyle(.secondary).lineLimit(1)
                } else if !cihaz.rol.isEmpty {
                    Text(cihaz.rol).font(.caption2).foregroundStyle(.secondary).lineLimit(1)
                }
            }
            Spacer(minLength: 0)
            if let puan, d >= .dikkat {
                Text(Bicim.sayi(puan, 1)).font(.caption.monospacedDigit()).foregroundStyle(d.renk)
            }
        }
        .padding(.vertical, 1)
    }
}

// MARK: - Eşik (hassasiyet) kontrolü

/// Eşik, doğrulama yüzdeliği ölçeğinde seçilir (99 = normal pencerelerin %1'i eşiği aşar).
/// Kaydırıcı log ölçeklidir: %90 → %99 → %99,9 aralığı eşit uzunlukta.
struct EsikKontrolu: View {
    @Bindable var durum: Durum
    @State private var acik = false

    var body: some View {
        Button {
            acik.toggle()
        } label: {
            HStack(spacing: 6) {
                Image(systemName: "slider.horizontal.3")
                VStack(alignment: .leading, spacing: 0) {
                    Text("Eşik %\(Bicim.sayi(durum.esikDegeri, 2))").font(.callout.weight(.semibold))
                    Text(altYazi).font(.caption2).foregroundStyle(.secondary)
                }
            }
        }
        .fixedSize()
        .help("Alarm hassasiyeti: eşiği aşan pencere alarm üretir.")
        .popover(isPresented: $acik, arrowEdge: .bottom) { panel.padding(16).frame(width: 360) }
    }

    private var altYazi: String {
        if let f = durum.beklenenYanlisAlarm(durum.yontem) { return "≈ \(Bicim.sayi(f)) yanlış alarm/saat" }
        return "normal pencerelerin \(Bicim.yuzde(durum.butce, 1))'i"
    }

    private var seviyeBag: Binding<Double> {
        Binding(get: { seviye(durum.esikDegeri) },
                set: { s in durum.esikDegeri = ((100 * (1 - pow(10, -s))) * 100).rounded() / 100 })
    }

    private var panel: some View {
        VStack(alignment: .leading, spacing: 12) {
            Text("Alarm hassasiyeti").font(.headline)
            Text("Bir pencere, normal davranışa göre ne kadar olağan dışıysa puanı o kadar yüksektir. "
                 + "Puanı eşiği aşan pencere alarm üretir. Eşiği düşürmek daha çok sapmayı yakalar ama yanlış alarmı artırır.")
                .font(.caption).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
            HStack {
                Text("Duyarlı").font(.caption2).foregroundStyle(.secondary)
                Slider(value: seviyeBag, in: 1.0...3.0)
                Text("Seçici").font(.caption2).foregroundStyle(.secondary)
            }
            HStack(alignment: .firstTextBaseline) {
                Text("%\(Bicim.sayi(durum.esikDegeri, 2))").font(.title2.weight(.semibold)).monospacedDigit()
                Spacer()
                VStack(alignment: .trailing, spacing: 2) {
                    ForEach(Yontem.allCases) { y in
                        if let f = durum.beklenenYanlisAlarm(y) {
                            Text("\(y.ad): ≈ \(Bicim.sayi(f)) yanlış alarm/saat")
                                .font(.caption).foregroundStyle(y == durum.yontem ? .primary : .secondary)
                        }
                    }
                    if durum.beklenenYanlisAlarm(durum.yontem) == nil {
                        Text("Normal pencerelerin \(Bicim.yuzde(durum.butce, 1))'i eşiği aşar")
                            .font(.caption).foregroundStyle(.secondary)
                    }
                }
            }
            HStack {
                Text("Hazır:").font(.caption).foregroundStyle(.secondary)
                ForEach([99.5, 99.0, 98.0], id: \.self) { p in
                    Button("%\(Bicim.sayi(p, 1))") { durum.esikDegeri = p }
                        .controlSize(.small)
                }
            }
            if durum.canli {
                Text("Beklenen değerler, öğrenme verisinin doğrulama bölümünden hesaplanır.")
                    .font(.caption2).foregroundStyle(.tertiary)
            }
        }
    }
}

// MARK: - Canlı mod

struct CanliIsareti: View {
    var durum: Durum

    var body: some View {
        TimelineView(.periodic(from: .now, by: 1)) { _ in
            let taze = sonVeriYasi.map { $0 < 120 } ?? false
            HStack(spacing: 6) {
                Circle().fill(taze ? Tema.alarm : Color.secondary).frame(width: 10, height: 10)
                    .opacity(taze ? 1 : 0.5)
                Text("CANLI").font(.caption.weight(.bold)).foregroundStyle(taze ? Tema.alarm : .secondary)
            }
            .padding(.horizontal, 8).padding(.vertical, 4)
            .background((taze ? Tema.alarm : Color.secondary).opacity(0.12), in: Capsule())
            .help(taze ? "Zeek'ten veri geliyor" : "Son 2 dakikada yeni bağlantı kaydı gelmedi")
        }
    }

    private var sonVeriYasi: Double? {
        guard let s = durum.veri.meta.canli?.son_baglanti else { return nil }
        return Date().timeIntervalSince1970 - s
    }
}

struct CanliDurumSeridi: View {
    var durum: Durum

    var body: some View {
        let c = durum.veri.meta.canli
        HStack(spacing: 18) {
            if let c {
                if c.model {
                    Label("İzleme modu: model \(Bicim.tamsayi(c.egitim_pencere)) normal pencereyle eğitildi",
                          systemImage: "checkmark.shield")
                        .foregroundStyle(Tema.normal)
                    Text("Kendi modeli olan: \(c.kendi_modeli_olan.isEmpty ? "yok (hepsi ortak modelle)" : c.kendi_modeli_olan.map { adi($0) }.joined(separator: ", "))")
                } else {
                    Label("Öğrenme modu: \(Bicim.tamsayi(c.ogrenme_pencere)) normal pencere toplandı",
                          systemImage: "graduationcap")
                        .foregroundStyle(Tema.dikkat)
                    Text(c.ogrenme_pencere < 200
                         ? "Eğitim için en az ~200 pencere gerekir"
                         : "Eğitmek için: .venv/bin/python src/canli.py egit")
                }
                Spacer()
                if !c.conn_log_var {
                    Label("Zeek çalışmıyor: sudo ./lab/izle.sh", systemImage: "exclamationmark.triangle")
                        .foregroundStyle(Tema.alarm)
                } else if let g = c.gecikme_medyan_sn {
                    Text("Kayıt gecikmesi ≈ \(Bicim.sayi(g, 0)) sn · pencere bekleme \(c.bekleme_sn) sn")
                        .foregroundStyle(.secondary)
                }
            }
        }
        .font(.caption)
        .padding(.horizontal, 14).padding(.vertical, 6)
        .background(Color.secondary.opacity(0.05))
    }

    private func adi(_ ip: String) -> String {
        durum.veri.cihazlar.first(where: { $0.ip == ip })?.ad ?? ip
    }
}
