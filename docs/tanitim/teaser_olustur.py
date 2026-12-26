"""Bitirme projesi ve Ağ Gözlem macOS prototipi için akademik proje tanıtım PDF'i: docs/tanitim/proje_tanitim.pdf

    .venv/bin/python docs/tanitim/teaser_olustur.py

Ekran görüntüleri: docs/film/varliklar/uygulama_*.png (uygulamanın gerçek ekranları).
Sayılar docs/ilk_deney_notlari.md (düzeltilmiş etiketler, %1 bütçe) ile aynıdır.
"""
import math
from pathlib import Path

from PIL import Image
from reportlab.lib.colors import HexColor, Color
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader

KOK = Path(__file__).resolve().parents[2]
KLASOR = Path(__file__).resolve().parent
CIKTI = KLASOR / "proje_tanitim.pdf"
EKRAN = KOK / "docs" / "film" / "varliklar"
GECICI = KLASOR / "build"

SW, SH = 960, 540  # 16:9 yatay sayfa (pt)

AVENIR = "/System/Library/Fonts/Avenir Next.ttc"
for ad, i in [("R", 7), ("M", 5), ("D", 2), ("B", 0), ("H", 8), ("UL", 10)]:
    pdfmetrics.registerFont(TTFont(ad, AVENIR, subfontIndex=i))
pdfmetrics.registerFont(TTFont("Mono", "/System/Library/Fonts/Menlo.ttc", subfontIndex=0))

ARKA = HexColor("#ffffff")
YUZEY = HexColor("#f3f6fa")
CIZGI = HexColor("#d3dae4")
METIN = HexColor("#0f1b2d")
SOLUK = HexColor("#4b5b73")
CAMGOBEGI = HexColor("#1d5f99")
KIRMIZI = HexColor("#d9534f")
YESIL = HexColor("#4ade80")
SARI = HexColor("#fbbf24")
MOR = HexColor("#a78bfa")
MAVI = HexColor("#4f79a8")
GRI = HexColor("#8c8c8c")


# ------------------------------------------------------------ yardımcılar
def kirp(ad, kutu, cikti):
    GECICI.mkdir(exist_ok=True)
    yol = GECICI / cikti
    Image.open(EKRAN / ad).crop(kutu).save(yol)
    return yol


def arka_plan(c, isik=False):
    c.setFillColor(ARKA)
    c.rect(0, 0, SW, SH, fill=1, stroke=0)
    if isik:
        # yumuşak renk parlamaları
        for x, y, r, renk, a in [(SW * 0.85, SH * 0.9, 380, CAMGOBEGI, 0.07),
                                 (SW * 0.1, SH * 0.05, 320, MOR, 0.06)]:
            for k in range(14):
                c.setFillColor(Color(renk.red, renk.green, renk.blue, alpha=a / 14 * 2))
                c.circle(x, y, r * (1 - k / 14), fill=1, stroke=0)


def yazi(c, x, y, s, font="R", boyut=12, renk=METIN, hiza="sol", alfa=1.0):
    c.setFillColor(Color(renk.red, renk.green, renk.blue, alpha=alfa))
    c.setFont(font, boyut)
    {"sol": c.drawString, "orta": c.drawCentredString, "sag": c.drawRightString}[hiza](x, y, s)


def paragraf(c, x, y, metin, font="R", boyut=12, renk=SOLUK, genislik=300, aralik=1.45):
    satirlar, satir = [], ""
    for kelime in metin.split():
        deneme = (satir + " " + kelime).strip()
        if pdfmetrics.stringWidth(deneme, font, boyut) > genislik:
            satirlar.append(satir)
            satir = kelime
        else:
            satir = deneme
    satirlar.append(satir)
    for i, s in enumerate(satirlar):
        yazi(c, x, y - i * boyut * aralik, s, font, boyut, renk)
    return y - len(satirlar) * boyut * aralik


