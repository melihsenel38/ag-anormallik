"""İlerleme raporu PDF'ini üretir: docs/rapor/ilerleme_raporu.pdf

Sayılar experiments/ altındaki sonuç dosyalarından okunur.
    .venv/bin/python docs/rapor/rapor_olustur.py
"""
import glob
import json
import re
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (Image, KeepTogether, PageBreak, Paragraph,
                                SimpleDocTemplate, Spacer, Table, TableStyle)

KOK = Path(__file__).resolve().parents[2]
# --birlesik: Yöntem, Sorunlar, Bulgular, Tartışma ve Sınırlılıklar ayrı bölüm değil,
# "3. Rapor Döneminde Yapılan Çalışmalar" bölümünün alt başlıkları olur.
BIRLESIK = "--birlesik" in sys.argv
CIKTI = Path(__file__).with_name("ilerleme_raporu_birlesik.pdf" if BIRLESIK else "ilerleme_raporu.pdf")
GORSEL = Path(__file__).with_name("gorseller")
GORSEL.mkdir(exist_ok=True)

SUP = "/System/Library/Fonts/Supplemental/"
pdfmetrics.registerFont(TTFont("TNR", SUP + "Times New Roman.ttf"))
pdfmetrics.registerFont(TTFont("TNR-B", SUP + "Times New Roman Bold.ttf"))
pdfmetrics.registerFont(TTFont("TNR-I", SUP + "Times New Roman Italic.ttf"))
pdfmetrics.registerFont(TTFont("TNR-BI", SUP + "Times New Roman Bold Italic.ttf"))
pdfmetrics.registerFontFamily("TNR", normal="TNR", bold="TNR-B", italic="TNR-I", boldItalic="TNR-BI")
# Grafikler önceki sürümdeki gibi kalır
plt.rcParams["font.family"] = "Arial"

SIYAH = colors.black
N = ParagraphStyle("N", fontName="TNR", fontSize=11.5, leading=17, alignment=TA_JUSTIFY,
                   spaceAfter=6, firstLineIndent=0.6 * cm)
N0 = ParagraphStyle("N0", parent=N, firstLineIndent=0)
NOT = ParagraphStyle("NOT", parent=N0, fontName="TNR-I", fontSize=10.5, leading=14.5)
ALTYAZI = ParagraphStyle("AY", parent=N0, fontSize=10, leading=13, alignment=TA_JUSTIFY,
                         spaceBefore=3, spaceAfter=10)
TBASLIK = ParagraphStyle("TB", parent=N0, fontSize=10.5, leading=13.5, spaceBefore=8,
                         spaceAfter=4, keepWithNext=1)
H1 = ParagraphStyle("H1", fontName="TNR-B", fontSize=12.5, leading=16, spaceBefore=16,
                    spaceAfter=8, keepWithNext=1)
H3 = ParagraphStyle("H3", fontName="TNR-BI", fontSize=11.5, leading=15, spaceBefore=8,
                    spaceAfter=3, keepWithNext=1)
H2 = ParagraphStyle("H2", fontName="TNR-B", fontSize=11.5, leading=15, spaceBefore=10,
                    spaceAfter=4, keepWithNext=1)
MAD = ParagraphStyle("M", parent=N0, leftIndent=0.9 * cm, bulletIndent=0.3 * cm, spaceAfter=3, bulletFontName="TNR", bulletFontSize=11.5)
KAY = ParagraphStyle("KAY", parent=N0, fontSize=11, leading=15, leftIndent=1 * cm,
                     firstLineIndent=-1 * cm, alignment=TA_LEFT, spaceAfter=5)
HUCRE = ParagraphStyle("H", fontName="TNR", fontSize=10, leading=12.5)
HUCRE_B = ParagraphStyle("HB", parent=HUCRE, fontName="TNR-B")

YONTEM = {"sabit_esik": "Sabit eşik", "ortak_if": "Ortak IF", "cihaz_bazli_if": "Cihaz bazlı IF"}
SIRA = ["sabit_esik", "ortak_if", "cihaz_bazli_if"]
RENK = {"sabit_esik": "#8c8c8c", "ortak_if": "#4c78a8", "cihaz_bazli_if": "#e45756"}

_tablo_no = [0]
_sekil_no = [0]


# Metin içi atıf → kaynakça girdisi (tıklanabilir iç bağlantı)
ATIFLAR = [("engelen", r"Engelen[^()<]{0,30}?(?:\(2021\)|2021)"),
           ("lakhina", r"Lakhina[^()<]{0,30}?(?:\(2004\)|2004)"),
           ("liu", r"Liu vd\.,? (?:\(2008\)|2008)"),
           ("meidan", r"Meidan vd\.,? (?:\(2018\)|2018)"),
           ("mirsky", r"Mirsky vd\.,? (?:\(2018\)|2018)"),
           ("pedregosa", r"Pedregosa vd\.,? (?:\(2011\)|2011)"),
           ("sharafaldin", r"Sharafaldin vd\.,? (?:\(2018\)|2018)"),
           ("sommer", r"Sommer ve Paxson,? (?:\(2010\)|2010)"),
           ("zeek", r"Zeek Project, t\.y\.")]


def atiflari_bagla(t):
    for anahtar, desen in ATIFLAR:
        t = re.sub(desen, lambda m: f'<a href="#kay_{anahtar}" color="#1f3f73">{m.group(0)}</a>', t)
    return t


def birlesik_basliklar():
    return {
        "6. BULGULAR": ("3.10. Deneysel Bulgular", H2),
        "7. TARTIŞMA": ("3.11. Tartışma", H2),
        "8. SINIRLILIKLAR": ("3.12. Sınırlılıklar", H2),
    }


def bulunma(n):
    """Türkçe bulunma eki: Tablo 6'da, Tablo 7'de, Şekil 3'te."""
    return {0: "'da", 1: "'de", 2: "'de", 3: "'te", 4: "'te", 5: "'te", 6: "'da", 7: "'de",
            8: "'de", 9: "'da"}[n % 10] if n % 10 or n == 0 else "'da"


def p(t, s=N):
    if BIRLESIK:
        t, s = birlesik_basliklar().get(t, (t, s))
        t = t.replace("(Bölüm 6)", "(Bölüm 3.8)")
    if s.name != "KAY":
        t = atiflari_bagla(t)
    return Paragraph(t, s)


def maddeler(liste, isaret="–"):
    return [Paragraph(atiflari_bagla(m), MAD, bulletText=isaret) for m in liste]


def sirali(liste):
    return [Paragraph(atiflari_bagla(m), MAD, bulletText=f"{chr(97 + i)})") for i, m in enumerate(liste)]


