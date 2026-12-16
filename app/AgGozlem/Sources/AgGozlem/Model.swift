import Foundation
import SwiftUI

// MARK: - JSON (src/uygulama_verisi.py çıktısı)

struct Veri: Decodable {
    let meta: Meta
    let cihazlar: [Cihaz]
    let dugumler: [Dugum]
    let pencereler: Pencereler
    let taban: [String: Profil]
    let akislar: [[Int]]          // [dakika, a, b, bağlantı, bayt, tür(-1 = normal)]
    let olaylar: [Olay]
    let deney: [String: [DeneySatiri]]
}

struct Meta: Decodable {
    let baslangic: Int
    let bitis: Int
    let utc_fark_sn: Int
    let pencere_sn: Int
    let gun: String
    let ozellikler: [String]
    let yontemler: [String]
    let butceler: [Double]
    let esikler: [String: [Double]]
    let turler: [String]
    var kaynak: String? = nil          // "canli" ise canlı laboratuvar verisi
    var canli: CanliMeta? = nil
}

/// Canlı toplayıcının (src/canli.py) durumu.
struct CanliMeta: Decodable {
    let model: Bool
    let ogrenme_pencere: Int
    let egitim_pencere: Int
    let kendi_modeli_olan: [String]
    let yanlis_alarm_egrisi: [String: [[Double]]]
    let bekleme_sn: Int
    let gec_kalan: Int
    let gecikme_medyan_sn: Double?
    let son_baglanti: Double?
    let conn_log_var: Bool
}

struct Cihaz: Decodable, Hashable {
    private enum CodingKeys: String, CodingKey { case ip, ad_ = "ad", rol, ic, gecmis, dugum }
    let ip: String
    private var ad_: String? = nil
    /// Ayarlardaki görünen ad (canlı mod); boşsa nil.
    var ad: String? { (ad_?.isEmpty ?? true) ? nil : ad_ }
    let rol: String
    let ic: Bool
    let gecmis: Bool
    let dugum: Int
}

struct Dugum: Decodable {
    let ad: String
    let rol: String
    let ic: Bool
}

struct Pencereler: Decodable {
    let cihaz: [Int]
    let t: [Int]
    let puan: [String: [Double]]
    let etiket: [Int]
    let oz: [[Double]]
}

struct Profil: Decodable {
    let medyan: [Double]
    let p99: [Double]
}

struct Olay: Decodable, Identifiable {
    let tur: String
    let bas: Int
    let son: Int
    let cihazlar: [String]
    var id: String { "\(tur)-\(bas)" }
}

struct DeneySatiri: Decodable, Identifiable {
    let butce: Double
    let yontem: String
    let yanlis_alarm_saat: Double
    let kesinlik: Double
    let roc_auc: Double
    let Bot: Double
    let DDoS: Double
    let PortScan: Double
    var id: String { "\(yontem)-\(butce)" }

    func yakalama(_ tur: String) -> Double {
        switch tur {
        case "Bot": return Bot
        case "DDoS": return DDoS
        default: return PortScan
        }
    }
}

// MARK: - Uygulama kavramları

enum Yontem: String, CaseIterable, Identifiable {
    case sabit = "sabit_esik", ortak = "ortak_if", cihaz = "cihaz_bazli_if"
    var id: String { rawValue }

    var ad: String {
        switch self {
        case .sabit: return "Sabit eşik"
        case .ortak: return "Ortak IF"
        case .cihaz: return "Cihaz bazlı IF"
        }
    }

    var aciklama: String {
        switch self {
        case .sabit: return "Her özellik için normal günün 99. yüzdeliği sınır kabul edilir."
        case .ortak: return "Bütün cihazlar için tek bir Isolation Forest modeli."
        case .cihaz: return "Geçmişi olan her cihaz için ayrı model; yeni cihazlar ortak modelle puanlanır."
        }
    }

    var renk: Color {
        switch self {
        case .sabit: return Color(hex: 0x8C8C8C)
        case .ortak: return Color(hex: 0x4C78A8)
        case .cihaz: return Color(hex: 0xE45756)
        }
    }
}

enum Tema {
    static let normal = Color(hex: 0x54A24B)
    static let dikkat = Color(hex: 0xE8A33D)
    static let alarm = Color(hex: 0xE45756)
    static let sessiz = Color.secondary.opacity(0.45)

    static func tur(_ t: String) -> Color {
        switch t {
        case "Bot": return Color(hex: 0x9467BD)
        case "DDoS": return Color(hex: 0xF58518)
        default: return Color(hex: 0x2A9D8F)
        }
    }
}

enum Durumu: Int, Comparable {
    case sessiz, normal, dikkat, alarm
    static func < (a: Durumu, b: Durumu) -> Bool { a.rawValue < b.rawValue }

    var renk: Color {
        switch self {
        case .sessiz: return Tema.sessiz
        case .normal: return Tema.normal
        case .dikkat: return Tema.dikkat
        case .alarm: return Tema.alarm
        }
    }

    var ad: String {
        switch self {
        case .sessiz: return "Etkinlik yok"
        case .normal: return "Olağan"
        case .dikkat: return "Olağan dışına yakın"
        case .alarm: return "Alarm"
        }
    }
}

/// Aynı cihazda art arda gelen alarm pencerelerinin birleştirilmiş hâli.
struct Alarm: Identifiable, Hashable {
    let id: Int
    let cihaz: Int
    let bas: Int
    var son: Int
    var tepe: Double
    var tepePencere: Int
    var pencereSayisi: Int
    var etiketli: [Int: Int]   // tür -> pencere sayısı

    var baskinTur: Int? { etiketli.max { $0.value < $1.value }?.key }
}

// MARK: - Yardımcılar

extension Color {
    init(hex: UInt32) {
        self.init(red: Double((hex >> 16) & 0xFF) / 255,
                  green: Double((hex >> 8) & 0xFF) / 255,
                  blue: Double(hex & 0xFF) / 255)
    }
}

enum Bicim {
    static let tr = Locale(identifier: "tr_TR")

    static func sayi(_ x: Double, _ basamak: Int = 1) -> String {
        x.formatted(.number.precision(.fractionLength(0...basamak)).locale(tr))
    }

    static func tamsayi(_ x: Int) -> String {
        x.formatted(.number.locale(tr))
    }

    static func yuzde(_ x: Double, _ basamak: Int = 0) -> String {
        "%" + sayi(x * 100, basamak)
    }

    static func bayt(_ x: Double) -> String {
        ByteCountFormatter.string(fromByteCount: Int64(x), countStyle: .binary)
    }

    static func sure(_ sn: Int) -> String {
        if sn < 60 { return "\(sn) sn" }
        if sn < 3600 { return "\(sn / 60) dk \(sn % 60 == 0 ? "" : "\(sn % 60) sn")".trimmingCharacters(in: .whitespaces) }
        return "\(sn / 3600) sa \((sn % 3600) / 60) dk"
    }
}

/// Doğrulama yüzdeliğini (0–100) okunabilir bir log ölçeğine çevirir:
/// %90 → 1, %99 → 2, %99,9 → 3.
func seviye(_ yuzdelik: Double) -> Double {
    -log10(max(1 - yuzdelik / 100, 0.0005))
}