def yuvarlak_resim(c, yol, x, y, w, h, r=10, golge=True, kenar=CIZGI):
    if golge:
        for k in range(10, 0, -1):
            c.setFillColor(Color(0, 0, 0, alpha=0.035))
            c.roundRect(x - k, y - k - 6, w + 2 * k, h + 2 * k, r + k, fill=1, stroke=0)
    c.saveState()
    p = c.beginPath()
    p.roundRect(x, y, w, h, r)
    c.clipPath(p, stroke=0, fill=0)
    c.setFillAlpha(1)
    c.setStrokeAlpha(1)
    c.drawImage(ImageReader(str(yol)), x, y, w, h, preserveAspectRatio=False, mask="auto")
    c.restoreState()
    c.setStrokeColor(kenar)
    c.setStrokeAlpha(1)
    c.setLineWidth(1)
    c.roundRect(x, y, w, h, r, fill=0, stroke=1)


def etiket(c, x, y, s, renk, font="D", boyut=9, dolu=False):
    w = pdfmetrics.stringWidth(s, font, boyut) + 16
    c.setFillColor(Color(renk.red, renk.green, renk.blue, alpha=1 if dolu else 0.14))
    c.setStrokeColor(renk)
    c.setLineWidth(0.8)
    c.roundRect(x, y, w, boyut + 9, (boyut + 9) / 2, fill=1, stroke=0 if dolu else 1)
    yazi(c, x + 8, y + 5.6, s, font, boyut, ARKA if dolu else renk)
    return w


def numara(c, x, y, n, renk=SARI):
    c.setFillColor(renk)
    c.circle(x, y, 9, fill=1, stroke=0)
    c.setStrokeColor(HexColor("#ffffff"))
    c.setLineWidth(1.5)
    c.circle(x, y, 9, fill=0, stroke=1)
    yazi(c, x, y - 3.4, str(n), "B", 10, HexColor("#ffffff") if renk != SARI else HexColor("#0f1b2d"), "orta")


def simge(c, x, y, boyut):
    """Uygulama simgesi (vektör): yuvarlak kare, merkez düğüm, alarm veren düğüm."""
    s = boyut / 100
    c.saveState()
    c.translate(x, y)
    c.scale(s, s)
    c.setFillColor(HexColor("#1b2b45"))
    c.setStrokeColor(HexColor("#2f4466"))
    c.setLineWidth(1.5)
    c.roundRect(0, 0, 100, 100, 23, fill=1, stroke=1)
    merkez = (42, 48)
    uydular = [(25, 66), (47, 79), (20, 42), (37, 24), (60, 33), (64, 55)]
    c.setStrokeColor(HexColor("#7d93b5"))
    c.setLineWidth(1.6)
    for ux, uy in uydular:
        c.line(merkez[0], merkez[1], ux, uy)
    c.line(merkez[0], merkez[1], 75, 70)
    c.setStrokeColor(KIRMIZI)
    c.setLineWidth(2.2)
    c.line(64, 55, 75, 70)
    for r, a in [(15, 0.25), (11.5, 0.45)]:
        c.setStrokeColor(Color(KIRMIZI.red, KIRMIZI.green, KIRMIZI.blue, alpha=a))
        c.setLineWidth(1.6)
        c.circle(75, 70, r, fill=0, stroke=1)
    c.setStrokeColor(HexColor("#ffffff"))
    c.setLineWidth(1.4)
    for ux, uy in uydular:
        c.setFillColor(HexColor("#4fa35a"))
        c.circle(ux, uy, 5.2, fill=1, stroke=1)
    c.setFillColor(HexColor("#4a76a8"))
    c.circle(*merkez, 8, fill=1, stroke=1)
    c.setFillColor(KIRMIZI)
    c.circle(75, 70, 7, fill=1, stroke=1)
    c.restoreState()


def alt_bilgi(c, no):
    c.setFillColor(CIZGI)
    c.rect(40, 36, SW - 80, 0.6, fill=1, stroke=0)
    yazi(c, 40, 22, "Melih Şenel · Lisans bitirme projesi", "R", 8.5, SOLUK)
    yazi(c, SW / 2, 22, "Cihaz Davranışına Dayalı Ağ Trafiği Anormallik Tespiti", "R", 8.5, SOLUK, "orta")
    yazi(c, SW - 40, 22, f"{no} / 5", "M", 8.5, SOLUK, "sag")


