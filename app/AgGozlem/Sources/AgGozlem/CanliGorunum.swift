import Charts
import SwiftUI

struct CanliGorunum: View {
    @Bindable var durum: Durum

    var body: some View {
        NavigationSplitView {
            CihazListesi(durum: durum)
                .navigationSplitViewColumnWidth(min: 230, ideal: 260, max: 320)
        } detail: {
            VStack(spacing: 0) {
                KontrolCubugu(durum: durum)
                Divider()
                VStack(alignment: .leading, spacing: 6) {
                    HStack(alignment: .center) {
                        Text("Günün akışı").font(.headline)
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
            Button {
                durum.oynatDurdur()
            } label: {
                Image(systemName: durum.oynuyor ? "pause.fill" : "play.fill")
                    .frame(width: 18)
            }
            .keyboardShortcut(.space, modifiers: [])
            .help("Oynat / duraklat (boşluk)")
            .controlSize(.large)

            VStack(alignment: .leading, spacing: 0) {
                Text(durum.saat(durum.zaman))
                    .font(.system(size: 22, weight: .semibold, design: .monospaced))
                Text(durum.veri.meta.gun)
                    .font(.caption).foregroundStyle(.secondary)
                    .lineLimit(1).minimumScaleFactor(0.7)
            }
            .frame(width: 170, alignment: .leading)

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

            Divider().frame(height: 30)

            Picker("Yöntem", selection: $durum.yontem) {
                ForEach(Yontem.allCases) { y in Text(y.ad).tag(y) }
            }
            .fixedSize()
            .help(durum.yontem.aciklama)

            Picker("Bütçe", selection: $durum.butceNo) {
                ForEach(durum.veri.meta.butceler.indices, id: \.self) { i in
                    Text(Bicim.yuzde(durum.veri.meta.butceler[i], 1)).tag(i)
                }
            }
            .fixedSize()
            .help("Normal günde kabul edilen yanlış alarm oranı; eşik bu orana göre doğrulama verisinde seçildi.")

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
        let h = durum.alarmHistogrami()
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
            AxisMarks(values: .stride(by: .hour)) { v in
                AxisGridLine()
                AxisValueLabel {
                    if let d = v.as(Date.self) {
                        Text(durum.saat(d.timeIntervalSince1970 - Double(durum.veri.meta.baslangic), saniyeli: false))
                    }
                }
            }
        }
        .chartYAxis { AxisMarks(position: .leading, values: .automatic(desiredCount: 3)) }
        .chartYAxisLabel("Alarm penceresi / 5 dk")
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
        let cihaz = durum.veri.cihazlar[c]
        let (d, puan) = durum.cihazDurumu(c)
        HStack(spacing: 8) {
            Circle().fill(d.renk).frame(width: 9, height: 9)
                .overlay(Circle().stroke(d.renk.opacity(0.35), lineWidth: d == .alarm ? 4 : 0))
            VStack(alignment: .leading, spacing: 1) {
                HStack(spacing: 4) {
                    Text(cihaz.ip).font(.system(.body, design: .monospaced)).lineLimit(1)
                    if !cihaz.gecmis {
                        Text("geçmiş yok").font(.system(size: 9, weight: .medium))
                            .padding(.horizontal, 4).padding(.vertical, 1)
                            .background(.quaternary, in: Capsule())
                            .help("Eğitim gününde yeterli penceresi yok; cihaz bazlı yöntem bu cihazı ortak modelle puanlar.")
                    }
                }
                if !cihaz.rol.isEmpty {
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