def tablo(baslik, veri, genislik):
    """Akademik (yalnız yatay çizgili) tablo; başlık tablonun üstünde."""
    _tablo_no[0] += 1
    hucreler = [[p(str(h), HUCRE_B if i == 0 else HUCRE) for h in satir]
                for i, satir in enumerate(veri)]
    t = Table(hucreler, colWidths=genislik, repeatRows=1, hAlign="CENTER")
    t.setStyle(TableStyle([
        ("LINEABOVE", (0, 0), (-1, 0), 1.1, SIYAH),
        ("LINEBELOW", (0, 0), (-1, 0), 0.5, SIYAH),
        ("LINEBELOW", (0, -1), (-1, -1), 1.1, SIYAH),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    return KeepTogether([p(f"<b>Tablo {_tablo_no[0]}.</b> {baslik}", TBASLIK), t, Spacer(1, 8)])


def sekil(yol, oran, aciklama, genislik=15.5 * cm):
    _sekil_no[0] += 1
    return KeepTogether([Spacer(1, 4), Image(str(yol), width=genislik, height=genislik * oran),
                         p(f"<b>Şekil {_sekil_no[0]}.</b> {aciklama}", ALTYAZI)])


def sonuc_oku(etiket):
    d = glob.glob(str(KOK / f"experiments/cicids2017_{etiket}_*"))[0]
    s = pd.read_csv(Path(d) / "sonuclar.csv")
    return s.groupby(["hedef_yanlis_alarm", "yontem"]).mean(numeric_only=True), \
        json.loads((Path(d) / "ayarlar.json").read_text())


resmi, _ = sonuc_oku("resmi")
duz, ayar = sonuc_oku("duzeltilmis")


def yuzde(x):
    return f"%{x * 100:.0f}"


def sonuc_tablosu(baslik, df, butce):
    satirlar = [["Yöntem", "Yanlış alarm/saat", "Alarm kesinliği", "ROC-AUC",
                 "Bot", "DDoS", "PortScan"]]
    for y in SIRA:
        r = df.loc[(butce, y)]
        satirlar.append([YONTEM[y], f"{r.yanlis_alarm_saat_basi:.1f}".replace(".", ","),
                         f"{r.alarm_precision:.2f}".replace(".", ","),
                         f"{r.roc_auc:.3f}".replace(".", ","), yuzde(r.yakalama_Bot),
                         yuzde(r.yakalama_DDoS), yuzde(r.yakalama_PortScan)])
    return tablo(baslik, satirlar,
                 [3.0 * cm, 2.5 * cm, 2.4 * cm, 2.2 * cm, 1.6 * cm, 1.7 * cm, 2.1 * cm])


# ---------- Grafikler ----------
def grafik_yakalama():
    fig, ax = plt.subplots(1, 2, figsize=(9, 3.3))
    turler = ["Bot", "DDoS", "PortScan"]
    w = 0.26
    for i, y in enumerate(SIRA):
        r = duz.loc[(0.01, y)]
        ax[0].bar([j + (i - 1) * w for j in range(3)],
                  [r[f"yakalama_{t}"] * 100 for t in turler], w, label=YONTEM[y], color=RENK[y])
    ax[0].set_xticks(range(3), turler)
    ax[0].set_ylabel("Yakalanan saldırı penceresi (%)")
    ax[0].set_title("Saldırı türüne göre yakalama (%1 bütçe)", fontsize=10)
    ax[0].legend(fontsize=8, frameon=False)
    butceler = [0.005, 0.01, 0.02]
    for y in SIRA:
        ax[1].plot([duz.loc[(b, y)].yanlis_alarm_saat_basi for b in butceler],
                   [duz.loc[(b, y)].yakalama_Bot * 100 for b in butceler],
                   "o-", color=RENK[y], label=YONTEM[y])
    ax[1].set_xlabel("Cuma günü yanlış alarm / saat")
    ax[1].set_ylabel("Bot pencere yakalama (%)")
    ax[1].set_title("Bot: yanlış alarm – yakalama dengesi", fontsize=10)
    for a in ax:
        a.spines[["top", "right"]].set_visible(False)
        a.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    yol = GORSEL / "yakalama.png"
    fig.savefig(yol, dpi=200)
    plt.close(fig)
    return yol


def grafik_bot_saat():
    # Analiz çıktısı (2026-10-06): cihaz bazlı IF, %1 bütçe, resmî etiketle
    # "normal" sayılan pencerelerde enfekte 5 makinedeki alarm oranı ve
    # bu makinelerden C&C sunucusuna (205.174.165.73) giden bağlantı sayısı.
    saat = [9, 10, 11, 12, 13, 14, 15, 16, 17]
    alarm = [1, 1, 1, 1, 20, 18, 18, 32, 11]
    cc = [0, 724, 726, 756, 735, 756, 750, 503, 14]
    fig, ax = plt.subplots(figsize=(9, 3.2))
    ax.bar(saat, cc, color="#c9d6e3", label="C&C bağlantı sayısı (Zeek)")
    ax.set_ylabel("C&C bağlantısı / saat")
    ax.axvspan(12.5, 17.5, color="#ffe9b3", alpha=0.5, zorder=0)
    ax.text(15, 820, "Resmî etikette 'BENIGN'", ha="center", fontsize=8.5)
    ax.text(10.7, 820, "Resmî etikette 'Bot'", ha="center", fontsize=8.5)
    ax.set_ylim(0, 900)
    ax2 = ax.twinx()
    ax2.plot(saat, alarm, "o-", color="#e45756", label="Alarm oranı (%)")
    ax2.set_ylabel("Etiketsiz pencerede alarm (%)")
    ax2.set_ylim(0, 40)
    ax.set_xlabel("Yerel saat (7 Temmuz 2017, Cuma)")
    ax.set_xticks(saat)
    h1, l1 = ax.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    ax.legend(h1 + h2, l1 + l2, fontsize=8, frameon=False, loc="upper center",
              bbox_to_anchor=(0.5, -0.2), ncol=2)
    for a in (ax, ax2):
        a.spines[["top"]].set_visible(False)
    fig.tight_layout()
    yol = GORSEL / "bot_saat.png"
    fig.savefig(yol, dpi=200)
    plt.close(fig)
    return yol


def grafik_is_akisi():
    from matplotlib.patches import FancyBboxPatch, Polygon
    FAZ = {  # aşama: (dolgu, kenar)
        "Hazırlık": ("#eeeeee", "#8c8c8c"),
        "Veri işleme": ("#e3ecf6", "#4c78a8"),
        "Modelleme ve test": ("#fbe4e2", "#e45756"),
        "Raporlama": ("#e8f1e4", "#54a24b"),
    }
    fig, ax = plt.subplots(figsize=(9, 4.4))
    ax.set_xlim(0, 10)
    ax.set_ylim(-0.35, 4.75)
    ax.axis("off")
    W, H = 1.68, 0.86

    def kutu(x, y, metin, faz, w=W, h=H):
        dolgu, kenar = FAZ[faz]
        ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h,
                                    boxstyle="round,pad=0.02,rounding_size=0.08",
                                    fc=dolgu, ec=kenar, lw=1.2))
        ax.text(x, y, metin, ha="center", va="center", fontsize=8, linespacing=1.25)

    def ok(x1, y1, x2, y2, etiket=None, ex=0, ey=0.09):
        ax.annotate("", (x2, y2), (x1, y1),
                    arrowprops=dict(arrowstyle="-|>", color="#333333", lw=1, mutation_scale=10))
        if etiket:
            ax.text((x1 + x2) / 2 + ex, (y1 + y2) / 2 + ey, etiket, ha="center",
                    fontsize=7.5, style="italic", color="#333333")

    def not_(x, y, metin):
        ax.text(x, y, metin, ha="center", va="top", fontsize=7, color="#666666",
                style="italic", linespacing=1.2)

    y1, y2, y3 = 3.95, 2.0, 0.25
    xs = [1.0, 3.0, 5.0, 7.0, 9.0]
    # 1. satır (soldan sağa)
    kutu(xs[0], y1, "1. Donanım\nenvanteri", "Hazırlık")
    kutu(xs[1], y1, "2. Ortam kurulumu\n(Python, Zeek, Git)", "Hazırlık")
    kutu(xs[2], y1, "3. Veri temini\n(CICIDS2017, MD5)", "Veri işleme")
    kutu(xs[3], y1, "4. Zeek ile işleme\n(conn.log)", "Veri işleme")
    kutu(xs[4], y1, "5. Özellik çıkarma\n(cihaz × 30 sn)", "Veri işleme")
    for a, b in zip(xs, xs[1:]):
        ok(a + W / 2, y1, b - W / 2, y1)
    not_(xs[3], y1 - H / 2 - 0.06, "bare mode denendi,\nyön hatası → tam kip")
    not_(xs[4], y1 - H / 2 - 0.06, "örnek kayıtla elle doğrulama;\nUDP için ayrı oran")
    ok(xs[4], y1 - H / 2 - 0.42, xs[4], y2 + H / 2)

    # 2. satır (sağdan sola)
    kutu(xs[4], y2, "6. Model eğitimi\n(Pazartesi, 3 yöntem)", "Modelleme ve test")
    kutu(xs[3], y2, "7. Eşik seçimi\n(doğrulama verisi)", "Modelleme ve test")
    kutu(xs[2], y2, "8. Son test\n(Cuma)", "Modelleme ve test")
    ok(xs[4] - W / 2, y2, xs[3] + W / 2, y2)
    ok(xs[3] - W / 2, y2, xs[2] + W / 2, y2)
    # karar
    dx, dy = 0.8, 0.62
    ax.add_patch(Polygon([(xs[1] - dx, y2), (xs[1], y2 + dy), (xs[1] + dx, y2), (xs[1], y2 - dy)],
                         closed=True, fc="#fff6dc", ec="#c9a227", lw=1.2))
    ax.text(xs[1], y2, "Alarmlar\netiketlerle\ntutarlı mı?", ha="center", va="center",
            fontsize=7.6, linespacing=1.15)
    ok(xs[2] - W / 2, y2, xs[1] + dx, y2)
    kutu(xs[0] - 0.1, y2, "10. Sonuçların\nraporlanması", "Raporlama", w=1.45)
    ok(xs[1] - dx, y2, xs[0] - 0.1 + 0.725, y2)
    ax.text((xs[1] - dx + xs[0] + 0.625) / 2, y2 + 0.1, "Evet", ha="center", fontsize=7.5,
            style="italic", color="#333333")
    # hayır döngüsü
    kutu(xs[2], y3, "9. Alarm kaynağı incelendi:\nBot etiketi eksik → düzeltilmiş etiket",
         "Modelleme ve test", w=3.3, h=0.78)
    ax.plot([xs[1], xs[1]], [y2 - dy, y3], color="#333333", lw=1)
    ok(xs[1], y3, xs[2] - 1.65, y3)
    ax.text(xs[1] - 0.12, (y2 - dy + y3) / 2, "Hayır", ha="right", fontsize=7.5,
            style="italic", color="#333333")
    ok(xs[2], y3 + 0.39, xs[2], y2 - H / 2)
    ax.text(xs[2] + 0.1, (y3 + 0.39 + y2 - H / 2) / 2, "yeniden değerlendirme", ha="left",
            va="center", fontsize=7.5, style="italic", color="#333333")

    # aşama açıklaması
    for i, (faz, (dolgu, kenar)) in enumerate(FAZ.items()):
        x = 0.25 + i * 2.45
        ax.add_patch(FancyBboxPatch((x, 4.55), 0.22, 0.14, boxstyle="round,pad=0.01",
                                    fc=dolgu, ec=kenar, lw=1))
        ax.text(x + 0.32, 4.62, faz, va="center", fontsize=7.8)
    fig.tight_layout()
    yol = GORSEL / "is_akisi.png"
    fig.savefig(yol, dpi=200)
    plt.close(fig)
    return yol


def grafik_akis():
    adimlar = ["PCAP\n(ham trafik)", "Zeek\nconn.log", "Cihaz × 30 sn\nözellik tablosu",
               "Model puanı\n(3 yöntem)", "Eşik\n(doğrulamada)", "Değerlendirme\n(etiketlerle)"]
    fig, ax = plt.subplots(figsize=(9, 1.3))
    ax.set_xlim(0, len(adimlar))
    ax.set_ylim(0, 1)
    ax.axis("off")
    for i, a in enumerate(adimlar):
        ax.add_patch(plt.Rectangle((i + 0.08, 0.15), 0.84, 0.7, fc="#e8eef5", ec="#1f3b5c", lw=1))
        ax.text(i + 0.5, 0.5, a, ha="center", va="center", fontsize=8.5)
        if i < len(adimlar) - 1:
            ax.annotate("", (i + 1.08, 0.5), (i + 0.92, 0.5),
                        arrowprops=dict(arrowstyle="->", color="#1f3b5c"))
    fig.tight_layout()
    yol = GORSEL / "akis.png"
    fig.savefig(yol, dpi=200)
    plt.close(fig)
    return yol



# ---------- Kapak bilgileri (boş bırakılanlar kapakta gösterilmez) ----------
HAZIRLAYAN = "Melih ŞENEL"
UNIVERSITE = "KIRŞEHİR AHİ EVRAN ÜNİVERSİTESİ"
BIRIM = None        # ör. "Mühendislik ve Mimarlık Fakültesi / Bilgisayar Mühendisliği Bölümü"
DANISMAN = None     # ör. "Dr. Öğr. Üyesi Ad SOYAD"
TARIH = "Kasım 2026"


def virgul(x, b=1):
    return f"{x:.{b}f}".replace(".", ",")


def sayfa_kapak(canvas, doc):
    pass


def sayfa_ic(canvas, doc):
    canvas.saveState()
    canvas.setFont("TNR-I", 9.5)
    canvas.drawString(2.5 * cm, A4[1] - 1.6 * cm, "Ağ Trafiğinde Cihaz Bazlı Anormallik Tespiti")
    canvas.drawRightString(A4[0] - 2.5 * cm, A4[1] - 1.6 * cm, "Ara İlerleme Raporu")
    canvas.setLineWidth(0.4)
    canvas.line(2.5 * cm, A4[1] - 1.75 * cm, A4[0] - 2.5 * cm, A4[1] - 1.75 * cm)
    canvas.setFont("TNR", 10.5)
    canvas.drawCentredString(A4[0] / 2, 1.4 * cm, doc.sayfa_no(doc.page))
    canvas.restoreState()


def roma(n):
    sonuc = ""
    for deger, harf in ((10, "x"), (9, "ix"), (5, "v"), (4, "iv"), (1, "i")):
        while n >= deger:
            sonuc += harf
            n -= deger
    return sonuc


class RaporBelgesi(SimpleDocTemplate):
    """İçindekiler girdilerini ve PDF yer imlerini başlıklardan üretir."""
    SEVIYE = {"H1": 0, "OZ": 0, "KK": 0, "H2": 1, "H3": 2}

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.ana_baslangic = 10 ** 6  # ana metnin başladığı fiziksel sayfa
        self._imler = 0

    def beforeDocument(self):
        self._imler = 0  # her derleme geçişinde aynı anahtarlar üretilsin

    def sayfa_no(self, sayfa):
        if sayfa < self.ana_baslangic:
            return roma(sayfa - 1)
        return str(sayfa - self.ana_baslangic + 1)

    def afterFlowable(self, f):
        if not isinstance(f, Paragraph) or f.style.name not in self.SEVIYE:
            return
        if f.style.name == "KK":
            self.ana_baslangic = self.page
        seviye = self.SEVIYE[f.style.name]
        metin = f.getPlainText()
        self._imler += 1
        anahtar = f"im{self._imler}"
        self.canv.bookmarkPage(anahtar)
        self.canv.addOutlineEntry(metin, anahtar, level=seviye, closed=True)
        self.notify("TOCEntry", (seviye, metin, self.page, anahtar))


ORTA = ParagraphStyle("O", parent=N0, alignment=TA_CENTER)
s = []

# ---------- Kapak ----------
s += [Spacer(1, 1.2 * cm),
      p("T.C.", ParagraphStyle("TC", parent=ORTA, fontName="TNR-B", fontSize=13, leading=17)),
      p(UNIVERSITE, ParagraphStyle("U", parent=ORTA, fontName="TNR-B", fontSize=13, leading=17))]
if BIRIM:
    s += [p(BIRIM, ParagraphStyle("B", parent=ORTA, fontSize=12, leading=16))]
s += [Spacer(1, 4.2 * cm),
      p("CİHAZ DAVRANIŞINA DAYALI AĞ TRAFİĞİ<br/>ANORMALLİK TESPİTİ",
        ParagraphStyle("BAS", parent=ORTA, fontName="TNR-B", fontSize=17, leading=24)),
      Spacer(1, 0.7 * cm),
      p("Ara İlerleme Raporu", ParagraphStyle("A", parent=ORTA, fontName="TNR-I", fontSize=13.5)),
      Spacer(1, 6.5 * cm)]
kunye = [["Hazırlayan", ":", HAZIRLAYAN]]
if DANISMAN:
    kunye.append(["Danışman", ":", DANISMAN])
kunye.append(["Tarih", ":", TARIH])
kt = Table([[p(a, HUCRE_B), p(b, HUCRE), p(c, HUCRE)] for a, b, c in kunye],
           colWidths=[3 * cm, 0.5 * cm, 7.5 * cm], hAlign="CENTER")
kt.setStyle(TableStyle([("FONTSIZE", (0, 0), (-1, -1), 12), ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]))
s += [kt, PageBreak()]

# ---------- İçindekiler ----------
from reportlab.platypus.tableofcontents import TableOfContents
# Girdilere fiziksel sayfa verilir; görünen numara (i, ii, 1, 2...) burada üretilir.
icindekiler = TableOfContents(dotsMinLevel=0, rightColumnWidth=1.2 * cm,
                              formatter=lambda sayfa: doc.sayfa_no(sayfa))
icindekiler.levelStyles = [
    ParagraphStyle("IC0", fontName="TNR-B", fontSize=11.5, leading=15, leftIndent=0,
                   firstLineIndent=0, spaceBefore=5),
    ParagraphStyle("IC1", fontName="TNR", fontSize=11, leading=14.5, leftIndent=0.8 * cm,
                   firstLineIndent=0, spaceBefore=1),
    ParagraphStyle("IC2", fontName="TNR-I", fontSize=10.5, leading=13.5, leftIndent=1.6 * cm,
                   firstLineIndent=0, spaceBefore=0),
]
s += [p("İÇİNDEKİLER", ParagraphStyle("IC", parent=H1, alignment=TA_CENTER, spaceAfter=14)),
      icindekiler, PageBreak()]

# ---------- Projenin konusu ve kapsamı ----------
ALT = ParagraphStyle("ALT", parent=H2, fontName="TNR-BI", spaceBefore=8)
s += [p("PROJENİN KONUSU VE KAPSAMI", ParagraphStyle("KK", parent=H1, alignment=TA_CENTER)),
      p("Bir ağdaki her cihazın (bilgisayar, sunucu, yazıcı vb.) kendine özgü bir iletişim "
        "alışkanlığı vardır: gün içinde kaç bağlantı kurduğu, kaç farklı adres ve porta eriştiği, "
        "ne kadar veri gönderip aldığı büyük ölçüde düzenlidir. Bu proje, ağ trafiğinden bu "
        "alışkanlıkları öğrenen ve bir cihaz olağan davranışından belirgin biçimde saptığında "
        "kullanıcıyı anlaşılır göstergelerle (ör. \"bağlantı sayısı olağanın çok üzerinde\") "
        "uyaran bir yazılım prototipi geliştirmeyi amaçlamaktadır."),
      p("Projenin araştırma yönü, sapmaların <i>her cihaz için ayrı ayrı</i> öğrenilen normal "
        "davranışa göre mi, yoksa bütün ağ için tek bir ortak ölçüte göre mi değerlendirilmesi "
        "gerektiğidir. Farklı kullanım alışkanlıklarına sahip cihazların tek bir ölçütle "
        "değerlendirilmesi, olağan yoğunlukların gereksiz alarm üretmesine yol açabilir. Bu "
        "nedenle proje, cihaz bazlı modellemenin yanlış alarm sayısı üzerindeki etkisini sabit "
        "eşik ve ortak model yaklaşımlarıyla kontrollü ve tekrarlanabilir deneylerde "
        "karşılaştırmaktadır (Tablo 1)."),
      tablo("Projenin temel tanımları",
            [["Başlık", "Açıklama"],
             ["Amaç", "Ağ cihazlarının normal iletişim davranışından sapmaları belirlemek, kullanıcıya "
              "açıklanabilir göstergelerle uyarı sunmak ve cihaz bazlı modellemenin yanlış alarm "
              "üzerindeki etkisini ölçmek."],
             ["Araştırma sorusu", "Cihazlara özgü normal trafik profilleri, ortak bir model veya sabit "
              "eşik kullanmaya kıyasla benzer tespit oranında yanlış alarm sayısını azaltabilir mi?"],
             ["Hipotez", "Cihaz bazlı profiller, cihazlar arasındaki kullanım farklarını dikkate "
              "alarak belirli koşullarda yanlış alarm sayısını azaltabilir."],
             ["Temel ayrım", "Anormallik, saldırı ile eş anlamlı değildir. Planlı yedekleme gibi normal "
              "yoğunluklar da istatistiksel sapma oluşturabilir; yalnızca trafik özelliklerinden "
              "niyet kesin olarak çıkarılamaz."]],
            [3.4 * cm, 12.6 * cm]),
      p("Kapsama dahil olanlar", ALT),
      *maddeler([
          "Kaydedilmiş ağ trafiğinin veya bağlantı kayıtlarının analiz edilmesi,",
          "Cihaz ve zaman penceresi bazında trafik özelliklerinin çıkarılması,",
          "Sabit eşik, ortak model ve cihaz bazlı model yaklaşımlarının karşılaştırılması,",
          "Anormallik puanını ve gözlenen değişimleri gösteren yerel bir gösterge paneli,",
          "Dış ağlardan yalıtılmış sanal bir test ağında, kendi sistemlerimiz üzerinde kontrollü "
          "trafik üretilerek yapılacak deneyler."]),
      p("Kapsam dışında bırakılanlar", ALT),
      *maddeler([
          "Şüpheli trafiğin otomatik olarak engellenmesi,",
          "Üretim ortamında kullanılacak ticari bir güvenlik ürünü geliştirilmesi,",
          "Bütün saldırı türlerinin tespit edilebileceği iddiası,",
          "Kampüs, yurt veya üçüncü taraf ağlarında izinsiz test yapılması,",
          "Zararlı yazılım çalıştırılması."]),
      p("Veri ve çalışma ortamı", ALT),
      p("İlk aşamada, araştırma amaçlı ücretsiz erişilebilen CICIDS2017 veri seti "
        "(Sharafaldin vd., 2018) kullanılmaktadır. Bütün çalışmalar kişisel bilgisayar üzerinde, "
        "ek donanım veya ücretli servis gerektirmeden yürütülmektedir. Aktif trafik deneyleri "
        "yalnızca dış ağlardan yalıtılmış, bize ait sanal test sistemlerinde yapılacaktır.")]

# ---------- Özet ----------
cb1, oi1, se1 = (duz.loc[(0.01, y)] for y in ("cihaz_bazli_if", "ortak_if", "sabit_esik"))
s += [p("ÖZET", ParagraphStyle("OZ", parent=H1, alignment=TA_CENTER)),
      p("Bu çalışmada, ağdaki cihazların olağan iletişim davranışından sapmaları belirlemeye "
        "yönelik bir prototip geliştirilmektedir. Raporlanan dönemde kayıtlı trafik üzerinde "
        "uçtan uca çalışan bir analiz hattı kurulmuştur. Ham paket kayıtları (PCAP) Zeek ile "
        "bağlantı kayıtlarına, bu kayıtlar da cihaz ve 30 saniyelik zaman penceresi bazında 13 "
        "özelliğe dönüştürülmüştür. Sabit eşik, ortak Isolation Forest ve cihaz bazlı Isolation "
        "Forest yöntemleri aynı yanlış alarm bütçesinde karşılaştırılmıştır. Eğitim ve doğrulama "
        "için CICIDS2017 veri setinin yalnızca normal trafik içeren Pazartesi kaydı, son test için "
        "Bot, PortScan ve DDoS saldırıları içeren Cuma kaydı kullanılmıştır."),
      p("Çalışma sırasında veri setinin resmî etiketlerinde, öğleden sonra süren Bot (C&amp;C) "
        "trafiğinin normal olarak işaretlendiği görülmüş ve veri seti belgelerine dayanan bir "
        "kuralla düzeltilmiş bir etiket sürümü hazırlanmıştır. Düzeltilmiş etiketlerle, %1 yanlış "
        f"alarm bütçesinde cihaz bazlı yaklaşım Bot pencerelerinin {yuzde(cb1.yakalama_Bot)}'unu, "
        f"ortak model {yuzde(oi1.yakalama_Bot)}'ini, sabit eşik {yuzde(se1.yakalama_Bot)}'ini "
        "yakalamıştır. Geçmişi bulunmayan bir adresten gelen DDoS saldırısında ise en iyi sonucu "
        "sabit eşik vermiştir. Hipotezin \"benzer tespit oranında daha az yanlış alarm\" biçimi bu "
        "deneyde desteklenmemiş; yöntemlerin farklı sapma türlerinde üstün olduğu görülmüştür. "
        "Sonuçlar tek bir test gününe dayandığından ön bulgu niteliğindedir.", N),
      Spacer(1, 4),
      p("<b>Anahtar kelimeler:</b> anormallik tespiti, ağ trafiği, Isolation Forest, Zeek, "
        "CICIDS2017, cihaz profili", N0)]

# ---------- 1. Giriş ----------
s += [p("1. GİRİŞ", H1),
      p("Ağ güvenliğinde yaygın kullanılan imza tabanlı yöntemler bilinen saldırıları "
        "yakalayabilmekle birlikte, cihazların olağan davranışından sapmaları tek başına ortaya "
        "koymakta yetersiz kalabilir. Anormallik tespiti bu boşluğu doldurmayı amaçlar; ancak "
        "farklı kullanım alışkanlıklarına sahip cihazların tek bir ortak ölçütle "
        "değerlendirilmesi yanlış alarmları artırabilir. Pratikte yanlış alarmların yüksek "
        "maliyeti, anormallik tespitinin yaygınlaşmasının önündeki başlıca engellerden biri olarak "
        "gösterilmektedir (Sommer ve Paxson, 2010). Cihaz başına ayrı model eğitme fikri, davranışı "
        "kararlı IoT cihazlarında başarıyla uygulanmıştır (Meidan vd., 2018). Bu çalışma, cihaza özgü normal davranış "
        "profillerinin bu soruna katkısını incelemektedir."),
      p("Bu rapor bir ara ilerleme raporudur. Verilen sonuçlar tek bir eğitim ve tek bir test "
        "gününe dayanmakta olup genellenemez. İzole sanal laboratuvar ortamı henüz kurulmamış, "
        "kendi trafik deneylerimiz henüz yapılmamıştır.", NOT)]

# ---------- 2. İlgili çalışmalar ----------
s += [p("2. İLGİLİ ÇALIŞMALAR VE KARŞILAŞTIRMA", H1),
      p("Ağ trafiğinde anormallik tespiti uzun süredir çalışılan bir konudur. Bu bölümde projeye "
        "en yakın çalışmalar dört başlıkta özetlenmekte ve projenin bu çalışmalardan farkı "
        "Tablo 2'de karşılaştırılmaktadır."),
      p("<b>Ağ geneli modeller.</b> Lakhina, Crovella ve Diot (2004), ağ bağlantılarındaki trafik "
        "hacimlerine temel bileşen analizi (PCA) uygulayarak ağ genelindeki anormallikleri "
        "tespit etmiştir. Bu tür yaklaşımlar trafiği bütün ağ düzeyinde modellediğinden tek tek "
        "cihazların olağan davranışını ayrıca ele almaz."),
      p("<b>Pratikte makine öğrenmesi ile saldırı tespiti.</b> Sommer ve Paxson (2010), makine "
        "öğrenmesine dayalı anormallik tespitinin gerçek ağlarda yaygınlaşmamasının nedenlerini "
        "tartışmış; yanlış alarmların yüksek maliyetini, ağ trafiğinin çeşitliliğini ve model "
        "çıktısının operatör için anlamlı biçimde açıklanması gereğini vurgulamıştır. Bu projede "
        "karşılaştırmaların sabit bir yanlış alarm bütçesinde yapılması ve alarmların özellik "
        "düzeyinde gözlenen sapmalarla birlikte sunulması bu tartışmayla ilişkilidir."),
      p("<b>Denetimsiz ve cihaza özgü modeller.</b> Mirsky vd. (2018) Kitsune sisteminde, paket "
        "akışından konak, kanal ve soket bağlamlarında artımlı istatistikler çıkarıp bunları "
        "çevrimiçi çalışan bir otokodlayıcı topluluğuyla puanlamıştır; sistem ağ geçidinde tek "
        "bir model olarak çalışır. Meidan vd. (2018) ise N-BaIoT çalışmasında her IoT cihazı için "
        "yalnızca zararsız trafikle ayrı bir derin otokodlayıcı eğitmiş ve Mirai ile BASHLITE "
        "botnet saldırılarını tespit etmiştir. Cihaz başına model fikri bu projeye en yakın "
        "yaklaşımdır; ancak IoT cihazlarının davranışı dar ve kararlıdır. Bu projede ise "
        "davranışı daha değişken olan genel amaçlı bilgisayar ve sunucular incelenmekte, cihaz "
        "başına modeller aynı yanlış alarm bütçesinde ortak model ve sabit eşikle doğrudan "
        "karşılaştırılmaktadır."),
      p("<b>Veri seti ve etiket kalitesi.</b> Engelen, Rimmer ve Joosen (2021), CICIDS2017 veri "
        "setinde akış oluşturma ve etiketleme kaynaklı hatalar bildirmiş ve düzeltilmiş bir sürüm "
        "önermiştir. Bu projede Bot trafiğine ilişkin bulunan etiket sorunu (Bölüm 6) da etiket "
        "kalitesinin karşılaştırma sonuçlarını doğrudan etkileyebildiğini göstermektedir."),
      tablo("Benzer çalışmalarla karşılaştırma",
            [["Çalışma", "Veri", "Gözlem birimi", "Model kapsamı", "Yöntem", "Bu projeyle ilişkisi"],
             ["Lakhina vd. (2004)", "Omurga ağ bağlantılarının trafiği", "Bağlantı başına trafik hacmi",
              "Tek, ağ geneli", "PCA (alt uzay yöntemi)", "Ağ geneli bakış; cihaz düzeyinde profil yok."],
             ["Sommer ve Paxson (2010)", "–", "–", "–", "Konum (tartışma) makalesi",
              "Yanlış alarm maliyeti ve açıklanabilirlik, değerlendirme ölçütlerini yönlendirmiştir."],
             ["Mirsky vd. (2018), Kitsune", "Yazarların kurduğu ağ ortamları", "Paket (çevrimiçi)",
              "Tek model (konak, kanal ve soket istatistikleri)", "Otokodlayıcı topluluğu",
              "Denetimsiz yaklaşım ortak; cihaz başına ayrı model kullanılmaz."],
             ["Meidan vd. (2018), N-BaIoT", "Ticari IoT cihazları; Mirai ve BASHLITE",
              "Paket akışından pencereli istatistikler", "Cihaz başına ayrı model",
              "Derin otokodlayıcı", "En yakın yaklaşım; IoT yerine genel amaçlı cihazlar ve "
              "aynı bütçede doğrudan karşılaştırma."],
             ["Engelen vd. (2021)", "CICIDS2017", "Akış", "–", "Veri seti analizi ve yeniden etiketleme",
              "Etiket hatalarının sonuçları etkilediği bulgusu bu projede de gözlenmiştir."],
             ["Bu proje", "CICIDS2017 (Pazartesi, Cuma)", "Cihaz × 30 sn pencere (Zeek conn.log)",
              "Ortak ve cihaz başına (karşılaştırmalı)", "Isolation Forest, sabit eşik",
              "Aynı yanlış alarm bütçesinde üç yaklaşımın karşılaştırılması."]],
            [2.6 * cm, 2.6 * cm, 2.4 * cm, 2.6 * cm, 2.3 * cm, 3.5 * cm]),
      p("Bu karşılaştırmaya göre projenin odağı, yeni bir tespit algoritması önermek değil; cihaz "
        "başına modellemenin genel amaçlı cihazlardan oluşan bir ağda yanlış alarm ve tespit "
        "dengesine etkisini, ortak model ve sabit eşikle aynı koşullarda ölçmektir.")]

# ---------- 3. Yapılan çalışmalar ----------
def bolum3(): return [p("3. RAPOR DÖNEMİNDE YAPILAN ÇALIŞMALAR", H1),
      p("Raporlanan dönemde yürütülen çalışmaların iş akışı Şekil 1'de, ayrıntıları Tablo 3'te verilmiştir. Akışta, son testten sonra alarmların etiketlerle tutarlılığı denetlenmiş; tutarsızlığın kaynağı incelenerek etiket düzeltmesi yapılmış ve değerlendirme yinelenmiştir. Mevcut bilgisayar "
        "olanaklarının yeterli olduğu görüldüğünden ek donanım, bulut sunucusu veya ücretli "
        "servis kullanılmamıştır."),
      sekil(grafik_is_akisi(), 4.4 / 9, "Rapor döneminde izlenen iş akışı."),
      tablo("Rapor döneminde yapılan çalışmalar",
            [["No", "Çalışma", "Çıktı"],
             ["1", "Donanım envanteri", "MacBook Air (Apple M4, arm64), 16 GB RAM, yaklaşık 110 GB boş disk."],
             ["2", "Geliştirme ortamının kurulması", "Homebrew, Python 3.12, Zeek 9.0; proje sanal ortamı "
              "(pandas, scikit-learn, streamlit, plotly); Git sürüm kontrolü."],
             ["3", "Özellik çıkarma hattı", "Zeek conn.log okuyucusu ve cihaz × pencere özellik "
              "tablosu; örnek kayıt üzerinde ham verilerle elle doğrulama."],
             ["4", "Veri temini", "CICIDS2017 Pazartesi (10,8 GB) ve Cuma (8,8 GB) PCAP kayıtları ile "
              "etiketli akış dosyaları (272 MB); MD5 özetleri resmî değerlerle doğrulanmıştır."],
             ["5", "Zeek ile işleme", "Pazartesi kaydı 66 s, Cuma kaydı 68 s; en yüksek bellek "
              "kullanımı yaklaşık 140 MB."],
             ["6", "Yöntem ve değerlendirme kodu", "Üç karşılaştırma yöntemi, eşik seçimi, etiket "
              "eşleme, olay ve pencere düzeyinde metrikler."],
             ["7", "İlk deney", "5 tekrar × 3 yanlış alarm bütçesi; resmî ve düzeltilmiş etiketlerle "
              "iki sürüm; tüm ayar ve sonuçlar kayıt altında."]],
            [1.0 * cm, 4.6 * cm, 10.4 * cm])]

# ---------- 4. Yöntem ----------
def bolum4(): return [p("4. YÖNTEM", H1),
      p("4.1. Veri Akışı", H2),
      p("Analiz hattı altı aşamadan oluşmaktadır (Şekil 2). Ham trafik kaydı Zeek ile bağlantı "
        "kayıtlarına (conn.log; Zeek Project, t.y.) dönüştürülmekte, bağlantılar cihaz ve zaman penceresine göre "
        "gruplanmakta, her yöntem pencerelere bir anormallik puanı vermekte ve doğrulama "
        "verisinde belirlenen eşikle alarm üretilmektedir. Etiketler yalnızca son aşamada, "
        "değerlendirme için kullanılmaktadır."),
      sekil(grafik_akis(), 1.3 / 9, "Analiz hattının aşamaları."),
      p("4.2. Özellikler", H2),
      p("Her cihaz (bağlantıyı başlatan IP adresi) ve 30 saniyelik pencere için şu 13 özellik "
        "hesaplanmıştır: bağlantı sayısı, farklı hedef IP ve port sayısı, gönderilen ve alınan "
        "bayt miktarı, paket sayısı, bağlantı süresinin ortalaması, medyanı ve en büyük değeri, "
        "TCP başarısız bağlantı oranı, UDP yanıtsız bağlantı oranı ile bağlantılar arası sürenin "
        "ortalaması ve standart sapması. IP adresi yalnızca kayıtları cihaza göre gruplamak için "
        "kullanılmış, modele girdi olarak verilmemiştir."),
      p("4.3. Karşılaştırılan Yöntemler", H2),
      *sirali([
          "<b>Sabit eşik:</b> Her özellik için eğitim verisindeki 99. yüzdelik değer sınır kabul "
          "edilir; pencerenin puanı, sınırın en çok aşıldığı özelliğin aşım oranıdır.",
          "<b>Ortak Isolation Forest:</b> Bütün cihazların pencereleriyle eğitilen tek bir model "
          "(Liu vd., 2008). Uygulamada scikit-learn kütüphanesi kullanılmıştır (Pedregosa vd., 2011).",
          "<b>Cihaz bazlı Isolation Forest:</b> Eğitimde en az 200 penceresi bulunan her cihaz "
          f"({ayar['gecmisli_cihaz_sayisi']} cihaz) için ayrı bir model eğitilir; geçmişi yetersiz "
          "veya yeni cihazlar ortak modelle puanlanır. Puanlar, tek bir eşik uygulanabilmesi için "
          "cihazın kendi eğitim puanlarının dağılımına göre ölçeklenir."]),
      p("4.4. Deney Tasarımı", H2),
      p("Veri, zaman sırası korunarak üç bölüme ayrılmıştır (Tablo 4). Her yöntemin eşiği "
        "doğrulama verisinde aynı hedef yanlış alarm oranına (%0,5, %1 ve %2) göre seçilmiş; "
        "Cuma sonuçlarına bakılarak hiçbir model veya eşik ayarı değiştirilmemiştir. Isolation "
        "Forest yöntemleri beş farklı rastgele tohum (seed) ile tekrarlanmış ve ortalamaları "
        "raporlanmıştır."),
      tablo("Veri bölümlemesi",
            [["Bölüm", "Kaynak", "Pencere sayısı"],
             ["Eğitim", "Pazartesi, ilk 5 saat (yalnızca normal trafik)",
              f"{ayar['egitim_pencere']:,}".replace(",", ".")],
             ["Doğrulama", "Pazartesi, son ~3 saat (eşik seçimi)",
              f"{ayar['dogrulama_pencere']:,}".replace(",", ".")],
             ["Son test", "Cuma, tamamı (~8 saat); Bot, PortScan, DDoS",
              f"{ayar['test_pencere']:,}".replace(",", ".")]],
            [3.0 * cm, 9.5 * cm, 3.5 * cm]),
      p("Değerlendirmede saat başına yanlış alarm, alarm kesinliği (precision), ROC-AUC, saldırı "
        "türüne göre yakalanan pencere oranı, olay düzeyinde yakalama ve tespit gecikmesi "
        "ölçülmüştür.")]

# ---------- 5. Sorunlar ----------
def bolum5(): return [p("5. KARŞILAŞILAN SORUNLAR VE ALINAN KARARLAR", H1),
      p("Çalışma sırasında sonuçları doğrudan etkileyebilecek dört teknik konu belirlenmiş ve "
        "gerekçeleriyle kayda geçirilmiştir (Tablo 5)."),
      tablo("Teknik sorunlar ve alınan kararlar",
            [["Konu", "Sorun", "Karar"],
             ["Zeek çalışma kipi", "Hızlı çalışan \"bare mode\", kaydın ortasından yakalanan "
              "bağlantıların yönünü ters yazmaktadır; bu durum trafiğin yanlış cihaza atfedilmesine "
              "yol açar.", "Tam kip kullanılmış; örnek kayıtta standart çıktıyla birebir aynı sonuç "
              "elde edilmiştir."],
             ["UDP ve başarısız bağlantı", "Tek yönlü normal UDP trafiği (ör. mDNS) Zeek'te S0 "
              "durumunda görünmekte ve tamamen başarısız sayılmaktadır.",
              "Başarısız bağlantı oranı yalnızca TCP için hesaplanmış; UDP için ayrı bir yanıtsız "
              "bağlantı oranı tanımlanmıştır."],
             ["Etiket zaman damgaları", "Etiket dosyalarındaki saatler yerel saattir (UTC−3), "
              "dakika çözünürlüğündedir ve ÖÖ/ÖS bilgisi içermez (\"1:00\" = 13:00).",
              "Saat 8'den küçükse 12 eklenmiş; eşleşme Zeek'in UTC zamanlarıyla doğrulanmıştır."],
             ["Eksik Bot etiketleri", "Resmî etiketler Bot trafiğini 12:59'da sonlandırmaktadır; "
              "Zeek kayıtları C&amp;C trafiğinin 17:00'ye kadar sürdüğünü göstermektedir.",
              "Belgelere dayalı bir kuralla düzeltilmiş etiket sürümü oluşturulmuş; iki sürüm de "
              "raporlanmıştır."]],
            [3.2 * cm, 6.8 * cm, 6.0 * cm]),
      p("Bot etiketlerindeki eksiklik Şekil 3'te görülmektedir. Enfekte olduğu bilinen beş "
        "makinenin (192.168.10.5, .8, .9, .14, .15) C&amp;C sunucusuyla (205.174.165.73) "
        "bağlantıları gün boyunca sürerken resmî etiketler bu trafiği öğleden sonra normal olarak "
        "işaretlemektedir. Cihaz bazlı modelin bu saatlerde verdiği alarmların önemli bir kısmı "
        "bu nedenle gerçek Bot trafiğine karşılık gelmektedir. CICIDS2017 etiketlerindeki benzer "
        "hatalar literatürde de bildirilmiştir (Engelen vd., 2021)."),
      sekil(grafik_bot_saat(), 3.2 / 9,
            "Enfekte makinelerden C&amp;C sunucusuna giden bağlantı sayısı ve resmî etikete göre "
            "normal sayılan pencerelerdeki alarm oranı (cihaz bazlı IF, %1 bütçe).")]

# ---------- 3. Önerilen sistem (yalnız birleşik sürüm) ----------
UYG_EKRAN = KOK / "docs" / "film" / "varliklar" / "uygulama_ddos.png"
def onerilen(): return [
    p("3. ÖNERİLEN SİSTEM", H1),
    p("Önerilen sistem, kayıtlı ağ trafiğini adım adım işleyerek her cihaz için olağan davranış "
      "profili çıkaran, bu profilden sapan zaman pencerelerini anormallik puanıyla işaretleyen ve "
      "sonuçları bir görselleştirme arayüzünde sunan bir analiz hattıdır. Bu bölümde sistemin "
      "adımları sırasıyla açıklanmakta, ardından deney bulguları, tartışma ve sınırlılıklar "
      "verilmektedir."),

    p("3.1. Sistem Mimarisi", H2),
    p("Sistem altı aşamadan oluşmaktadır (Şekil 1): (1) ham trafik kaydının (PCAP) alınması, "
      "(2) Zeek ile bağlantı kayıtlarına dönüştürülmesi, (3) bağlantıların cihaz ve 30 saniyelik "
      "zaman penceresine göre gruplanıp özelliklerin çıkarılması, (4) her pencereye bir anormallik "
      "puanı verilmesi, (5) doğrulama verisinde belirlenen eşikle alarm üretilmesi ve (6) "
      "alarmların değerlendirilmesi. Etiketler modele hiçbir aşamada verilmemekte, yalnızca son "
      "aşamada değerlendirme için kullanılmaktadır."),
    sekil(grafik_akis(), 1.3 / 9, "Önerilen sistemin analiz hattı."),

    p("3.2. Çalışma Ortamı ve İş Akışı", H2),
    p("Bütün çalışmalar kişisel bir bilgisayarda yürütülmüş; mevcut olanakların yeterli olduğu "
      "görüldüğünden ek donanım, bulut sunucusu veya ücretli servis kullanılmamıştır (Tablo 3). "
      "Rapor döneminde izlenen iş akışı Şekil 2'de verilmiştir. Akışta, son testten sonra "
      "alarmların etiketlerle tutarlılığı denetlenmiş; tutarsızlığın kaynağı incelenerek etiket "
      "düzeltmesi yapılmış ve değerlendirme yinelenmiştir."),
    sekil(grafik_is_akisi(), 4.4 / 9, "Rapor döneminde izlenen iş akışı."),
    tablo("Çalışma ortamı",
          [["Bileşen", "Açıklama"],
           ["Donanım", "MacBook Air (Apple M4, arm64), 16 GB RAM, yaklaşık 110 GB boş disk."],
           ["Yazılım", f"macOS, Homebrew, Python {ayar['python']}, Zeek 9.0; pandas, "
            "scikit-learn, streamlit, plotly; Git sürüm kontrolü."],
           ["Görselleştirme", "SwiftUI ile geliştirilen Ağ Gözlem macOS uygulaması (Bölüm 3.9)."]],
          [3.2 * cm, 12.8 * cm]),

    p("3.3. Veri Seti", H2),
    p("İlk aşamada araştırma amaçlı ücretsiz erişilebilen CICIDS2017 veri seti (Sharafaldin vd., "
      "2018) kullanılmıştır. Veri setinden yalnızca normal trafik içeren Pazartesi kaydı (10,8 GB) "
      "ile Bot, PortScan ve DDoS saldırılarını içeren Cuma kaydı (8,8 GB) ve bunlara ait etiketli "
      "akış dosyaları (272 MB) indirilmiş; dosyaların MD5 özetleri resmî değerlerle "
      "doğrulanmıştır. Veri, zaman sırası korunarak eğitim, doğrulama ve son test olmak üzere üç "
      "bölüme ayrılmıştır (Tablo 4). Modeller yalnızca normal trafikle eğitilmekte, Cuma kaydı "
      "ise yalnızca son testte kullanılmaktadır."),
    tablo("Veri bölümlemesi",
          [["Bölüm", "Kaynak", "Pencere sayısı"],
           ["Eğitim", "Pazartesi, ilk 5 saat (yalnızca normal trafik)",
            f"{ayar['egitim_pencere']:,}".replace(",", ".")],
           ["Doğrulama", "Pazartesi, son ~3 saat (eşik seçimi)",
            f"{ayar['dogrulama_pencere']:,}".replace(",", ".")],
           ["Son test", "Cuma, tamamı (~8 saat); Bot, PortScan, DDoS",
            f"{ayar['test_pencere']:,}".replace(",", ".")]],
          [3.0 * cm, 9.5 * cm, 3.5 * cm]),

    p("3.4. Veri Ön İşleme", H2),
    p("Ham paket kayıtları Zeek ile bağlantı kayıtlarına (conn.log; Zeek Project, t.y.) "
      "dönüştürülmüştür. Her kayıt satırı bir bağlantıyı; başlangıç zamanını, kaynak ve hedef "
      "adresi ile portu, protokolü, süresini, iki yönde aktarılan bayt ve paket sayısını ve "
      "bağlantı durumunu içerir. İşleme Pazartesi kaydı için 66 s, Cuma kaydı için 68 s sürmüş; "
      "en yüksek bellek kullanımı yaklaşık 140 MB olmuştur. Ön işleme sırasında sonuçları "
      "doğrudan etkileyebilecek üç konu belirlenmiş ve Tablo 5'teki kararlar alınmıştır."),
    tablo("Ön işlemede karşılaşılan sorunlar ve alınan kararlar",
          [["Konu", "Sorun", "Karar"],
           ["Zeek çalışma kipi", "Hızlı çalışan \"bare mode\", kaydın ortasından yakalanan "
            "bağlantıların yönünü ters yazmaktadır; bu durum trafiğin yanlış cihaza atfedilmesine "
            "yol açar.", "Tam kip kullanılmış; örnek kayıtta standart çıktıyla birebir aynı sonuç "
            "elde edilmiştir."],
           ["UDP ve başarısız bağlantı", "Tek yönlü normal UDP trafiği (ör. mDNS) Zeek'te S0 "
            "durumunda görünmekte ve tamamen başarısız sayılmaktadır.",
            "Başarısız bağlantı oranı yalnızca TCP için hesaplanmış; UDP için ayrı bir yanıtsız "
            "bağlantı oranı tanımlanmıştır."],
           ["Etiket zaman damgaları", "Etiket dosyalarındaki saatler yerel saattir (UTC−3), "
            "dakika çözünürlüğündedir ve ÖÖ/ÖS bilgisi içermez (\"1:00\" = 13:00).",
            "Saat 8'den küçükse 12 eklenmiş; eşleşme Zeek'in UTC zamanlarıyla doğrulanmıştır."]],
          [3.2 * cm, 6.8 * cm, 6.0 * cm]),

    p("3.5. Özellik Çıkarımı", H2),
    p("Bağlantılar, bağlantıyı başlatan IP adresine (cihaz) ve başlangıç zamanının düştüğü 30 "
      "saniyelik pencereye göre gruplanmış ve her cihaz × pencere çifti için Tablo 6'daki 13 "
      "özellik hesaplanmıştır. Yalnızca etkinlik bulunan pencereler üretilmiş, hesaplanamayan "
      "değerler (ör. tek bağlantılı pencerede süre farkı) sıfır kabul edilmiştir. IP adresi "
      "yalnızca kayıtları gruplamak için kullanılmış, modele girdi olarak verilmemiştir. Bayt ve "
      "sayı özellikleri çok çarpık dağıldığından modele verilmeden önce logaritmik ölçeğe "
      "(log(1 + x)) dönüştürülmüştür."),
    tablo("Cihaz × pencere özellikleri",
          [["No", "Özellik", "Açıklama"],
           ["1", "Bağlantı sayısı", "Pencerede cihazın başlattığı bağlantı sayısı"],
           ["2", "Farklı hedef IP", "Bağlanılan farklı adres sayısı"],
           ["3", "Farklı hedef port", "Bağlanılan farklı port sayısı"],
           ["4", "Gönderilen bayt", "Cihazdan karşı tarafa aktarılan toplam bayt"],
           ["5", "Alınan bayt", "Karşı taraftan cihaza aktarılan toplam bayt"],
           ["6", "Paket sayısı", "İki yöndeki toplam paket sayısı"],
           ["7–9", "Bağlantı süresi", "Ortalama, medyan ve en büyük değer"],
           ["10", "TCP başarısız oranı", "Kurulamayan veya reddedilen TCP bağlantılarının oranı"],
           ["11", "UDP yanıtsız oranı", "Karşı taraftan hiç paket gelmeyen UDP bağlantılarının oranı"],
           ["12–13", "Bağlantılar arası süre", "Ardışık bağlantılar arasındaki sürenin ortalaması ve "
            "standart sapması"]],
          [1.4 * cm, 4.2 * cm, 10.4 * cm]),

    p("3.6. Anormallik Puanlama Modelleri", H2),
    p("Her yöntem yalnızca eğitim bölümündeki normal pencerelerle eğitilmekte ve her pencereye, "
      "büyüdükçe daha olağan dışı olduğunu gösteren bir anormallik puanı vermektedir. Üç yöntem "
      "karşılaştırılmaktadır:"),
    *sirali([
        "<b>Sabit eşik:</b> Her özellik için eğitim verisindeki 99. yüzdelik değer sınır kabul "
        "edilir; pencerenin puanı, sınırın en çok aşıldığı özelliğin aşım oranıdır.",
        "<b>Ortak Isolation Forest:</b> Bütün cihazların pencereleriyle eğitilen tek bir model "
        "(Liu vd., 2008). Model 200 ağaç ve ağaç başına 256 örnekle, scikit-learn kütüphanesiyle "
        "kurulmuştur (Pedregosa vd., 2011).",
        "<b>Cihaz bazlı Isolation Forest:</b> Eğitimde en az 200 penceresi bulunan her cihaz "
        f"({ayar['gecmisli_cihaz_sayisi']} cihaz) için aynı ayarlarla ayrı bir model eğitilir; "
        "geçmişi yetersiz veya yeni cihazlar ortak modelle puanlanır. Puanlar, tek bir eşik "
        "uygulanabilmesi için cihazın kendi eğitim puanlarının dağılımına göre ölçeklenir."]),

    p("3.7. Eşik Belirleme ve Alarm Üretimi", H2),
    p("Puanlar yöntemler arasında doğrudan karşılaştırılamadığından her yöntemin alarm eşiği "
      "doğrulama verisinde ayrı ayrı belirlenmiştir. Hedef yanlış alarm oranı r ise eşik, "
      "doğrulama puanlarının (1 − r) yüzdeliğidir; böylece üç yöntem de aynı yanlış alarm "
      "bütçesiyle çalışır. Deneylerde %0,5, %1 ve %2 bütçeleri kullanılmıştır. Eşiği aşan her "
      "pencere bir alarm üretir. Cuma sonuçlarına bakılarak hiçbir model veya eşik ayarı "
      "değiştirilmemiş; Isolation Forest yöntemleri beş farklı rastgele tohum (seed) ile "
      "tekrarlanmış ve ortalamaları raporlanmıştır."),

    p("3.8. Etiketleme ve Değerlendirme", H2),
    p("Veri setinin etiketli akış dosyalarındaki saldırı akışlarından (adres çifti, dakika) "
      "kümesi çıkarılmış; bir Zeek bağlantısı, adres çifti aynı dakikada (±1 dakika) bir saldırı "
      "akışında geçiyorsa o saldırı türüyle etiketlenmiştir. İçinde en az bir saldırı bağlantısı "
      "bulunan pencere saldırı penceresi sayılmıştır. Değerlendirmede saat başına yanlış alarm, "
      "alarm kesinliği (precision), ROC-AUC, saldırı türüne göre yakalanan pencere oranı, olay "
      "düzeyinde yakalama ve tespit gecikmesi ölçülmüştür."),
    p("Değerlendirme sırasında resmî etiketlerin Bot trafiğini 12:59'da sonlandırdığı görülmüştür "
      "(Şekil 3). Enfekte olduğu bilinen beş makinenin (192.168.10.5, .8, .9, .14, .15) C&amp;C "
      "sunucusuyla (205.174.165.73) bağlantıları gün boyunca sürerken resmî etiketler bu trafiği "
      "öğleden sonra normal olarak işaretlemektedir. CICIDS2017 etiketlerindeki benzer hatalar "
      "literatürde de bildirilmiştir (Engelen vd., 2021). Bu nedenle bu makineler ile C&amp;C "
      "sunucusu arasındaki bütün bağlantıların Bot sayıldığı, belgelere dayalı düzeltilmiş bir "
      "etiket sürümü oluşturulmuş ve iki sürümün sonuçları da raporlanmıştır."),
    sekil(grafik_bot_saat(), 3.2 / 9,
          "Enfekte makinelerden C&amp;C sunucusuna giden bağlantı sayısı ve resmî etikete göre "
          "normal sayılan pencerelerdeki alarm oranı (cihaz bazlı IF, %1 bütçe)."),

    p("3.9. Görselleştirme Arayüzü", H2),
    p("Analiz sonuçları, SwiftUI ile geliştirilen Ağ Gözlem adlı macOS uygulamasıyla "
      "görselleştirilmektedir (Şekil 4). Uygulamanın verileri deneyle aynı ayarlarla üretilir. "
      "Uygulama Cuma kaydını hızlandırılmış olarak (1×–300×) yeniden oynatır; ağ haritasında "
      "cihazları anormallik düzeylerine göre renklendirir, alarmları zaman, cihaz ve anormallik "
      "yüzdeliğiyle listeler ve seçilen cihazın özelliklerini kendi normal üst sınırıyla "
      "karşılaştırır (ör. bağlantı sayısı normalin 5,3 katı). Bu göstergeler gözlenen "
      "değişimleri gösterir; modelin kararının kesin nedeni olarak yorumlanmamalıdır."),
    sekil(UYG_EKRAN, 956 / 1600, "Ağ Gözlem uygulamasının ana ekranı: Cuma, 16:09:30 (DDoS "
          "saldırısı sırasında)."),
]
if BIRLESIK:
    s += onerilen()
else:
    s += bolum3() + bolum4() + bolum5()

# ---------- 6. Bulgular ----------
s += [p("6. BULGULAR", H1),
      p(f"Düzeltilmiş etiketlerle %1 yanlış alarm bütçesinde elde edilen sonuçlar Tablo {_tablo_no[0] + 1}{bulunma(_tablo_no[0] + 1)}, "
        "saldırı türlerine göre yakalama oranları ve farklı bütçelerdeki Bot yakalama oranı "
        f"Şekil {_sekil_no[0] + 1}{bulunma(_sekil_no[0] + 1)} verilmiştir. Saldırı sütunları, ilgili saldırıya ait pencerelerin yüzde "
        "kaçında alarm üretildiğini göstermektedir."),
      sonuc_tablosu("Düzeltilmiş etiketlerle sonuçlar (%1 yanlış alarm bütçesi)", duz, 0.01),
      sekil(grafik_yakalama(), 3.3 / 9,
            "Saldırı türüne göre yakalama oranı (solda) ve yanlış alarm bütçesine göre Bot "
            "yakalama oranı (sağda), düzeltilmiş etiketler."),
      p("Daha sıkı bir bütçede (%0,5) cihaz bazlı ve ortak model saatte yaklaşık "
        f"{virgul(duz.loc[(0.005, 'cihaz_bazli_if')].yanlis_alarm_saat_basi)} yanlış alarm "
        "üretirken Bot yakalama oranları sırasıyla "
        f"{yuzde(duz.loc[(0.005, 'cihaz_bazli_if')].yakalama_Bot)} ve "
        f"{yuzde(duz.loc[(0.005, 'ortak_if')].yakalama_Bot)} olmuştur (Tablo {_tablo_no[0] + 1}). Resmî "
        "etiketlerle yapılan değerlendirmede ise öğleden sonraki Bot trafiği normal sayıldığından "
        "Isolation Forest yöntemlerinin yanlış alarm sayısı belirgin biçimde yüksek görünmektedir "
        f"(Tablo {_tablo_no[0] + 2})."),
      sonuc_tablosu("Düzeltilmiş etiketlerle sonuçlar (%0,5 yanlış alarm bütçesi)", duz, 0.005),
      sonuc_tablosu("Resmî etiketlerle sonuçlar (%1 yanlış alarm bütçesi)", resmi, 0.01)]

# ---------- 7. Tartışma ----------
s += [p("7. TARTIŞMA", H1),
      p("Hipotezin \"benzer tespit oranında daha az yanlış alarm\" biçimi bu deneyde "
        "desteklenmemiştir: aynı bütçede cihaz bazlı yöntem ile ortak modelin yanlış alarm "
        f"sayıları benzerdir (saatte {virgul(cb1.yanlis_alarm_saat_basi)} ve "
        f"{virgul(oi1.yanlis_alarm_saat_basi)}). Buna karşın aynı yanlış alarm bütçesinde cihaz "
        "bazlı yaklaşım, geçmişi bilinen cihazların davranış değişikliğini daha iyi yakalamıştır. "
        f"Bot pencerelerinde yakalama oranı {yuzde(cb1.yakalama_Bot)} (ortak model "
        f"{yuzde(oi1.yakalama_Bot)}), alarm kesinliği ise {virgul(cb1.alarm_precision, 2)} ile "
        "en yüksek değerdedir."),
      p("Cihaz bazlı yaklaşımın zayıf kaldığı durum, saldırganın geçmişi olmayan bir adres "
        "olmasıdır. DDoS ve PortScan saldırılarının kaynağı olan 172.16.0.1 adresi Pazartesi "
        "günü yalnızca bir pencerede görüldüğünden bu adres için cihaz modeli "
        "oluşturulamamıştır. Bu, cihaz başına modellemenin doğal bir sınırıdır: N-BaIoT gibi "
        "çalışmalarda da her cihaz için önce zararsız trafikle bir model eğitilmesi gerekir "
        "(Meidan vd., 2018). Hacimsel bir saldırı olan DDoS'ta en basit yöntem olan sabit eşik "
        f"pencerelerin {yuzde(se1.yakalama_DDoS)}'ünü yakalamıştır. Bu bulgular, yöntemlerin "
        "birbirini tamamlayabileceğini ve araştırma sorusunun \"hangi yöntem hangi tür sapmada "
        "üstündür?\" yönünde daraltılabileceğini düşündürmektedir."),
      p("Resmî ve düzeltilmiş etiketlerle elde edilen sonuçlar arasındaki büyük fark, etiket "
        "kalitesinin karşılaştırmanın sonucunu belirleyebileceğini göstermektedir; CICIDS2017 "
        "için benzer bir sonuca Engelen vd. (2021) de ulaşmıştır. Bu nedenle "
        "ilerleyen aşamada kendi laboratuvar ortamımızda, trafik üretim sisteminin tuttuğu "
        "bağımsız olay günlüğüyle etiketlenmiş deneyler yapılması planlanmaktadır.")]

# ---------- 8. Sınırlılıklar ----------
s += [p("8. SINIRLILIKLAR", H1),
      *maddeler([
          "Tek bir eğitim ve tek bir test günü kullanılmıştır; Cuma kaydında yalnızca 9 olay "
          "bulunduğundan olay düzeyindeki metrikler kaba kalmaktadır.",
          "Tekrarlar yalnızca modelin rastgeleliğini ölçmekte olup oturumlar arası değişkenliğin "
          "yerini tutmaz; güven aralıkları henüz hesaplanmamıştır.",
          "Bot etiket düzeltmesi bu çalışmada tanımlanan bir kurala dayanmaktadır ve veri setinin "
          "yazarlarınca doğrulanmamıştır.",
          "CICIDS2017, 2017 yılında kontrollü bir ortamda üretilmiş bir veri setidir; sonuçlar "
          "güncel gerçek ağlara doğrudan aktarılamaz.",
          "Etiket eşlemesi adres çifti ve dakika düzeyinde yapılmaktadır; CICFlowMeter ve Zeek "
          "akış tanımları birebir örtüşmemektedir."])]

# ---------- Kaynaklar ----------
s += [p("KAYNAKLAR", H1),
      *[p(k, KAY) for k in [
          "<a name=\"kay_engelen\"/>Engelen, G., Rimmer, V. ve Joosen, W. (2021). Troubleshooting an intrusion detection "
          "dataset: The CICIDS2017 case study. <i>IEEE Security and Privacy Workshops (SPW)</i>, 7–12.",
          "<a name=\"kay_lakhina\"/>Lakhina, A., Crovella, M. ve Diot, C. (2004). Diagnosing network-wide traffic anomalies. "
          "<i>ACM SIGCOMM Computer Communication Review</i>, 34(4), 219–230.",
          "<a name=\"kay_liu\"/>Liu, F. T., Ting, K. M. ve Zhou, Z.-H. (2008). Isolation forest. <i>Eighth IEEE "
          "International Conference on Data Mining (ICDM)</i>, 413–422.",
          "<a name=\"kay_meidan\"/>Meidan, Y., Bohadana, M., Mathov, Y., Mirsky, Y., Shabtai, A., Breitenbacher, D. ve "
          "Elovici, Y. (2018). N-BaIoT—Network-based detection of IoT botnet attacks using deep "
          "autoencoders. <i>IEEE Pervasive Computing</i>, 17(3), 12–22.",
          "<a name=\"kay_mirsky\"/>Mirsky, Y., Doitshman, T., Elovici, Y. ve Shabtai, A. (2018). Kitsune: An ensemble of "
          "autoencoders for online network intrusion detection. <i>Network and Distributed System "
          "Security Symposium (NDSS)</i>.",
          "<a name=\"kay_pedregosa\"/>Pedregosa, F. vd. (2011). Scikit-learn: Machine learning in Python. <i>Journal of "
          "Machine Learning Research</i>, 12, 2825–2830.",
          "<a name=\"kay_sharafaldin\"/>Sharafaldin, I., Lashkari, A. H. ve Ghorbani, A. A. (2018). Toward generating a new "
          "intrusion detection dataset and intrusion traffic characterization. <i>4th International "
          "Conference on Information Systems Security and Privacy (ICISSP)</i>, 108–116.",
          "<a name=\"kay_sommer\"/>Sommer, R. ve Paxson, V. (2010). Outside the closed world: On using machine learning for "
          "network intrusion detection. <i>IEEE Symposium on Security and Privacy</i>, 305–316.",
          "<a name=\"kay_zeek\"/>Zeek Project. (t.y.). <i>conn.log reference</i>. "
          "https://docs.zeek.org/en/master/reference/logs/conn.html"]]]

# ---------- Ek ----------
s += [p("EK-A. YENİDEN ÇALIŞTIRMA BİLGİLERİ", H1),
      p(f"Bütün kod ve ayarlar Git deposunda tutulmaktadır. Çalışma ortamı: Python {ayar['python']}, "
        f"scikit-learn {ayar['sklearn']} (Pedregosa vd., 2011), pandas {ayar['pandas']}, Zeek 9.0.0, macOS 15.7 (arm64). "
        "Deney aşağıdaki komutlarla yeniden üretilebilir:", N0),
      p("<font face='Courier' size='9'>.venv/bin/python src/zeek_isle.py &lt;pcap&gt; &lt;cikti_dizini&gt;<br/>"
        ".venv/bin/python src/deney_cicids.py --etiket duzeltilmis</font>",
        ParagraphStyle("KOD", parent=N0, leftIndent=0.6 * cm, leading=13))]

doc = RaporBelgesi(str(CIKTI), pagesize=A4, leftMargin=2.5 * cm, rightMargin=2.5 * cm,
                        topMargin=2.4 * cm, bottomMargin=2.2 * cm,
                        title="Cihaz Davranışına Dayalı Ağ Trafiği Anormallik Tespiti - Ara İlerleme Raporu",
                        author=HAZIRLAYAN.title())
doc.multiBuild(s, onFirstPage=sayfa_kapak, onLaterPages=sayfa_ic)
print(CIKTI)