def bolum(c, x, y, ust, baslik, renk=CAMGOBEGI):
    yazi(c, x, y, ust.upper(), "D", 9, renk)
    yazi(c, x, y - 32, baslik, "D", 22, METIN)
    c.setFillColor(CIZGI)
    c.rect(x, y - 46, SW - 2 * x, 0.8, fill=1, stroke=0)


# ------------------------------------------------------------ sayfalar
def sekil_yazisi(c, x, y, s, genislik):
    paragraf(c, x, y, s, "R", 9, SOLUK, genislik, 1.35)


def maddeler(c, x, y, liste, genislik, boyut=10.5, renk=SOLUK, ara=8):
    for m in liste:
        c.setFillColor(CAMGOBEGI)
        c.circle(x + 3, y + boyut * 0.32, 1.8, fill=1, stroke=0)
        y = paragraf(c, x + 14, y, m, "R", boyut, renk, genislik - 14, 1.38) - ara
    return y


def sayfa_kapak(c):
    arka_plan(c)
    c.setFillColor(CAMGOBEGI)
    c.rect(0, SH - 6, SW, 6, fill=1, stroke=0)
    etiket(c, 56, 440, "LİSANS BİTİRME PROJESİ", CAMGOBEGI, "D", 9)
    y = paragraf(c, 56, 396, "Cihaz Davranışına Dayalı Ağ Trafiği Anormallik Tespiti", "B", 27, METIN, 330, 1.2)
    paragraf(c, 56, y - 8, "Ağ Gözlem: bulguların incelenmesi için geliştirilen macOS görselleştirme prototipi",
             "M", 13, SOLUK, 330, 1.4)
    c.setFillColor(CIZGI)
    c.rect(56, 176, 330, 0.8, fill=1, stroke=0)
    yazi(c, 56, 150, "Melih Şenel", "D", 12, METIN)
    yazi(c, 56, 133, "Kırşehir Ahi Evran Üniversitesi", "R", 10.5, SOLUK)
    yazi(c, 56, 117, "Proje tanıtım belgesi · Kasım 2026", "R", 10.5, SOLUK)
    yazi(c, 56, 70, "Anahtar kelimeler: anormallik tespiti, Isolation Forest, Zeek, CICIDS2017,", "R", 9, SOLUK)
    yazi(c, 56, 57, "cihaz profili, yanlış alarm", "R", 9, SOLUK)
    w = 500
    h = w * 956 / 1600
    yuvarlak_resim(c, EKRAN / "uygulama_ddos.png", 420, 196, w, h, r=8)
    sekil_yazisi(c, 420, 180, "Şekil 1. Ağ Gözlem prototipi: CICIDS2017 Cuma kaydının 16:09:30 anı (DDoS saldırısı "
                              "sırasında). Görüntülenen veriler deneysel bulgulardır.", w)


