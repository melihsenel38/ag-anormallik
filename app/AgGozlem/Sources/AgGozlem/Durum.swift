import Foundation
import Observation
import SwiftUI

struct Kenar: Identifiable {
    let a: Int
    let b: Int
    var baglanti: Int
    var bayt: Double
    var tur: Int          // -1 = etiketsiz
    var id: Int { a * 1000 + b }
}

struct Sapma: Identifiable {
    let ozellik: Int
    let ad: String
    let deger: Double
    let normalUst: Double
    let kat: Double?      // nil: normalde hiç görülmüyor
    var id: Int { ozellik }
}

@MainActor
@Observable
final class Durum {
    private(set) var veri: Veri
    private(set) var sure: Double           // saniye
    private(set) var tz: TimeZone
    private(set) var surum = 0              // her yeniden yüklemede artar (canlı mod)

    // Kullanıcı seçimleri
    var zaman: Double = 0
    var oynuyor = false
    var hiz: Double = 60
    var yontem: Yontem = .cihaz
    /// Alarm eşiği: doğrulama yüzdeliği (99 = normal pencerelerin %1'i eşiği aşar).
    var esikDegeri: Double = 99
    var canliTakip = true                   // canlı modda zaman hep "şimdi"de kalsın
    var etiketleriGoster = true
    var seciliCihaz: Int?
    var seciliAlarm: Alarm?
    var geriBakisDk = 3
    var tumYontemleriKarsilastir = false

    // Dizinler
    @ObservationIgnored private(set) var cihazPencereleri: [[Int]] = []
    @ObservationIgnored private(set) var dugumCihazlari: [[Int]] = []
    @ObservationIgnored private(set) var dakikaBasi: [Int] = []      // her dakikanın akislar içindeki ilk satırı
    @ObservationIgnored private var alarmOnbellek: [String: [Alarm]] = [:]
    @ObservationIgnored private var gorev: Task<Void, Never>?

    init(veri: Veri) {
        self.veri = veri
        self.sure = Double(veri.meta.bitis - veri.meta.baslangic)
        self.tz = TimeZone(secondsFromGMT: veri.meta.utc_fark_sn) ?? .gmt
        dizinle()
        if canli {
            zaman = sure
        } else {
            // Açılışta ilgi çekici bir ana git: ilk saldırı olayının biraz öncesi
            zaman = Double(max((veri.olaylar.map(\.bas).min() ?? 0) - 120, 0))
        }
    }

    var canli: Bool { veri.meta.kaynak == "canli" }

    /// Canlı modda yeni veri geldiğinde: seçimler (IP'ye göre) korunur.
    func yenile(_ yeni: Veri) {
        let seciliIP = seciliCihaz.map { veri.cihazlar[$0].ip }
        let eskiBaslangic = veri.meta.baslangic
        veri = yeni
        sure = Double(yeni.meta.bitis - yeni.meta.baslangic)
        tz = TimeZone(secondsFromGMT: yeni.meta.utc_fark_sn) ?? .gmt
        dizinle()
        alarmOnbellek = [:]
        surum += 1
        seciliCihaz = seciliIP.flatMap { ip in yeni.cihazlar.firstIndex { $0.ip == ip } }
        if let a = seciliAlarm, !yeni.cihazlar.indices.contains(a.cihaz) { seciliAlarm = nil }
        seciliAlarm = nil
        if canliTakip { zaman = sure } else { git(zaman - Double(yeni.meta.baslangic - eskiBaslangic)) }
    }

    private func dizinle() {
        var cp = Array(repeating: [Int](), count: veri.cihazlar.count)
        for (i, c) in veri.pencereler.cihaz.enumerated() { cp[c].append(i) }
        cihazPencereleri = cp

        var dc = Array(repeating: [Int](), count: veri.dugumler.count)
        for (i, c) in veri.cihazlar.enumerated() where c.dugum >= 0 { dc[c.dugum].append(i) }
        dugumCihazlari = dc

        let sonDk = (veri.akislar.last?[0] ?? 0) + 2
        var db = Array(repeating: veri.akislar.count, count: sonDk + 1)
        for (i, a) in veri.akislar.enumerated().reversed() { db[a[0]] = i }
        for d in stride(from: sonDk - 1, through: 0, by: -1) where db[d] > db[d + 1] { db[d] = db[d + 1] }
        dakikaBasi = db
    }

    // MARK: Zaman

    var esik: Double { esikDegeri }
    func esik(_ y: Yontem) -> Double { esikDegeri }
    /// Eşiğe karşılık gelen yanlış alarm bütçesi (normal pencerelerin aşan oranı)
    var butce: Double { 1 - esikDegeri / 100 }

