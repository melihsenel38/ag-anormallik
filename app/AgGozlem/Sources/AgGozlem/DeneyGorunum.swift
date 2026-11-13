import Charts
import SwiftUI

struct DeneyGorunum: View {
    @Bindable var durum: Durum
    @State private var etiket = "duzeltilmis"
    @State private var butce = 0.01

    var body: some View {
        let satirlar = (durum.veri.deney[etiket] ?? []).filter { abs($0.butce - butce) < 1e-9 }
        ScrollView {
            VStack(alignment: .leading, spacing: 18) {
                HStack {
                    VStack(alignment: .leading, spacing: 3) {
                        Text("Deney sonuçları").font(.title2.weight(.semibold))
                        Text("Pazartesi ile eğitim ve doğrulama, Cuma ile son test · 5 tekrarın ortalaması")
                            .foregroundStyle(.secondary)
                    }
                    Spacer()
                    Picker("Etiketler", selection: $etiket) {
                        Text("Düzeltilmiş").tag("duzeltilmis")
                        Text("Resmî").tag("resmi")
                    }
                    .pickerStyle(.segmented).frame(width: 230)
                    Picker("Bütçe", selection: $butce) {
                        ForEach(durum.veri.meta.butceler, id: \.self) { Text(Bicim.yuzde($0, 1)).tag($0) }
                    }
                    .frame(width: 140)
                }

                HStack(alignment: .top, spacing: 16) {
                    Kart(baslik: "Saldırı türüne göre yakalanan pencere") {
                        Chart {
                            ForEach(satirlar) { s in
                                ForEach(durum.veri.meta.turler, id: \.self) { t in
                                    BarMark(x: .value("Tür", t), y: .value("Yakalama", s.yakalama(t) * 100))
                                        .foregroundStyle(by: .value("Yöntem", ad(s.yontem)))
                                        .position(by: .value("Yöntem", ad(s.yontem)))
                                }
                            }
                        }
                        .chartForegroundStyleScale(domain: Yontem.allCases.map(\.ad), range: Yontem.allCases.map(\.renk))
                        .chartYScale(domain: 0...100)
                        .chartYAxisLabel("%")
                        .frame(height: 260)
                    }
                    Kart(baslik: "Saatte yanlış alarm (düşük daha iyi)") {
                        Chart(satirlar) { s in
                            BarMark(x: .value("Yöntem", ad(s.yontem)), y: .value("Yanlış alarm", s.yanlis_alarm_saat))
                                .foregroundStyle(by: .value("Yöntem", ad(s.yontem)))
                                .annotation(position: .top) {
                                    Text(Bicim.sayi(s.yanlis_alarm_saat)).font(.caption)
                                }
                        }
                        .chartForegroundStyleScale(domain: Yontem.allCases.map(\.ad), range: Yontem.allCases.map(\.renk))
                        .chartXScale(domain: Yontem.allCases.map(\.ad))
                        .chartLegend(.hidden)
                        .frame(height: 260)
                    }
                }

                Kart(baslik: "Özet tablo") {
                    Grid(alignment: .leading, horizontalSpacing: 28, verticalSpacing: 8) {
                        GridRow {
                            ForEach(["Yöntem", "Yanlış alarm/saat", "Alarm kesinliği", "ROC-AUC"] + durum.veri.meta.turler, id: \.self) {
                                Text($0).font(.caption.weight(.semibold)).foregroundStyle(.secondary)
                            }
                        }
                        Divider()
                        ForEach(Yontem.allCases) { y in
                            if let s = satirlar.first(where: { $0.yontem == y.rawValue }) {
                                GridRow {
                                    HStack { Circle().fill(y.renk).frame(width: 8); Text(y.ad) }
                                    Text(Bicim.sayi(s.yanlis_alarm_saat))
                                    Text(Bicim.sayi(s.kesinlik, 2))
                                    Text(Bicim.sayi(s.roc_auc, 3))
                                    ForEach(durum.veri.meta.turler, id: \.self) { Text(Bicim.yuzde(s.yakalama($0))) }
                                }
                                .monospacedDigit()
                            }
                        }
                    }
                }

                Label {
                    Text(etiket == "duzeltilmis"
                         ? "Düzeltilmiş etiketlerde Bot C&C trafiği gün boyu saldırı sayılır (resmî etiketler 12:59'da keser)."
                         : "Resmî etiketlerde öğleden sonraki Bot trafiği normal sayıldığı için IF yöntemlerinin yanlış alarmı yüksek görünür.")
                } icon: { Image(systemName: "info.circle") }
                .font(.callout).foregroundStyle(.secondary)
            }
            .padding(22)
        }
    }

    private func ad(_ y: String) -> String { Yontem(rawValue: y)?.ad ?? y }
}

struct Kart<Icerik: View>: View {
    let baslik: String
    @ViewBuilder let icerik: Icerik

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            Text(baslik).font(.headline)
            icerik
        }
        .padding(14)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(.background.secondary, in: RoundedRectangle(cornerRadius: 10))
    }
}

struct HakkindaGorunum: View {
    var durum: Durum

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                Text("Ağ Gözlem nasıl çalışır?").font(.title2.weight(.semibold))
                Adim(no: 1, baslik: "Trafik kaydı → bağlantılar",
                     metin: "Ham paket kaydı (PCAP) Zeek ile bağlantı kayıtlarına dönüştürülür: kim, kime, hangi portla, ne kadar veri.")
                Adim(no: 2, baslik: "Cihaz × 30 saniye özellikleri",
                     metin: "Her cihaz için her 30 saniyede 13 özellik hesaplanır: bağlantı sayısı, farklı hedef sayısı, bayt, başarısız bağlantı oranı vb.")
                Adim(no: 3, baslik: "Normal davranışı öğrenme",
                     metin: "Modeller yalnızca normal trafikle (Pazartesi) eğitilir. Cihaz bazlı yöntemde her cihazın kendi modeli vardır.")
                Adim(no: 4, baslik: "Puan ve eşik",
                     metin: "Her pencereye bir olağan dışılık puanı verilir. Puan, normal günün pencereleriyle karşılaştırılarak yüzdeliğe çevrilir: %99,5, 'normal günün %99,5'inden daha olağan dışı' demektir. Alarm eşiği seçilen bütçeye göre belirlenir.")
                Adim(no: 5, baslik: "Değerlendirme",
                     metin: "Gerçek saldırı etiketleri modellere hiç verilmez; yalnızca alarmların doğru olup olmadığını görmek için gösterilir.")
                Divider()
                Text("Sınırlar").font(.headline)
                Text("Anormallik saldırı ile aynı şey değildir. Gösterilen veriler 2017 tarihli CICIDS2017 veri setinin tek bir gününden alınmıştır; sonuçlar ön bulgudur.")
                    .foregroundStyle(.secondary)
            }
            .frame(maxWidth: 720, alignment: .leading)
            .padding(24)
        }
    }
}

struct Adim: View {
    let no: Int
    let baslik: String
    let metin: String

    var body: some View {
        HStack(alignment: .top, spacing: 12) {
            Text("\(no)").font(.headline).foregroundStyle(.white)
                .frame(width: 28, height: 28).background(Color.accentColor, in: Circle())
            VStack(alignment: .leading, spacing: 3) {
                Text(baslik).font(.headline)
                Text(metin).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
            }
        }
    }
}