def sayfa_tanis(c):
    arka_plan(c)
    bolum(c, 40, 478, "1 · Problem ve araştırma sorusu", "Neden cihaz bazlı bir yaklaşım?")
    y = paragraf(c, 40, 408, "Ağ anormallik tespitinde sık kullanılan yaklaşımlar tüm cihazlara aynı eşiği ya da "
                             "tek bir ortak modeli uygular. Oysa cihazların olağan trafik düzeyleri birbirinden çok "
                             "farklıdır: yoğun bir sunucunun olağan davranışı alarm üretebilirken, az trafikli bir "
                             "istemcideki belirgin bir değişim gözden kaçabilir.", "R", 11, SOLUK, 420)
    c.setFillColor(YUZEY)
    c.setStrokeColor(CIZGI)
    c.roundRect(40, y - 72, 420, 62, 8, fill=1, stroke=1)
    c.setFillColor(CAMGOBEGI)
    c.rect(40, y - 72, 3, 62, fill=1, stroke=0)
    yazi(c, 54, y - 26, "Araştırma sorusu", "D", 10, CAMGOBEGI)
    paragraf(c, 54, y - 42, "Cihaza özgü normal profiller, sabit eşik ve ortak modele göre benzer tespit oranında "
                            "yanlış alarm sayısını azaltır mı?", "M", 11, METIN, 395, 1.35)
    y -= 102
    yazi(c, 40, y, "Prototipin rolü", "D", 13, METIN)
    maddeler(c, 40, y - 20, [
        "Ağ haritası: iç ağ ile dış adresler arasındaki bağlantıları ve alarm durumunu gösterir.",
        "Zaman akışı: bir günlük kayıt hızlandırılmış olarak yeniden oynatılır (1×–300×).",
        "Sapma göstergeleri: seçilen cihazın özelliklerini kendi normal üst sınırıyla karşılaştırır.",
    ], 420, 10.5)
    harita = kirp("uygulama_ddos.png", (300, 300, 1210, 690), "harita.png")
    akis = kirp("uygulama_ddos.png", (290, 120, 1600, 300), "akis.png")
    sapma = kirp("uygulama_ddos.png", (1150, 690, 1600, 905), "sapma.png")
    yuvarlak_resim(c, akis, 490, 364, 430, 430 * 180 / 1310, r=6)
    yuvarlak_resim(c, harita, 490, 168, 430, 430 * 390 / 910, r=6)
    yuvarlak_resim(c, sapma, 490, 56, 210, 210 * 215 / 450, r=6)
    sekil_yazisi(c, 716, 148, "Şekil 2. Prototipten kesitler: günlük alarm akışı (üst), ağ haritası (orta) ve "
                              "gözlenen sapmalar paneli (sol alt).", 184)
    alt_bilgi(c, 2)


def sayfa_tur(c):
    arka_plan(c)
    bolum(c, 40, 478, "2 · Yöntem ve prototip arayüzü", "Veriden alarma: analiz hattı")
    adimlar = ["PCAP", "Zeek conn.log", "Cihaz × 30 sn\n13 özellik", "Model puanı", "Eşik (doğrulama)", "Alarm"]
    bx, bw, gap = 40, 92, 14
    for i, s in enumerate(adimlar):
        x = bx + i * (bw + gap)
        c.setFillColor(YUZEY)
        c.setStrokeColor(CIZGI)
        c.roundRect(x, 380, bw, 36, 6, fill=1, stroke=1)
        satirlar = s.split("\n")
        for k, st in enumerate(satirlar):
            yazi(c, x + bw / 2, (395 if len(satirlar) == 1 else 401 - k * 12), st, "D", 9, METIN, "orta")
        if i:
            c.setStrokeColor(SOLUK)
            c.setLineWidth(1)
            c.line(x - gap + 2, 398, x - 3, 398)
            c.setFillColor(SOLUK)
            p = c.beginPath()
            p.moveTo(x - 2, 398); p.lineTo(x - 7, 401); p.lineTo(x - 7, 395); p.close()
            c.drawPath(p, fill=1, stroke=0)
    w = 500
    h = w * 956 / 1600
    x0, y0 = 40, 62
    yuvarlak_resim(c, EKRAN / "uygulama_ddos.png", x0, y0, w, h, r=6)

    def nokta(px, py):
        return x0 + w * px / 1600, y0 + h * (1 - py / 956)

    isaretler = [
        ((552, 76), "Oynatma denetimleri", "Kayıt 1×–300× hızla yeniden oynatılır; yöntem ve yanlış alarm bütçesi seçilir."),
        ((1203, 150), "Özet göstergeler", "Alarm sayısı, yakalanan saldırı penceresi oranı ve saatlik yanlış alarm."),
        ((1012, 392), "Ağ haritası", "Düğüm rengi anormallik düzeyini, çizgi kalınlığı bağlantı sayısını gösterir."),
        ((1400, 330), "Alarm listesi", "Zaman, cihaz ve anormallik yüzdeliği; gerçek etiketler yalnızca değerlendirme için."),
        ((1355, 712), "Gözlenen sapmalar", "Özelliklerin normal üst sınıra oranı (ör. bağlantı sayısı 5,3×). "
                                            "Nedensel açıklama değil, gözlenen değişimdir."),
    ]
    for i, ((px, py), _, _) in enumerate(isaretler, 1):
        numara(c, *nokta(px, py), i)
    yazi(c, 590, 346, "Arayüz bileşenleri", "D", 12, METIN)
    y = 322
    for i, (_, baslik, aciklama) in enumerate(isaretler, 1):
        numara(c, 600, y + 4, i)
        yazi(c, 618, y, baslik, "D", 11, METIN)
        y = paragraf(c, 618, y - 14, aciklama, "R", 9.5, SOLUK, 300, 1.32) - 12
    sekil_yazisi(c, 40, 48, "Şekil 3. Analiz hattı ve prototipin ana ekranı (CICIDS2017, Cuma 16:09:30). "
                            "Pencere: 30 sn; cihaz: bağlantıyı başlatan IP adresi.", 520)
    alt_bilgi(c, 3)