    /// Canlı modda: bu eşikte normal trafikte beklenen yanlış alarm/saat (öğrenme verisinin
    /// doğrulama bölümünden, doğrusal ara değerleme).
    func beklenenYanlisAlarm(_ y: Yontem) -> Double? {
        guard let e = veri.meta.canli?.yanlis_alarm_egrisi[y.rawValue], e.count >= 2 else { return nil }
        let p = esikDegeri
        if p <= e[0][0] { return e[0][1] }
        for i in 1..<e.count where p <= e[i][0] {
            let k = (p - e[i - 1][0]) / (e[i][0] - e[i - 1][0])
            return e[i - 1][1] + k * (e[i][1] - e[i - 1][1])
        }
        return e.last![1]
    }

    func tarih(_ t: Double) -> Date { Date(timeIntervalSince1970: Double(veri.meta.baslangic) + t) }

    func saat(_ t: Double, saniyeli: Bool = true) -> String {
        var f = Date.FormatStyle.dateTime.hour(.twoDigits(amPM: .omitted)).minute(.twoDigits)
        if saniyeli { f = f.second(.twoDigits) }
        f.timeZone = tz
        return tarih(t).formatted(f)
    }

    func oynatDurdur() {
        if oynuyor { durdur(); return }
        if zaman >= sure - 1 { zaman = 0 }
        oynuyor = true
        gorev = Task { [weak self] in
            var onceki = Date()
            while !Task.isCancelled {
                try? await Task.sleep(for: .milliseconds(50))
                guard let self, self.oynuyor else { return }
                let simdi = Date()
                self.zaman = min(self.zaman + self.hiz * simdi.timeIntervalSince(onceki), self.sure)
                onceki = simdi
                if self.zaman >= self.sure { self.durdur() }
            }
        }
    }

    func durdur() {
        oynuyor = false
        gorev?.cancel()
        gorev = nil
    }

    func git(_ t: Double) { zaman = min(max(t, 0), sure) }

    // MARK: Puanlar

    func puanlar(_ y: Yontem) -> [Double] { veri.pencereler.puan[y.rawValue] ?? [] }

    /// "Şu an" sayılan geriye bakış: kayıtta 60 sn; canlıda pencereler bekleme payından
    /// sonra kesinleştiği için o pay kadar uzun.
    var bakisSuresi: Double {
        guard let c = veri.meta.canli else { return 60 }
        return Double(c.bekleme_sn + veri.meta.pencere_sn) + 60
    }

    /// Cihazın t anındaki (son bakisSuresi sn) en yüksek puanlı penceresi.
    func guncelPencere(cihaz: Int, t: Double, yontem y: Yontem? = nil) -> Int? {
        let liste = cihazPencereleri[cihaz]
        let tt = veri.pencereler.t
        var lo = 0, hi = liste.count
        while lo < hi { let m = (lo + hi) / 2; if Double(tt[liste[m]]) <= t { lo = m + 1 } else { hi = m } }
        let p = puanlar(y ?? yontem)
        var en: Int?
        var i = lo - 1
        while i >= 0, Double(tt[liste[i]]) > t - bakisSuresi {
            if en == nil || p[liste[i]] > p[en!] { en = liste[i] }
            i -= 1
        }
        return en
    }

    func durum(puan: Double?, esik e: Double? = nil) -> Durumu {
        guard let puan else { return .sessiz }
        let e = e ?? esik
        if puan > e { return .alarm }
        if seviye(puan) > seviye(e) - 0.6 { return .dikkat }
        return .normal
    }

    func cihazDurumu(_ c: Int, t: Double? = nil) -> (Durumu, Double?) {
        guard let w = guncelPencere(cihaz: c, t: t ?? zaman) else { return (.sessiz, nil) }
        let p = puanlar(yontem)[w]
        return (durum(puan: p), p)
    }

    func dugumDurumu(_ d: Int) -> (Durumu, Double?) {
        var en: (Durumu, Double?) = (.sessiz, nil)
        for c in dugumCihazlari[d] {
            let s = cihazDurumu(c)
            if s.0 > en.0 || (s.0 == en.0 && (s.1 ?? -1) > (en.1 ?? -1)) { en = s }
        }
        return en
    }

    /// Bu düğümle ilişkili, şu an etkin gerçek saldırı türü (yalnızca gösterim).
    func dugumEtiketi(_ d: Int) -> Int? {
        for c in dugumCihazlari[d] {
            if let w = guncelPencere(cihaz: c, t: zaman), veri.pencereler.etiket[w] >= 0 {
                return veri.pencereler.etiket[w]
            }
        }
        return nil
    }

    // MARK: Ağ

    func kenarlar() -> [Kenar] {
        let simdiDk = Int(zaman / 60)
        let basDk = max(simdiDk - geriBakisDk + 1, 0)
        guard basDk < dakikaBasi.count else { return [] }
        let bas = dakikaBasi[basDk]
        let son = simdiDk + 1 < dakikaBasi.count ? dakikaBasi[simdiDk + 1] : veri.akislar.count
        var toplam: [Int: Kenar] = [:]
        if bas < son {
            for a in veri.akislar[bas..<son] {
                let (x, y) = a[1] < a[2] ? (a[1], a[2]) : (a[2], a[1])
                let k = x * 1000 + y
                var e = toplam[k] ?? Kenar(a: x, b: y, baglanti: 0, bayt: 0, tur: -1)
                e.baglanti += a[3]
                e.bayt += Double(a[4])
                e.tur = max(e.tur, a[5])
                toplam[k] = e
            }
        }
        return toplam.values.filter { $0.a != $0.b }.sorted { $0.baglanti < $1.baglanti }
    }