def sayfa_sonuc(c):
    arka_plan(c)
    bolum(c, 40, 478, "3 · Deney düzeni ve ön bulgular", "Üç yöntemin karşılaştırılması")
    paragraf(c, 40, 408, "Eğitim: Pazartesi ilk 5 saat (yalnızca normal trafik). Eşik seçimi: Pazartesi son 3 saat "
                         "(doğrulama). Son test: Cuma (Bot, PortScan, DDoS). Eşikler doğrulama verisinde %1 yanlış "
                         "alarm bütçesine göre belirlendi; test verisine bakılarak hiçbir ayar değiştirilmedi.",
             "R", 10.5, SOLUK, 880)
    basliklar = ["Yöntem", "Yanlış alarm/saat", "Alarm kesinliği", "ROC-AUC", "Bot", "DDoS", "PortScan"]
    satirlar = [("Sabit eşik", GRI, ["13,3", "0,460", "0,764", "%1,1", "%100", "%44,3"]),
                ("Ortak Isolation Forest", MAVI, ["14,0", "0,745", "0,846", "%20,9", "%43,5", "%42,3"]),
                ("Cihaz bazlı Isolation Forest", KIRMIZI, ["13,1", "0,837", "0,838", "%29,3", "%15,0", "%36,0"])]
    xs = [40, 270, 380, 480, 570, 650, 730]
    ty = 340
    yazi(c, 40, ty + 24, "Tablo 1. Düzeltilmiş etiketlerle Cuma test sonuçları (%1 bütçe, 5 tekrarın ortalaması). "
                          "Son üç sütun: yakalanan saldırı penceresi oranı.", "R", 9, SOLUK)
    c.setFillColor(METIN)
    c.rect(40, ty + 14, 760, 1.2, fill=1, stroke=0)
    for x, b in zip(xs, basliklar):
        yazi(c, x, ty, b, "D", 9.5, METIN)
    c.setFillColor(CIZGI)
    c.rect(40, ty - 8, 760, 0.8, fill=1, stroke=0)
    for k, (ad, renk, degerler) in enumerate(satirlar):
        y = ty - 28 - k * 22
        c.setFillColor(renk)
        c.circle(45, y + 3.5, 3.5, fill=1, stroke=0)
        yazi(c, 56, y, ad, "M", 10, METIN)
        for x, v in zip(xs[1:], degerler):
            yazi(c, x, y, v, "R", 10, METIN)
    c.setFillColor(METIN)
    c.rect(40, ty - 82, 760, 1.2, fill=1, stroke=0)

    yazi(c, 40, 226, "Değerlendirme", "D", 13, METIN)
    maddeler(c, 40, 204, [
        "Aynı bütçede yanlış alarm sayıları yöntemler arasında benzerdir; hipotez bu biçimiyle desteklenmemiştir.",
        "Cihaz bazlı model, geçmişi bilinen cihazlardaki davranış değişimini (Bot) daha yüksek oranda yakalamıştır.",
        "Geçmişi olmayan bir adresten gelen hacimsel saldırıda (DDoS) en basit yöntem olan sabit eşik daha başarılıdır.",
    ], 420, 10)
    yazi(c, 490, 226, "Etiket kalitesine ilişkin bulgu", "D", 13, METIN)
    maddeler(c, 490, 204, [
        "Resmî etiketler Bot trafiğini 12:59'da sonlandırmaktadır; Zeek kayıtları enfekte beş makinenin komuta "
        "sunucusuyla 17:00'ye kadar iletişim kurduğunu göstermektedir.",
        "Belgelere dayalı bir kuralla düzeltilmiş bir etiket sürümü oluşturulmuş, iki sürümün sonuçları da "
        "raporlanmıştır.",
    ], 430, 10)
    alt_bilgi(c, 4)


def sayfa_yakinda(c):
    arka_plan(c)
    bolum(c, 40, 478, "4 · Sınırlılıklar ve gelecek çalışmalar", "Sonuçların kapsamı ve sonraki adımlar")
    yazi(c, 40, 400, "Sınırlılıklar", "D", 13, METIN)
    maddeler(c, 40, 378, [
        "Tek eğitim ve tek test günü kullanılmıştır; sonuçlar ön bulgu niteliğindedir ve genellenemez.",
        "Test gününde dokuz saldırı olayı bulunduğundan olay bazlı ölçütler kabadır.",
        "Tekrarlar yalnızca rastgele tohumu değiştirir; oturumlar arası değişkenliği temsil etmez.",
        "Bot etiket düzeltmesi veri setinin yazarlarınca doğrulanmamıştır.",
        "CICIDS2017, 2017'de kontrollü ortamda üretilmiş bir veri setidir.",
    ], 400, 10.5)
    yazi(c, 490, 400, "Gelecek çalışmalar", "D", 13, METIN)
    isler = [("Ek test oturumları", "Salı–Perşembe kayıtlarıyla değişkenlik ve güven aralıklarının hesaplanması."),
             ("Yeni cihaz politikası", "Geçmişi olmayan cihazlar için ayrı eşik ya da ortak model ağırlığı."),
             ("Hibrit yaklaşım", "Sabit eşik ile cihaz bazlı modelin birleştirilmesi."),
             ("Sanal laboratuvar deneyleri", "UTM üzerinde izole bir ağda, bağımsız olay günlüğüyle etiketlenmiş veri.")]
    y = 376
    for i, (b, a) in enumerate(isler, 1):
        numara(c, 500, y + 4, i, CAMGOBEGI)
        yazi(c, 518, y, b, "D", 11, METIN)
        y = paragraf(c, 518, y - 15, a, "R", 10, SOLUK, 390, 1.35) - 12
    c.setFillColor(YUZEY)
    c.setStrokeColor(CIZGI)
    c.roundRect(40, 52, SW - 80, 74, 8, fill=1, stroke=1)
    simge(c, 56, 64, 50)
    yazi(c, 122, 100, "Ağ Gözlem prototipi", "D", 13, METIN)
    yazi(c, 122, 82, "SwiftUI ile geliştirilmiştir · macOS 14 ve sonrası · veriler deney çıktılarından üretilir "
                     "(src/uygulama_verisi.py)", "R", 9.5, SOLUK)
    yazi(c, 122, 66, "Melih Şenel · Kırşehir Ahi Evran Üniversitesi · Lisans bitirme projesi", "R", 9.5, SOLUK)
    alt_bilgi(c, 5)


def main():
    c = canvas.Canvas(str(CIKTI), pagesize=(SW, SH))
    c.setTitle("Cihaz Davranışına Dayalı Ağ Trafiği Anormallik Tespiti — Proje Tanıtımı")
    c.setAuthor("Melih Şenel")
    c.setSubject("Lisans bitirme projesi tanıtım belgesi ve Ağ Gözlem prototipi")
    for f in (sayfa_kapak, sayfa_tanis, sayfa_tur, sayfa_sonuc, sayfa_yakinda):
        f(c)
        c.showPage()
    c.save()
    print(f"Hazır: {CIKTI}")


if __name__ == "__main__":
    main()