    // MARK: Alarmlar

    var alarmlar: [Alarm] {
        let anahtar = "\(yontem.rawValue)-\(esikDegeri)-\(surum)"
        if let a = alarmOnbellek[anahtar] { return a }
        let p = puanlar(yontem), tt = veri.pencereler.t, et = veri.pencereler.etiket
        let e = esik
        var sonuc: [Alarm] = []
        for (c, liste) in cihazPencereleri.enumerated() {
            var acik: Alarm?
            for w in liste where p[w] > e {
                if var a = acik, tt[w] - a.son <= 60 {
                    a.son = tt[w] + veri.meta.pencere_sn
                    a.pencereSayisi += 1
                    if p[w] > a.tepe { a.tepe = p[w]; a.tepePencere = w }
                    if et[w] >= 0 { a.etiketli[et[w], default: 0] += 1 }
                    acik = a
                } else {
                    if let a = acik { sonuc.append(a) }
                    acik = Alarm(id: w, cihaz: c, bas: tt[w], son: tt[w] + veri.meta.pencere_sn,
                                 tepe: p[w], tepePencere: w, pencereSayisi: 1,
                                 etiketli: et[w] >= 0 ? [et[w]: 1] : [:])
                }
            }
            if let a = acik { sonuc.append(a) }
        }
        sonuc.sort { $0.bas > $1.bas }
        alarmOnbellek[anahtar] = sonuc
        return sonuc
    }

    var gecmisAlarmlar: [Alarm] { alarmlar.filter { Double($0.bas) <= zaman } }

    struct Ozet {
        var alarmPencere = 0, dogru = 0, yanlis = 0, yakalananSaldiri = 0, toplamSaldiri = 0
    }

    /// Şu ana kadar (0…zaman) pencere düzeyinde özet.
    var ozet: Ozet {
        var o = Ozet()
        let p = puanlar(yontem), tt = veri.pencereler.t, et = veri.pencereler.etiket, e = esik
        for i in 0..<tt.count where Double(tt[i]) <= zaman {
            let saldiri = et[i] >= 0
            if saldiri { o.toplamSaldiri += 1 }
            if p[i] > e {
                o.alarmPencere += 1
                if saldiri { o.dogru += 1; o.yakalananSaldiri += 1 } else { o.yanlis += 1 }
            }
        }
        return o
    }

    /// 5 dakikalık dilimlerde alarm penceresi sayısı (doğru / etiketsiz).
    func alarmHistogrami(dilim: Int = 300) -> [(t: Int, dogru: Int, etiketsiz: Int)] {
        let n = Int(sure) / dilim + 1
        var d = Array(repeating: 0, count: n), y = Array(repeating: 0, count: n)
        let p = puanlar(yontem), tt = veri.pencereler.t, et = veri.pencereler.etiket, e = esik
        for i in 0..<tt.count where p[i] > e {
            let k = min(tt[i] / dilim, n - 1)
            if et[i] >= 0 { d[k] += 1 } else { y[k] += 1 }
        }
        return (0..<n).map { (t: $0 * dilim, dogru: d[$0], etiketsiz: y[$0]) }
    }

    // MARK: Gözlenen sapmalar

    func profil(cihaz c: Int) -> (Profil, Bool)? {
        let ip = veri.cihazlar[c].ip
        if let p = veri.taban[ip] { return (p, true) }
        if let p = veri.taban["_genel"] { return (p, false) }
        return nil
    }

    /// Penceredeki değerlerin cihazın normal üst sınırını (eğitim p99) aşan özellikleri.
    func sapmalar(pencere w: Int) -> [Sapma] {
        let c = veri.pencereler.cihaz[w]
        guard let (pr, _) = profil(cihaz: c) else { return [] }
        let oz = veri.pencereler.oz[w]
        var s: [Sapma] = []
        for (i, x) in oz.enumerated() where x > pr.p99[i] * 1.05 && x > 0 {
            let ust = pr.p99[i]
            s.append(Sapma(ozellik: i, ad: veri.meta.ozellikler[i], deger: x, normalUst: ust,
                           kat: ust > 1e-9 ? x / ust : nil))
        }
        return s.sorted { ($0.kat ?? .infinity) > ($1.kat ?? .infinity) }
    }

    func kisaAd(_ ip: String) -> String {
        if ip.hasPrefix("192.168.10.") { return "." + ip.dropFirst("192.168.10.".count) }
        return ip
    }
}
