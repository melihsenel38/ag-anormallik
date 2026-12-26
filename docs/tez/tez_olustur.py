"""Lisans bitirme tezini üretir: docs/tez/tez.pdf

Biçim: Kırşehir Ahi Evran Üniversitesi Tez Yazım Kılavuzu (A4; sol 3, sağ/üst/alt 2,5 cm;
Times New Roman 12 pt, 1,5 satır aralığı; 1. derece başlıklar 14 pt, yeni sayfada;
şekil/tablo numaraları bölüm bazlı; Harvard atıf tekniği).
Sayılar experiments/ altındaki sonuç dosyalarından okunur. Rapor dosyalarına dokunmaz.

    .venv/bin/python docs/tez/tez_olustur.py
"""
import glob
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (Flowable, Image, KeepTogether, PageBreak, Paragraph,
                                SimpleDocTemplate, Spacer, Table, TableStyle)
from reportlab.platypus.tableofcontents import TableOfContents

KOK = Path(__file__).resolve().parents[2]
BURASI = Path(__file__).resolve().parent
CIKTI = BURASI / "tez.pdf"
GORSEL = BURASI / "gorseller"
GORSEL.mkdir(exist_ok=True)
RAPOR_GORSEL = KOK / "docs/rapor/gorseller"          # yalnızca okunur
LAB = KOK / "experiments/lab_20261216_161845"

# ---------- Künye (köşeli parantezli alanları doldurun) ----------
AD_SOYAD = "Melih ŞENEL"
UNIVERSITE = "KIRŞEHİR AHİ EVRAN ÜNİVERSİTESİ"
FAKULTE = "[FAKÜLTE ADI]"
BOLUM = "[BÖLÜM ADI]"
DANISMAN = "[Unvan Ad SOYAD]"
DANISMAN_EN = "[Title Name SURNAME]"
TEZ_TURU = "LİSANS BİTİRME TEZİ"
TEZ_TURU_EN = "B.Sc. THESIS"
BASLIK = "CİHAZ DAVRANIŞINA DAYALI AĞ TRAFİĞİ ANORMALLİK TESPİTİ"
BASLIK_EN = "DEVICE BEHAVIOUR-BASED NETWORK TRAFFIC ANOMALY DETECTION"
IL_YIL = "KIRŞEHİR / 2026"
AY_YIL, AY_YIL_EN = "Aralık 2026", "December 2026"

# ---------- Yazı tipleri ve stiller ----------
SUP = "/System/Library/Fonts/Supplemental/"
pdfmetrics.registerFont(TTFont("TNR", SUP + "Times New Roman.ttf"))
pdfmetrics.registerFont(TTFont("TNR-B", SUP + "Times New Roman Bold.ttf"))
pdfmetrics.registerFont(TTFont("TNR-I", SUP + "Times New Roman Italic.ttf"))
pdfmetrics.registerFont(TTFont("TNR-BI", SUP + "Times New Roman Bold Italic.ttf"))
pdfmetrics.registerFontFamily("TNR", normal="TNR", bold="TNR-B", italic="TNR-I", boldItalic="TNR-BI")
plt.rcParams["font.family"] = "Arial"

SOL, SAG, UST, ALT = 3 * cm, 2.5 * cm, 2.5 * cm, 2.5 * cm
GEN = A4[0] - SOL - SAG                     # 15,5 cm yazı alanı

N = ParagraphStyle("N", fontName="TNR", fontSize=12, leading=18, alignment=TA_JUSTIFY,
                   spaceBefore=10, spaceAfter=2)
N_TEK = ParagraphStyle("NT", parent=N, leading=14.5, spaceBefore=6)
MAD = ParagraphStyle("M", parent=N, leftIndent=0.7 * cm, bulletIndent=0.15 * cm,
                     spaceBefore=3, bulletFontName="TNR", bulletFontSize=12)
H1 = ParagraphStyle("H1", fontName="TNR-B", fontSize=14, leading=17, spaceBefore=0,
                    spaceAfter=24, alignment=TA_LEFT, keepWithNext=1)
H1O = ParagraphStyle("H1O", parent=H1)              # içindekilere girmeyen 1. derece başlık
H2 = ParagraphStyle("H2", fontName="TNR-B", fontSize=12, leading=15, spaceBefore=24,
                    spaceAfter=6, alignment=TA_JUSTIFY, keepWithNext=1)
H3 = ParagraphStyle("H3", parent=H2, spaceBefore=12, spaceAfter=6)
ORTA_B = ParagraphStyle("OB", fontName="TNR-B", fontSize=12, leading=14, alignment=TA_CENTER)
CAP_O = ParagraphStyle("CAPO", fontName="TNR", fontSize=11, leading=12.7, alignment=TA_CENTER)
CAP_J = ParagraphStyle("CAPJ", parent=CAP_O, alignment=TA_JUSTIFY)
HUCRE = ParagraphStyle("HC", fontName="TNR", fontSize=10, leading=12, alignment=TA_LEFT)
HUCRE_B = ParagraphStyle("HCB", parent=HUCRE, fontName="TNR-B")
KAY = ParagraphStyle("KAY", parent=N, leading=15, leftIndent=1 * cm, firstLineIndent=-1 * cm,
                     alignment=TA_LEFT, spaceBefore=6)
KOD = ParagraphStyle("KOD", fontName="Courier", fontSize=9, leading=12, leftIndent=0.5 * cm,
                     spaceBefore=6)
SIYAH = colors.black

YONTEM = {"sabit_esik": "Sabit eşik", "ortak_if": "Ortak IF", "cihaz_bazli_if": "Cihaz bazlı IF"}
SIRA = ["sabit_esik", "ortak_if", "cihaz_bazli_if"]
RENK = {"sabit_esik": "#8c8c8c", "ortak_if": "#4c78a8", "cihaz_bazli_if": "#e45756"}


def v(x, b=1):
    return f"{x:.{b}f}".replace(".", ",")


def yuzde(x):
    return f"%{x * 100:.0f}"


# ---------- Veriler ----------
def sonuc_oku(etiket):
    d = Path(glob.glob(str(KOK / f"experiments/cicids2017_{etiket}_*"))[0])
    s = pd.read_csv(d / "sonuclar.csv")
    return s.groupby(["hedef_yanlis_alarm", "yontem"]).mean(numeric_only=True), \
        json.loads((d / "ayarlar.json").read_text())


resmi, _ = sonuc_oku("resmi")
duz, ayar = sonuc_oku("duzeltilmis")
lab_sonuc = json.loads((LAB / "sonuclar.json").read_text())
lab_oturum = json.loads((LAB / "oturum.json").read_text())
lab_puan = pd.read_csv(LAB / "veri/puanlar.csv")
lab_olay = [json.loads(s) for s in (LAB / "veri/olaylar.jsonl").read_text().splitlines() if s]


def lab(yontem, esik):
    return next(r for r in lab_sonuc if r["yontem"] == yontem and r["esik"] == esik)


# ---------- Yeni grafikler (laboratuvar) ----------
def grafik_topoloji():
    from matplotlib.patches import FancyBboxPatch
    fig, ax = plt.subplots(figsize=(9, 3.6))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 4)
    ax.axis("off")
    ax.add_patch(FancyBboxPatch((0.2, 0.2), 9.6, 3.6, boxstyle="round,pad=0.02,rounding_size=0.15",
                                fc="#f7f7f7", ec="#999999", ls="--", lw=1))
    ax.text(0.4, 3.55, "MacBook Air (Apple M4) · UTM · yalnızca ana makine ağı (host-only), internet yok",
            fontsize=8.5, color="#555555")

    def kutu(x, y, w, h, baslik, alt, dolgu, kenar):
        ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h,
                                    boxstyle="round,pad=0.02,rounding_size=0.08",
                                    fc=dolgu, ec=kenar, lw=1.2))
        ax.text(x, y + 0.17, baslik, ha="center", va="center", fontsize=9, weight="bold")
        ax.text(x, y - 0.2, alt, ha="center", va="center", fontsize=7.5, linespacing=1.25)

    kutu(5, 2.85, 3.6, 0.85, "Mac (gözlemci) · 192.168.128.1",
         "Zeek 9.0 (canlı) · toplayıcı (src/canli.py) · Ağ Gözlem", "#e3ecf6", "#4c78a8")
    kutu(5, 1.6, 3.0, 0.6, "bridge100 (UTM sanal köprüsü)", "", "#eeeeee", "#8c8c8c")
    kutu(2.0, 0.85, 2.9, 0.8, "lab-istemci · 192.168.128.2",
         "Alpine Linux, 384 MB · normal kullanıcı\ntrafiği + kontrollü senaryolar", "#e8f1e4", "#54a24b")
    kutu(8.0, 0.85, 2.9, 0.8, "lab-sunucu · 192.168.128.3",
         "Alpine Linux, 384 MB · web (8080),\niperf3 (5201), syslog benzeri UDP", "#fbe4e2", "#e45756")
    for x, ad in ((3.45, "vmenet0"), (6.55, "vmenet1")):
        ax.plot([x, 5 - 1.5 if x < 5 else 5 + 1.5], [0.85, 1.6], color="#333333", lw=1)
        ax.text(x + (0.25 if x < 5 else -0.25), 1.3, ad, fontsize=7.5, style="italic",
                ha="left" if x < 5 else "right")
    ax.plot([5, 5], [1.9, 2.42], color="#333333", lw=1)
    ax.text(5.1, 2.12, "her vmenet arayüzü ayrı dinlenir (Pcap::bufsize=1)", fontsize=7.5,
            style="italic")
    fig.tight_layout()
    yol = GORSEL / "lab_topoloji.png"
    fig.savefig(yol, dpi=200)
    plt.close(fig)
    return yol


def grafik_canli_akis():
    adimlar = ["Zeek\n(vmenet0, vmenet1)", "conn.log\n(arayüz başına)", "Toplayıcı\n(tekilleştirme)",
               "Pencere kesinleşir\n(bitiş + 120 sn)", "Puan ve yüzdelik\n(3 yöntem)",
               "veri.json →\nAğ Gözlem"]
    fig, ax = plt.subplots(figsize=(9, 1.3))
    ax.set_xlim(0, len(adimlar))
    ax.set_ylim(0, 1)
    ax.axis("off")
    for i, a in enumerate(adimlar):
        ax.add_patch(plt.Rectangle((i + 0.06, 0.12), 0.88, 0.76, fc="#e8f1e4", ec="#2f6b2a", lw=1))
        ax.text(i + 0.5, 0.5, a, ha="center", va="center", fontsize=8)
        if i < len(adimlar) - 1:
            ax.annotate("", (i + 1.06, 0.5), (i + 0.94, 0.5),
                        arrowprops=dict(arrowstyle="->", color="#2f6b2a"))
    fig.tight_layout()
    yol = GORSEL / "canli_akis.png"
    fig.savefig(yol, dpi=200)
    plt.close(fig)
    return yol


def grafik_lab_zaman():
    t0 = lab_oturum["zaman"]["test_bas"]
    cihazlar = [("192.168.128.2", "lab-istemci"), ("192.168.128.3", "lab-sunucu"),
                ("192.168.128.1", "Mac (gözlemci)")]
    fig, axs = plt.subplots(3, 1, figsize=(9, 6.2), sharex=True)
    for ax, (ip, ad) in zip(axs, cihazlar):
        d = lab_puan[(lab_puan.cihaz == ip) & (lab_puan.pencere >= t0 - 30)]
        dk = (d.pencere + 15 - t0) / 60
        for y in SIRA:
            ax.plot(dk, d[f"p_{y}"], "o", ms=2.6, color=RENK[y], label=YONTEM[y])
        for o in lab_olay:
            ax.axvspan((o["bas"] - t0) / 60, (o["son"] - t0) / 60, color="#ffd8a8", alpha=0.7, lw=0)
        ax.axhline(99, color="#333333", ls="--", lw=0.8)
        ax.set_ylim(80, 101)
        ax.set_ylabel(f"{ad}\nyüzdelik", fontsize=8.5)
        ax.spines[["top", "right"]].set_visible(False)
        ax.tick_params(labelsize=8)
    for o in lab_olay:
        axs[0].text((o["bas"] - t0) / 60, 101.4, o["tur"], fontsize=6.5, rotation=0)
    axs[0].legend(fontsize=7.5, frameon=False, loc="lower left", ncol=3)
    axs[-1].set_xlabel("Test başlangıcından itibaren dakika", fontsize=9)
    fig.tight_layout()
    yol = GORSEL / "lab_zaman.png"
    fig.savefig(yol, dpi=200)
    plt.close(fig)
    return yol


TOPOLOJI, CANLI_AKIS, LAB_ZAMAN = grafik_topoloji(), grafik_canli_akis(), grafik_lab_zaman()


# ---------- Numaralama ----------
class Sayac:
    def __init__(self):
        self.bolum = 0
        self.ref = {"T": {}, "S": {}, "E": {}}
        self.say = {"T": 0, "S": 0, "E": 0}

    def yeni_bolum(self, n):
        self.bolum = n
        self.say = {"T": 0, "S": 0, "E": 0}

    def no(self, tur, anahtar):
        if anahtar not in self.ref[tur]:
            self.say[tur] += 1
            self.ref[tur][anahtar] = f"{self.bolum}.{self.say[tur]}"
        return self.ref[tur][anahtar]


SY = Sayac()


def de(no):
    """Bulunma eki: 3.1’de, 3.4’te, 4.6’da."""
    return {"0": "’da", "1": "’de", "2": "’de", "3": "’te", "4": "’te", "5": "’te",
            "6": "’da", "7": "’de", "8": "’de", "9": "’da"}[no[-1]]


def T(k):
    return SY.no("T", k)


def S(k):
    return SY.no("S", k)


def E(k):
    return SY.no("E", k)


# ---------- Yapı taşları ----------
class Bosluk(Flowable):
    """Sayfa başında da korunan dikey boşluk (1. derece başlık öncesi 60 nk)."""
    def __init__(self, h):
        super().__init__()
        self.h = h

    def wrap(self, *a):
        return 0, self.h

    def draw(self):
        pass


def p(t, s=N):
    return Paragraph(t, s)


def bolum(baslik, no=None, toc=True):
    if no is not None:
        SY.yeni_bolum(no)
    return [PageBreak(), Bosluk(60), p(baslik, H1 if toc else H1O)]


def maddeler(liste):
    return [Paragraph(m, MAD, bulletText="•") for m in liste]


def altyazi(metin):
    duz_metin = Paragraph(metin, CAP_O).getPlainText()
    tek = pdfmetrics.stringWidth(duz_metin, "TNR", 11) < GEN - 0.5 * cm
    return CAP_O if tek else CAP_J


def tablo(anahtar, baslik, veri, genislik):
    no = T(anahtar)
    metin = f"<b>Tablo {no}:</b> {baslik}"
    bas = Paragraph(metin, ParagraphStyle("TABLOBAS", parent=altyazi(metin),
                                          spaceBefore=12, spaceAfter=6, keepWithNext=1))
    hucreler = [[Paragraph(str(h), HUCRE_B if i == 0 else HUCRE) for h in satir]
                for i, satir in enumerate(veri)]
    t = Table(hucreler, colWidths=genislik, repeatRows=1, hAlign="CENTER")
    t.setStyle(TableStyle([
        ("LINEABOVE", (0, 0), (-1, 0), 1.0, SIYAH), ("LINEBELOW", (0, 0), (-1, 0), 0.5, SIYAH),
        ("LINEBELOW", (0, -1), (-1, -1), 1.0, SIYAH), ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 2.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5)]))
    return KeepTogether([bas, t, Spacer(1, 6)])


def sekil(anahtar, yol, aciklama, genislik=15 * cm):
    no = S(anahtar)
    w, h = ImageReader(str(yol)).getSize()
    metin = f"<b>Şekil {no}:</b> {aciklama}"
    alt = Paragraph(metin, ParagraphStyle("SEKILALT", parent=altyazi(metin),
                                          spaceBefore=6, spaceAfter=12))
    return KeepTogether([Spacer(1, 8), Image(str(yol), width=genislik, height=genislik * h / w),
                         alt])


def denklem(anahtar, ifade):
    no = E(anahtar)
    t = Table([[Paragraph(ifade, ParagraphStyle("DK", fontName="TNR", fontSize=12, leading=16)),
                Paragraph(f"({no})", ParagraphStyle("DKN", fontName="TNR", fontSize=12,
                                                     leading=16, alignment=TA_RIGHT))]],
              colWidths=[GEN - 1 * cm - 1.6 * cm, 1.6 * cm], hAlign="RIGHT")
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                           ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
    return [Spacer(1, 12), t, Spacer(1, 12)]


def sonuc_tablosu(anahtar, baslik, df, butce):
    satirlar = [["Yöntem", "Yanlış alarm/saat", "Alarm kesinliği", "ROC-AUC", "Bot", "DDoS", "PortScan"]]
    for y in SIRA:
        r = df.loc[(butce, y)]
        satirlar.append([YONTEM[y], v(r.yanlis_alarm_saat_basi), v(r.alarm_precision, 2),
                         v(r.roc_auc, 3), yuzde(r.yakalama_Bot), yuzde(r.yakalama_DDoS),
                         yuzde(r.yakalama_PortScan)])
    return tablo(anahtar, baslik, satirlar,
                 [3.0 * cm, 2.5 * cm, 2.4 * cm, 2.0 * cm, 1.6 * cm, 1.7 * cm, 2.1 * cm])


def lab_tablosu(anahtar, baslik, esik):
    satirlar = [["Yöntem", "Yakalanan olay", "Yanlış alarm/saat", "Alarm kesinliği",
                 "Yakalanan pencere", "Medyan gecikme"]]
    for y in SIRA:
        r = lab(y, esik)
        satirlar.append([YONTEM[y], f"{round(r['olay_yakalama'] * r['olay_sayisi'])}/{r['olay_sayisi']}",
                         v(r["yanlis_alarm_saat_basi"]), v(r["alarm_precision"], 2),
                         yuzde(r["pencere_yakalama"]), f"{r['gecikme_medyan_sn']:.0f} sn"])
    return tablo(anahtar, baslik, satirlar,
                 [3.0 * cm, 2.3 * cm, 2.5 * cm, 2.4 * cm, 2.6 * cm, 2.6 * cm])


# ---------- Belge ----------
def roma(n):
    s = ""
    for d, h in ((10, "x"), (9, "ix"), (5, "v"), (4, "iv"), (1, "i")):
        while n >= d:
            s += h
            n -= d
    return s


class Liste(TableOfContents):
    """Şekil veya tablo listesi: yalnızca kendi türündeki girdileri toplar."""
    def __init__(self, tur, **k):
        super().__init__(**k)
        self.tur = tur

    def notify(self, kind, stuff):
        if kind == self.tur:
            self.addEntry(*stuff)


class TezBelgesi(SimpleDocTemplate):
    SEVIYE = {"H1": 0, "H2": 1, "H3": 2}
    NUMARASIZ = 5          # dış kapak, iç kapak, tutanak, tez bildirimi: numara basılmaz

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.giris = 10 ** 6
        self._imler = 0

    def beforeDocument(self):
        self._imler = 0

    def sayfa_no(self, sayfa):
        return roma(sayfa - 1) if sayfa < self.giris else str(sayfa - self.giris + 1)

    def afterFlowable(self, f):
        if not isinstance(f, Paragraph):
            return
        ad = f.style.name
        if ad == "SEKILALT" or ad == "TABLOBAS":
            self.notify("SEKIL" if ad == "SEKILALT" else "TABLO",
                        (0, f.text, self.page))
            return
        if ad not in self.SEVIYE:
            return
        metin = f.getPlainText()
        if ad == "H1" and metin.startswith("1. GİRİŞ"):
            self.giris = self.page
        self._imler += 1
        anahtar = f"im{self._imler}"
        self.canv.bookmarkPage(anahtar)
        self.canv.addOutlineEntry(metin, anahtar, level=self.SEVIYE[ad], closed=True)
        self.notify("TOCEntry", (self.SEVIYE[ad], metin, self.page, anahtar))


def sayfa(canvas, doc):
    if doc.page < TezBelgesi.NUMARASIZ:
        return
    canvas.saveState()
    canvas.setFont("TNR-B", 10)
    canvas.drawCentredString(SOL + GEN / 2, 1.4 * cm, doc.sayfa_no(doc.page))
    canvas.restoreState()


def liste_stilleri():
    return [ParagraphStyle("L0", fontName="TNR", fontSize=11.5, leading=14, leftIndent=1.6 * cm,
                           firstLineIndent=-1.6 * cm, spaceBefore=4)]


def kapak(doc_ref):
    B = lambda s, t=14, sb=0: Paragraph(s, ParagraphStyle("K", fontName="TNR-B", fontSize=t,
                                                          leading=t * 1.2, alignment=TA_CENTER,
                                                          spaceBefore=sb))
    return [B("T.C."), B(UNIVERSITE), B(FAKULTE), B(BOLUM),
            Spacer(1, 3.2 * cm), B(BASLIK.replace("AĞ TRAFİĞİ ", "AĞ TRAFİĞİ<br/>"), 18),
            Spacer(1, 2.0 * cm), B(AD_SOYAD.split()[0] + " " + AD_SOYAD.split()[1]),
            Spacer(1, 2.4 * cm), B(TEZ_TURU, 16),
            Spacer(1, 3.6 * cm), B("<u>DANIŞMAN</u>"), B(DANISMAN),
            Spacer(1, 3.0 * cm), B(IL_YIL, 12)]


def hikaye(toplam_sayfa, doc_ref):
    global SY
    SY = Sayac()
    s = []
    cb1, oi1, se1 = (duz.loc[(0.01, y)] for y in ("cihaz_bazli_if", "ortak_if", "sabit_esik"))
    cb05, oi05 = duz.loc[(0.005, "cihaz_bazli_if")], duz.loc[(0.005, "ortak_if")]

    # ===== Dış kapak ve iç kapak =====
    s += kapak(doc_ref) + [PageBreak()] + kapak(doc_ref)

    # ===== Tutanak =====
    s += [PageBreak(), Bosluk(60), p("TUTANAK", H1O),
          p(f"“{BASLIK.title()}” adlı bu çalışma, ..../..../........ tarihinde aşağıdaki jüri "
            f"tarafından {BOLUM} lisans bitirme tezi olarak kabul edilmiştir."),
          Spacer(1, 1.2 * cm), p("<b>Tez Jürisi</b>", ParagraphStyle("TJ", parent=N, alignment=TA_CENTER))]
    for i, rol in enumerate(["(Danışman)", "", ""]):
        s += [Spacer(1, 0.9 * cm),
              Table([[Paragraph(f"Unvan Adı SOYADI {rol}<br/>Üniversite<br/>Fakülte", N_TEK),
                      Paragraph("İmza: ...........................", N_TEK)]],
                    colWidths=[9.5 * cm, 6 * cm])]

    # ===== Tez bildirimi =====
    s += [PageBreak(), Bosluk(60), p("TEZ BİLDİRİMİ", H1O),
          p("Tez içindeki bütün bilgilerin etik davranış ve akademik kurallar çerçevesinde elde "
            "edilerek sunulduğunu, ayrıca tez yazım kurallarına uygun olarak hazırlanan bu "
            "çalışmada bana ait olmayan her türlü ifade ve bilginin kaynağına eksiksiz atıf "
            "yapıldığını bildiririm."),
          p("Bu çalışmada kullanılan aktif trafik deneyleri yalnızca dış ağlardan yalıtılmış, "
            "yazara ait sanal makinelerde yapılmış; üçüncü taraf sistemlere hiçbir test trafiği "
            "gönderilmemiş ve zararlı yazılım çalıştırılmamıştır. Çalışma herhangi bir kurum "
            "tarafından fon desteği almamıştır."),
          Spacer(1, 1.2 * cm), p(AD_SOYAD, ParagraphStyle("IM", parent=N, alignment=TA_RIGHT))]

    # ===== Önsöz (iv) =====
    s += bolum("ÖNSÖZ") + [
        p("Bu tez çalışmasında, bir ağdaki cihazların olağan iletişim davranışını öğrenen ve bu "
          "davranıştan sapmaları anlaşılır göstergelerle sunan bir prototip geliştirilmiş; cihaz "
          "bazlı modellemenin yanlış alarm ve tespit dengesine etkisi hem açık bir veri setinde "
          "hem de kurulan izole bir laboratuvar ağında incelenmiştir."),
        p(f"Çalışmanın her aşamasında yol gösteren danışmanım {DANISMAN}’a, değerlendirmeleriyle "
          "katkı sağlayan jüri üyelerine ve öğrenim hayatım boyunca desteklerini esirgemeyen "
          "aileme teşekkür ederim."),
        Spacer(1, 1 * cm),
        Table([[Paragraph(AY_YIL, N), Paragraph(AD_SOYAD, ParagraphStyle("R", parent=N, alignment=TA_RIGHT))]],
              colWidths=[GEN / 2, GEN / 2])]

    # ===== İçindekiler, şekil ve tablo listeleri =====
    toc = TableOfContents(dotsMinLevel=0, rightColumnWidth=1.2 * cm,
                          formatter=lambda n: doc_ref[0].sayfa_no(n))
    toc.levelStyles = [
        ParagraphStyle("I0", fontName="TNR-B", fontSize=12, leading=15, spaceBefore=5),
        ParagraphStyle("I1", fontName="TNR", fontSize=12, leading=15, leftIndent=0.8 * cm),
        ParagraphStyle("I2", fontName="TNR", fontSize=12, leading=15, leftIndent=1.6 * cm)]
    sag = ParagraphStyle("SN", fontName="TNR-B", fontSize=12, leading=15, alignment=TA_RIGHT)
    s += bolum("İÇİNDEKİLER", toc=False) + [p("Sayfa", sag), toc]
    for baslik, tur in (("ŞEKİL LİSTESİ", "SEKIL"), ("TABLO LİSTESİ", "TABLO")):
        lst = Liste(tur, dotsMinLevel=0, rightColumnWidth=1.2 * cm,
                    formatter=lambda n: doc_ref[0].sayfa_no(n))
        lst.levelStyles = liste_stilleri()
        s += bolum(baslik) + [p("Sayfa", sag), lst]

    # ===== Simge ve kısaltma listesi =====
    def liste(satirlar, sol):
        t = Table([[Paragraph(f"<b>{sol}</b>", N_TEK), Paragraph("<b>Açıklama</b>", N_TEK)]] +
                  [[Paragraph(a, ParagraphStyle("SA", parent=N_TEK, fontName="TNR-B", spaceBefore=1)),
                    Paragraph(": " + b, ParagraphStyle("SB", parent=N_TEK, spaceBefore=1))]
                   for a, b in satirlar], colWidths=[3.0 * cm, GEN - 3.0 * cm], hAlign="LEFT")
        t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                               ("LEFTPADDING", (0, 0), (-1, -1), 0),
                               ("TOPPADDING", (0, 0), (-1, -1), 0.5),
                               ("BOTTOMPADDING", (0, 0), (-1, -1), 0.5)]))
        return t
    simgeler = [("<i>c</i>(<i>n</i>)", "n örnekli ağaçta başarısız aramanın ortalama yol uzunluğu"),
                ("<i>E</i>(<i>h</i>(<i>x</i>))", "x noktasının ağaçlardaki ortalama yol uzunluğu"),
                ("<i>H</i>(<i>i</i>)", "Harmonik sayı"),
                ("<i>Q</i><sub><i>p</i></sub>", "p yüzdelik (quantile) değeri"),
                ("<i>q</i><sub><i>j</i></sub>", "j. özelliğin eğitimdeki 99. yüzdelik değeri"),
                ("<i>r</i>", "Hedef yanlış alarm oranı (yanlış alarm bütçesi)"),
                ("<i>s</i>(<i>x</i>)", "Anormallik puanı"),
                ("τ", "Alarm eşiği"),
                ("×", "Eşleştirme (cihaz × pencere: her cihaz ve zaman penceresi çifti)"),
                ("%", "Yüzde")]
    kisaltmalar = [("BPF", "Berkeley Packet Filter (Berkeley Paket Süzgeci)"),
                   ("C&amp;C", "Command and Control (Komuta ve Kontrol)"),
                   ("CICIDS2017", "Kanada Siber Güvenlik Enstitüsü Saldırı Tespit Veri Seti 2017"),
                   ("DDoS", "Distributed Denial of Service (Dağıtık Hizmet Engelleme)"),
                   ("HTTP", "Hypertext Transfer Protocol (Hiper Metin Aktarım Protokolü)"),
                   ("IF", "Isolation Forest (Yalıtım Ormanı)"),
                   ("IoT", "Internet of Things (Nesnelerin İnterneti)"),
                   ("IP", "Internet Protocol (İnternet Protokolü)"),
                   ("MD5", "Message-Digest Algorithm 5 (Mesaj Özeti Algoritması 5)"),
                   ("mDNS", "Multicast DNS (Çok Noktaya Yayın Alan Adı Sistemi)"),
                   ("PCA", "Principal Component Analysis (Temel Bileşen Analizi)"),
                   ("PCAP", "Packet Capture (Paket Yakalama dosya biçimi)"),
                   ("p95, p99", "95. ve 99. yüzdelik değerler"),
                   ("ROC-AUC", "ROC Eğrisi Altında Kalan Alan"),
                   ("S0", "Zeek bağlantı durumu: istek görülmüş, yanıt görülmemiş"),
                   ("SSH", "Secure Shell (Güvenli Kabuk)"),
                   ("TCP", "Transmission Control Protocol (İletim Kontrol Protokolü)"),
                   ("UDP", "User Datagram Protocol (Kullanıcı Veri Birimi Protokolü)"),
                   ("UTC", "Coordinated Universal Time (Eşgüdümlü Evrensel Zaman)"),
                   ("VM", "Virtual Machine (Sanal Makine)")]
    s += bolum("SİMGE VE KISALTMA LİSTESİ") + [liste(simgeler, "Simgeler"), Spacer(1, 0.8 * cm),
                                             liste(kisaltmalar, "Kısaltmalar")]

    # ===== Özet ve Abstract =====
    def ozet_basi(tur, baslik, uni, birim, dan):
        return [p(tur, ORTA_B), Spacer(1, 14),
                p(baslik, ParagraphStyle("OT", parent=ORTA_B, fontSize=12, leading=15)), Spacer(1, 12),
                p(AD_SOYAD, ORTA_B), Spacer(1, 10), p(uni, ORTA_B), p(birim, ORTA_B), Spacer(1, 10),
                p(dan, ORTA_B), Spacer(1, 4)]
    s += bolum("ÖZET") + ozet_basi(TEZ_TURU, BASLIK, "Kırşehir Ahi Evran Üniversitesi",
                                   f"{FAKULTE.title() if '[' not in FAKULTE else FAKULTE}<br/>"
                                   f"{BOLUM.title() if '[' not in BOLUM else BOLUM}",
                                   f"Danışman: {DANISMAN}") + [
        p("Bu çalışmada, ağdaki her cihazın olağan iletişim davranışını öğrenen ve bu davranıştan "
          "sapmaları gösteren bir anormallik tespit prototipi geliştirilmiş; cihaz başına "
          "öğrenilen normal profillerin, sabit eşik ve tüm ağ için tek bir ortak modele göre "
          "yanlış alarm ve tespit dengesine etkisi incelenmiştir. Ham trafik Zeek ile bağlantı "
          "kayıtlarına, bu kayıtlar cihaz ve 30 saniyelik pencere bazında 13 özelliğe "
          "dönüştürülmüş; sabit eşik, ortak Isolation Forest ve cihaz bazlı Isolation Forest "
          "yöntemleri doğrulama verisinde seçilen aynı yanlış alarm bütçesiyle karşılaştırılmıştır. "
          "CICIDS2017 veri setinde resmî Bot etiketlerinin öğleden sonra kesildiği belirlenmiş ve "
          "düzeltilmiş bir etiket sürümü hazırlanmıştır. Düzeltilmiş etiketlerle %1 bütçede cihaz "
          f"bazlı yaklaşım Bot pencerelerinin {yuzde(cb1.yakalama_Bot)}'unu (ortak model "
          f"{yuzde(oi1.yakalama_Bot)}) en yüksek alarm kesinliğiyle ({v(cb1.alarm_precision, 2)}) "
          "yakalamış, geçmişi olmayan bir adresten gelen DDoS saldırısında ise sabit eşik "
          f"{yuzde(se1.yakalama_DDoS)} ile en iyi sonucu vermiştir. Ardından iki Alpine sanal "
          "makinesinden oluşan izole bir laboratuvar kurulmuş, Zeek canlı dinlenerek 90 dakikalık "
          "öğrenme ve 8 kontrollü senaryolu 55 dakikalık bir test yapılmıştır. Sabit eşik 8 olayın "
          "tamamını yanlış alarmsız yakalarken Isolation Forest yöntemleri %99 eşiğinde 2 olay "
          "yakalamış; bunun nedeni, eğitim aralığının çok dışındaki değerlerde Isolation Forest "
          "puanının doyması olarak belirlenmiştir. Sonuçlar, yöntemlerin farklı sapma türlerinde "
          "üstün olduğunu ve birlikte kullanılmalarının uygun olacağını göstermektedir. Analiz "
          "sonuçları, geliştirilen Ağ Gözlem macOS uygulamasıyla görselleştirilmiştir.", N_TEK),
        p(f"{AY_YIL}, {toplam_sayfa} Sayfa.", N_TEK),
        p("<b>Anahtar Kelimeler:</b> Anormallik tespiti, Ağ trafiği, Isolation Forest, Zeek, "
          "Cihaz profili", N_TEK)]

    s += bolum("ABSTRACT") + ozet_basi(TEZ_TURU_EN, BASLIK_EN, "Kırşehir Ahi Evran University",
                                       "[Faculty Name]<br/>[Department Name]",
                                       f"Supervisor: {DANISMAN_EN}") + [
        p("In this study, an anomaly detection prototype was developed that learns the usual "
          "communication behaviour of each device in a network and reports deviations from it. "
          "The effect of per-device normal profiles on the balance between false alarms and "
          "detection was compared with a fixed threshold and a single network-wide model. Raw "
          "traffic was converted into connection logs with Zeek and then into 13 features per "
          "device and 30-second window; a fixed threshold, a shared Isolation Forest and "
          "per-device Isolation Forests were compared under the same false alarm budget selected "
          "on validation data. In the CICIDS2017 dataset, the official Bot labels were found to "
          "stop in the afternoon, and a corrected label version was prepared. With corrected "
          f"labels and a 1% budget, the per-device approach detected {cb1.yakalama_Bot*100:.0f}% "
          f"of Bot windows (shared model {oi1.yakalama_Bot*100:.0f}%) with the highest alarm "
          f"precision ({cb1.alarm_precision:.2f}), while the fixed threshold performed best "
          f"({se1.yakalama_DDoS*100:.0f}%) on a DDoS attack from an address with no history. An "
          "isolated laboratory of two Alpine virtual machines was then built, and Zeek was used "
          "live for a 90-minute learning period and a 55-minute test with 8 controlled "
          "scenarios. The fixed threshold detected all 8 events without false alarms, whereas "
          "the Isolation Forest methods detected 2 events at the 99th percentile threshold; the "
          "cause was identified as score saturation of Isolation Forest for values far outside "
          "the training range. The results indicate that the methods excel at different types "
          "of deviation and are best used together. The results are visualised with the "
          "developed macOS application, Ağ Gözlem.", N_TEK),
        p(f"{AY_YIL_EN}, {toplam_sayfa} Pages.", N_TEK),
        p("<b>Keywords:</b> Anomaly detection, Network traffic, Isolation Forest, Zeek, "
          "Device profiling", N_TEK)]

    # ===================== 1. GİRİŞ =====================
    s += bolum("1. GİRİŞ", 1) + [
        p("Bir ağdaki her cihazın (bilgisayar, sunucu, yazıcı vb.) kendine özgü bir iletişim "
          "alışkanlığı vardır: gün içinde kaç bağlantı kurduğu, kaç farklı adres ve porta eriştiği, "
          "ne kadar veri gönderip aldığı büyük ölçüde düzenlidir. Ağ güvenliğinde yaygın kullanılan "
          "imza tabanlı yöntemler bilinen saldırıları yakalayabilmekle birlikte, cihazların olağan "
          "davranışından sapmaları tek başına ortaya koymakta yetersiz kalabilir. Anormallik "
          "tespiti bu boşluğu doldurmayı amaçlar (Chandola ve diğ., 2009); ancak pratikte yanlış "
          "alarmların yüksek maliyeti, bu yaklaşımın yaygınlaşmasının önündeki başlıca "
          "engellerden biri olarak gösterilmektedir (Sommer ve Paxson, 2010)."),
        p("Farklı kullanım alışkanlıklarına sahip cihazların tek bir ortak ölçütle "
          "değerlendirilmesi, bir cihaz için olağan olan yoğunluğun başka bir cihaz için alarm "
          "üretmesine yol açabilir. Cihaz başına ayrı model eğitme fikri, davranışı dar ve kararlı "
          "olan IoT cihazlarında başarıyla uygulanmıştır (Meidan ve diğ., 2018). Bu tezde aynı "
          "fikrin, davranışı daha değişken olan genel amaçlı bilgisayar ve sunuculardan oluşan "
          "ağlarda yanlış alarm ve tespit dengesine etkisi incelenmektedir."),
        p("1.1. Amaç ve Araştırma Sorusu", H2),
        p("Çalışmanın amacı, ağ cihazlarının normal iletişim davranışından sapmaları belirleyen, "
          "kullanıcıya açıklanabilir göstergelerle (ör. “bağlantı sayısı olağanın 5 katı”) uyarı "
          "sunan bir yazılım prototipi geliştirmek ve cihaz bazlı modellemenin etkisini kontrollü, "
          "tekrarlanabilir deneylerle ölçmektir. Çalışmanın temel tanımları Tablo "
          f"{T('tanim')}{de(T('tanim'))} verilmiştir."),
        tablo("tanim", "Çalışmanın temel tanımları.",
              [["Başlık", "Açıklama"],
               ["Araştırma sorusu", "Cihazlara özgü normal trafik profilleri, ortak bir model veya "
                "sabit eşik kullanmaya kıyasla benzer tespit oranında yanlış alarm sayısını azaltabilir mi?"],
               ["Hipotez", "Cihaz bazlı profiller, cihazlar arasındaki kullanım farklarını dikkate "
                "alarak belirli koşullarda yanlış alarm sayısını azaltabilir."],
               ["Temel ayrım", "Anormallik, saldırı ile eş anlamlı değildir. Planlı yedekleme gibi "
                "normal yoğunluklar da istatistiksel sapma oluşturabilir; yalnızca trafik "
                "özelliklerinden niyet kesin olarak çıkarılamaz."]],
              [3.4 * cm, 12.1 * cm]),
        p("1.2. Kapsam", H2),
        p("Çalışmanın kapsamına kaydedilmiş ağ trafiğinin analizi, cihaz ve zaman penceresi "
          "bazında özellik çıkarımı, üç yaklaşımın karşılaştırılması, sonuçları gösteren yerel bir "
          "görselleştirme uygulaması ve dış ağlardan yalıtılmış bir sanal laboratuvarda kontrollü "
          "trafikle yapılan canlı deneyler girmektedir. Şüpheli trafiğin otomatik engellenmesi, "
          "ticari bir güvenlik ürünü geliştirilmesi, bütün saldırı türlerinin tespit edilebileceği "
          "iddiası, üçüncü taraf ağlarda test yapılması ve zararlı yazılım çalıştırılması kapsam "
          "dışında bırakılmıştır."),
        p("1.3. Tezin Düzeni", H2),
        p("İkinci bölümde anormallik tespiti, bağlantı kayıtları, Isolation Forest algoritması ve "
          "ilgili çalışmalar özetlenmektedir. Üçüncü bölümde çalışma ortamı, veri seti, analiz "
          "hattı, karşılaştırılan yöntemler, değerlendirme yöntemi, canlı laboratuvar ve Ağ Gözlem "
          "uygulaması anlatılmaktadır. Dördüncü bölümde CICIDS2017 ve laboratuvar deneylerinin "
          "bulguları, beşinci bölümde ise tartışma, sınırlılıklar, sonuç ve öneriler verilmektedir.")]

    # ===================== 2. GENEL KISIMLAR =====================
    s += bolum("2. GENEL KISIMLAR", 2) + [
        p("2.1. Ağ Trafiğinde Anormallik Tespiti", H2),
        p("Anormallik tespiti, verinin beklenen davranışa uymayan kısımlarını bulma problemidir "
          "(Chandola ve diğ., 2009). Ağ güvenliğinde iki temel yaklaşım vardır: bilinen "
          "saldırıların izlerini arayan imza tabanlı tespit ve normal davranışı modelleyip bundan "
          "sapmaları işaretleyen anormallik tabanlı tespit. İkinci yaklaşım daha önce görülmemiş "
          "davranışları da yakalayabilir; buna karşın normal trafiğin çeşitliliği nedeniyle yanlış "
          "alarm üretmeye daha yatkındır. Sommer ve Paxson (2010), makine öğrenmesine dayalı "
          "tespitin gerçek ağlarda yaygınlaşmamasının nedenleri olarak yanlış alarmların yüksek "
          "maliyetini, trafiğin çeşitliliğini ve model çıktısının operatör için anlamlı biçimde "
          "açıklanması gereğini göstermiştir. Bu tezde karşılaştırmaların sabit bir yanlış alarm "
          "bütçesinde yapılması ve alarmların özellik düzeyindeki sapmalarla birlikte sunulması bu "
          "tartışmaya dayanmaktadır."),
        p("2.2. Bağlantı Kayıtları ve Zeek", H2),
        p("Ham paket kayıtları (PCAP) çok büyük ve ayrıntılıdır; anormallik tespitinde çoğunlukla "
          "bağlantı (akış) düzeyinde özetler kullanılır. Bu çalışmada, kökeni Bro sistemine "
          "dayanan (Paxson, 1999) açık kaynaklı Zeek ağ izleme aracı kullanılmıştır. Zeek her "
          "bağlantı için conn.log dosyasına bir satır yazar; satırda başlangıç zamanı, kaynak ve "
          "hedef adres ile port, protokol, süre, iki yönde aktarılan bayt ve paket sayısı ve "
          "bağlantı durumu bulunur (Zeek Project, 2025). Zeek bir bağlantıyı ancak kapandığında "
          "veya zaman aşımına uğradığında yazdığından, canlı izlemede kayıtlar belirli bir "
          "gecikmeyle oluşur; bu durum Bölüm 3.8’de ele alınmaktadır."),
        p("2.3. Isolation Forest", H2),
        p("Isolation Forest (IF), anormal noktaların az sayıda ve farklı oldukları için rastgele "
          "bölmelerle daha kolay yalıtılabileceği fikrine dayanan denetimsiz bir yöntemdir (Liu ve "
          "diğ., 2008; Liu ve diğ., 2012). Algoritma, eğitim verisinden alınan alt örneklerle çok "
          "sayıda rastgele ağaç kurar; her düğümde rastgele bir özellik ve bu özelliğin eğitimdeki "
          "en küçük ve en büyük değeri arasında rastgele bir bölme noktası seçilir. Bir noktanın "
          "kökten yaprağa kadar olan yol uzunluğu h(x) kısaldıkça nokta daha anormal kabul edilir. "
          f"Anormallik puanı Denklem ({E('if')}) ile hesaplanır:"),
        *denklem("if", "<i>s</i>(<i>x</i>, <i>n</i>) = 2<super>−<i>E</i>(<i>h</i>(<i>x</i>)) / "
                 "<i>c</i>(<i>n</i>)</super>,  <i>c</i>(<i>n</i>) = 2<i>H</i>(<i>n</i> − 1) − "
                 "2(<i>n</i> − 1)/<i>n</i>"),
        p("Burada E(h(x)) noktanın ağaçlardaki ortalama yol uzunluğu, n alt örnek büyüklüğü, "
          "c(n) normalizasyon terimi ve H(i) ≈ ln(i) + 0,5772 harmonik sayıdır. Puan 1’e "
          "yaklaştıkça nokta anormaldir. Bölme noktaları eğitim verisinin değer aralığından "
          "seçildiğinden, bu aralığın çok dışındaki bir değer en uç normal noktalarla aynı kenar "
          "bölmesine düşer; bu özellik canlı laboratuvar bulgularında belirleyici olmuştur "
          "(Bölüm 4.3)."),
        p("2.4. İlgili Çalışmalar", H2),
        p("Lakhina ve diğ. (2004), ağ bağlantılarındaki trafik hacimlerine temel bileşen analizi "
          "uygulayarak ağ genelindeki anormallikleri tespit etmiştir; bu yaklaşım cihazların "
          "olağan davranışını ayrıca ele almaz. Mirsky ve diğ. (2018) Kitsune sisteminde paket "
          "akışından konak, kanal ve soket bağlamlarında artımlı istatistikler çıkarıp bunları "
          "çevrimiçi bir otokodlayıcı topluluğuyla puanlamıştır; sistem ağ geçidinde tek bir model "
          "olarak çalışır. Meidan ve diğ. (2018) N-BaIoT çalışmasında her IoT cihazı için yalnızca "
          "zararsız trafikle ayrı bir derin otokodlayıcı eğitmiş ve Mirai ile BASHLITE botnet "
          "saldırılarını tespit etmiştir. Cihaz başına model fikri bu teze en yakın yaklaşımdır; "
          "ancak bu tezde genel amaçlı cihazlar incelenmekte ve cihaz başına modeller aynı yanlış "
          f"alarm bütçesinde ortak model ve sabit eşikle doğrudan karşılaştırılmaktadır (Tablo {T('ilgili')})."),
        tablo("ilgili", "Benzer çalışmalarla karşılaştırma.",
              [["Çalışma", "Veri", "Gözlem birimi", "Model kapsamı", "Yöntem", "Bu tezle ilişkisi"],
               ["Lakhina ve diğ. (2004)", "Omurga ağ trafiği", "Bağlantı başına hacim", "Tek, ağ geneli",
                "PCA", "Ağ geneli bakış; cihaz profili yok."],
               ["Sommer ve Paxson (2010)", "–", "–", "–", "Konum makalesi",
                "Yanlış alarm maliyeti ve açıklanabilirlik ölçütleri yönlendirmiştir."],
               ["Mirsky ve diğ. (2018)", "Yazarların ağ ortamları", "Paket (çevrimiçi)", "Tek model",
                "Otokodlayıcı topluluğu", "Denetimsiz yaklaşım ortak; cihaz başına model yok."],
               ["Meidan ve diğ. (2018)", "Ticari IoT cihazları", "Pencereli akış istatistikleri",
                "Cihaz başına", "Derin otokodlayıcı", "En yakın yaklaşım; IoT yerine genel amaçlı cihazlar."],
               ["Engelen ve diğ. (2021)", "CICIDS2017", "Akış", "–", "Yeniden etiketleme",
                "Etiket hatalarının sonucu etkilediği bu tezde de gözlenmiştir."],
               ["Bu tez", "CICIDS2017 ve izole laboratuvar", "Cihaz × 30 sn pencere",
                "Ortak ve cihaz başına", "IF, sabit eşik", "Aynı bütçede üç yaklaşımın karşılaştırılması."]],
              [2.6 * cm, 2.5 * cm, 2.4 * cm, 2.2 * cm, 2.3 * cm, 3.5 * cm]),
        p("2.5. Veri Setleri ve Etiket Kalitesi", H2),
        p("Saldırı tespiti araştırmalarında CICIDS2017 (Sharafaldin ve diğ., 2018) ve UNSW-NB15 "
          "(Moustafa ve Slay, 2015) gibi etiketli veri setleri yaygın olarak kullanılır. CICIDS2017, "
          "kontrollü bir ağda beş gün boyunca üretilmiş normal trafik ile Bot, PortScan, DDoS gibi "
          "saldırıları içerir. Engelen ve diğ. (2021), bu veri setinde akış oluşturma ve "
          "etiketleme kaynaklı hatalar bildirmiştir. Etiket hataları, özellikle yanlış alarm "
          "ölçümünü doğrudan etkilediğinden bu tezde hem resmî hem düzeltilmiş etiketlerle sonuç "
          "verilmiş; laboratuvar deneylerinde ise etiketler trafik üreten betiklerin tuttuğu "
          "bağımsız bir olay günlüğünden alınmıştır.")]

    # ===================== 3. MATERYAL VE YÖNTEM =====================
    s += bolum("3. MATERYAL VE YÖNTEM", 3) + [
        p("3.1. Çalışma Ortamı ve Süreç", H2),
        p("Bütün çalışmalar kişisel bir bilgisayarda yürütülmüş; mevcut olanaklar yeterli "
          "olduğundan ek donanım, bulut sunucusu veya ücretli servis kullanılmamıştır. Çalışma "
          f"süresince yapılan işler ve çıktıları Tablo {T('isler')}{de(T('isler'))}, CICIDS2017 deneyi sırasında "
          f"izlenen iş akışı Şekil {S('isakisi')}{de(S('isakisi'))} verilmiştir. Akışta, son testten sonra "
          "alarmların etiketlerle tutarlılığı denetlenmiş; tutarsızlığın kaynağı incelenerek etiket "
          "düzeltmesi yapılmış ve değerlendirme yinelenmiştir."),
        tablo("isler", "Çalışma süresince yapılan işler.",
              [["No", "Çalışma", "Çıktı"],
               ["1", "Donanım envanteri", "MacBook Air (Apple M4, arm64), 16 GB RAM, yaklaşık 110 GB boş disk."],
               ["2", "Geliştirme ortamı", f"macOS 15.7, Homebrew, Python {ayar['python']}, Zeek 9.0; pandas, "
                "scikit-learn, matplotlib; Git sürüm kontrolü."],
               ["3", "Özellik çıkarma hattı", "Zeek conn.log okuyucusu ve cihaz × pencere özellik tablosu; "
                "örnek kayıt üzerinde ham verilerle elle doğrulama."],
               ["4", "Veri temini", "CICIDS2017 Pazartesi (10,8 GB) ve Cuma (8,8 GB) PCAP kayıtları ile "
                "etiketli akış dosyaları (272 MB); MD5 özetleri resmî değerlerle doğrulanmıştır."],
               ["5", "Zeek ile işleme", "Pazartesi kaydı 66 s, Cuma kaydı 68 s; en yüksek bellek "
                "kullanımı yaklaşık 140 MB."],
               ["6", "Yöntem ve değerlendirme kodu", "Üç karşılaştırma yöntemi, eşik seçimi, etiket "
                "eşleme, olay ve pencere düzeyinde metrikler."],
               ["7", "CICIDS2017 deneyi", "5 tekrar × 3 yanlış alarm bütçesi; resmî ve düzeltilmiş "
                "etiketlerle iki sürüm; bütün ayar ve sonuçlar kayıt altında."],
               ["8", "Ağ Gözlem uygulaması", "SwiftUI ile macOS görselleştirme uygulaması; kayıt "
                "oynatma ve canlı laboratuvar kipleri."],
               ["9", "Laboratuvar kurulumu", "UTM üzerinde iki Alpine Linux sanal makinesi; "
                "internete kapalı ana makine ağı; normal trafik betikleri."],
               ["10", "Canlı izleme hattı", "Zeek canlı dinleme, arayüzler arası tekilleştirme, "
                "gecikme ölçümü ve pencere bekleme payı; canlı puanlama."],
               ["11", "Canlı test oturumu", "90 dk öğrenme, 8 kontrollü senaryolu 55 dk test, "
                "bağımsız olay günlüğü ve otomatik değerlendirme."]],
              [1.0 * cm, 3.8 * cm, 10.7 * cm]),
        sekil("isakisi", RAPOR_GORSEL / "is_akisi.png", "CICIDS2017 deneyinde izlenen iş akışı."),
        p("3.2. Sistem Mimarisi", H2),
        p(f"Geliştirilen analiz hattı altı aşamadan oluşmaktadır (Şekil {S('akis')}): (1) ham "
          "trafik kaydının (PCAP) alınması, (2) Zeek ile bağlantı kayıtlarına dönüştürülmesi, (3) "
          "bağlantıların cihaz ve 30 saniyelik pencereye göre gruplanıp özelliklerin çıkarılması, "
          "(4) her pencereye anormallik puanı verilmesi, (5) doğrulama verisinde belirlenen eşikle "
          "alarm üretilmesi ve (6) alarmların değerlendirilmesi. Etiketler modele hiçbir aşamada "
          "verilmemekte, yalnızca son aşamada değerlendirme için kullanılmaktadır. Aynı hat canlı "
          "laboratuvarda da kullanılmış; yalnızca ilk iki aşama canlı dinlemeyle değiştirilmiştir "
          "(Bölüm 3.8)."),
        sekil("akis", RAPOR_GORSEL / "akis.png", "Analiz hattının aşamaları."),
        p("3.3. Veri Seti ve Bölümleme", H2),
        p("CICIDS2017 veri setinden (Sharafaldin ve diğ., 2018) yalnızca normal trafik içeren "
          "Pazartesi kaydı ile Bot, PortScan ve DDoS saldırılarını içeren Cuma kaydı kullanılmıştır. "
          f"Veri, zaman sırası korunarak üç bölüme ayrılmıştır (Tablo {T('bolumleme')}). Modeller "
          "yalnızca normal trafikle eğitilmiş, Cuma kaydı yalnızca son testte kullanılmıştır."),
        tablo("bolumleme", "CICIDS2017 veri bölümlemesi.",
              [["Bölüm", "Kaynak", "Pencere sayısı"],
               ["Eğitim", "Pazartesi, ilk 5 saat (yalnızca normal trafik)", f"{ayar['egitim_pencere']:,}".replace(",", ".")],
               ["Doğrulama", "Pazartesi, son ~3 saat (eşik seçimi)", f"{ayar['dogrulama_pencere']:,}".replace(",", ".")],
               ["Son test", "Cuma, tamamı (~8 saat); Bot, PortScan, DDoS", f"{ayar['test_pencere']:,}".replace(",", ".")]],
              [3.0 * cm, 9.0 * cm, 3.5 * cm]),
        p("3.4. Ön İşleme ve Alınan Kararlar", H2),
        p("Ham paket kayıtları Zeek ile bağlantı kayıtlarına dönüştürülmüştür. Çalışma sırasında "
          "sonuçları doğrudan etkileyebilecek dört teknik konu belirlenmiş ve gerekçeleriyle kayda "
          f"geçirilmiştir (Tablo {T('sorunlar')})."),
        tablo("sorunlar", "Karşılaşılan teknik sorunlar ve alınan kararlar.",
              [["Konu", "Sorun", "Karar"],
               ["Zeek çalışma kipi", "Hızlı çalışan “bare mode”, kaydın ortasından yakalanan bağlantıların "
                "yönünü ters yazmakta; trafik yanlış cihaza atfedilmektedir.",
                "Tam kip kullanılmış; örnek kayıtta standart çıktıyla birebir aynı sonuç elde edilmiştir."],
               ["UDP ve başarısız bağlantı", "Tek yönlü normal UDP trafiği (ör. mDNS) S0 durumunda görünmekte "
                "ve tamamen başarısız sayılmaktadır.",
                "Başarısız bağlantı oranı yalnızca TCP için hesaplanmış; UDP için ayrı yanıtsız bağlantı oranı tanımlanmıştır."],
               ["Etiket zaman damgaları", "Etiket saatleri yerel saattir (UTC−3), dakika çözünürlüğündedir "
                "ve ÖÖ/ÖS bilgisi içermez (“1:00” = 13:00).",
                "Saat 8’den küçükse 12 eklenmiş; eşleşme Zeek’in UTC zamanlarıyla doğrulanmıştır."],
               ["Eksik Bot etiketleri", "Resmî etiketler Bot trafiğini 12:59’da sonlandırmakta; Zeek "
                "kayıtları C&amp;C trafiğinin 17:00’ye kadar sürdüğünü göstermektedir.",
                "Belgelere dayalı bir kuralla düzeltilmiş etiket sürümü oluşturulmuş; iki sürüm de raporlanmıştır."]],
              [3.0 * cm, 6.6 * cm, 5.9 * cm]),
        p("3.5. Özellik Çıkarımı", H2),
        p("Bağlantılar, bağlantıyı başlatan IP adresine (cihaz) ve başlangıç zamanının düştüğü 30 "
          f"saniyelik pencereye göre gruplanmış ve her cihaz × pencere çifti için Tablo {T('ozellik')}{de(T('ozellik'))}ki "
          "13 özellik hesaplanmıştır. Yalnızca etkinlik bulunan pencereler üretilmiş, IP adresi "
          "yalnızca gruplama için kullanılmış ve modele girdi olarak verilmemiştir. Bayt ve sayı "
          "özellikleri çok çarpık dağıldığından modele verilmeden önce log(1 + x) dönüşümü "
          "uygulanmıştır."),
        tablo("ozellik", "Cihaz × pencere özellikleri.",
              [["No", "Özellik", "Açıklama"],
               ["1", "Bağlantı sayısı", "Pencerede cihazın başlattığı bağlantı sayısı"],
               ["2", "Farklı hedef IP", "Bağlanılan farklı adres sayısı"],
               ["3", "Farklı hedef port", "Bağlanılan farklı port sayısı"],
               ["4", "Gönderilen bayt", "Cihazdan karşı tarafa aktarılan toplam bayt"],
               ["5", "Alınan bayt", "Karşı taraftan cihaza aktarılan toplam bayt"],
               ["6", "Paket sayısı", "İki yöndeki toplam paket sayısı"],
               ["7–9", "Bağlantı süresi", "Ortalama, medyan ve en büyük değer"],
               ["10", "TCP başarısız oranı", "Kurulamayan veya reddedilen TCP bağlantılarının oranı"],
               ["11", "UDP yanıtsız oranı", "Karşı taraftan paket gelmeyen UDP bağlantılarının oranı"],
               ["12–13", "Bağlantılar arası süre", "Ardışık bağlantılar arası sürenin ortalaması ve standart sapması"]],
              [1.4 * cm, 4.0 * cm, 10.1 * cm]),
        p("3.6. Karşılaştırılan Yöntemler", H2),
        p("Her yöntem yalnızca normal pencerelerle eğitilmekte ve her pencereye, büyüdükçe daha "
          "olağan dışı olduğunu gösteren bir puan vermektedir."),
        p("<b>Sabit eşik.</b> Her özellik için eğitim verisindeki 99. yüzdelik değer q<sub>j</sub> "
          "sınır kabul edilir; pencerenin puanı sınırın en çok aşıldığı özelliğin oranıdır "
          f"(Denklem {E('sabit')})."),
        *denklem("sabit", "<i>s</i>(<i>x</i>) = max<sub><i>j</i></sub> ( <i>x</i><sub><i>j</i></sub> / "
                 "<i>q</i><sub><i>j</i></sub> )"),
        p("<b>Ortak Isolation Forest.</b> Bütün cihazların pencereleriyle eğitilen tek bir model "
          "kullanılır. Model 200 ağaç ve ağaç başına 256 örnekle scikit-learn kütüphanesiyle "
          "kurulmuştur (Pedregosa ve diğ., 2011)."),
        p("<b>Cihaz bazlı Isolation Forest.</b> Eğitimde yeterli penceresi bulunan her cihaz için "
          "(CICIDS2017’de en az 200 pencere, "
          f"{ayar['gecmisli_cihaz_sayisi']} cihaz; laboratuvarda en az 60 pencere, 3 cihaz) aynı ayarlarla "
          "ayrı bir model eğitilir; geçmişi yetersiz veya yeni cihazlar ortak modelle puanlanır. "
          "Tek bir eşik uygulanabilmesi için her cihazın puanı, kendi eğitim puanlarının medyanı ve "
          f"99. yüzdeliğiyle ölçeklenir (Denklem {E('olcek')})."),
        *denklem("olcek", "<i>s</i>′(<i>x</i>) = ( <i>s</i>(<i>x</i>) − medyan<sub>c</sub> ) / "
                 "( <i>Q</i><sub>0,99,c</sub> − medyan<sub>c</sub> )"),
        p("3.7. Eşik Belirleme ve Değerlendirme", H2),
        p("Puanlar yöntemler arasında doğrudan karşılaştırılamadığından her yöntemin eşiği "
          "doğrulama verisinde ayrı ayrı belirlenmiştir. Hedef yanlış alarm oranı r ise eşik, "
          f"doğrulama puanlarının (1 − r) yüzdeliğidir (Denklem {E('esik')}); böylece üç yöntem de aynı "
          "yanlış alarm bütçesiyle çalışır. CICIDS2017’de %0,5, %1 ve %2; laboratuvarda %0,5, %1 "
          "ve %2 bütçelerine karşılık gelen %99,5, %99 ve %98 eşikleri kullanılmıştır."),
        *denklem("esik", "τ = <i>Q</i><sub>1 − <i>r</i></sub> ( <i>s</i><sub>doğrulama</sub> )"),
        p("Test sonuçlarına bakılarak hiçbir model veya eşik ayarı değiştirilmemiş; CICIDS2017’de "
          "Isolation Forest yöntemleri beş farklı rastgele tohumla tekrarlanmış ve ortalamaları "
          "raporlanmıştır. Etiketleme için veri setinin etiketli akış dosyalarındaki saldırı "
          "akışlarından (adres çifti, dakika) kümesi çıkarılmış; bir Zeek bağlantısı, adres çifti "
          "aynı dakikada (±1 dakika) bir saldırı akışında geçiyorsa o saldırı türüyle "
          "etiketlenmiş, en az bir saldırı bağlantısı içeren pencere saldırı penceresi sayılmıştır. "
          "Değerlendirmede saat başına yanlış alarm, alarm kesinliği (precision), ROC-AUC, saldırı "
          "türüne göre yakalanan pencere oranı, olay düzeyinde yakalama ve tespit gecikmesi "
          "ölçülmüştür."),
        p("Değerlendirme sırasında resmî etiketlerin Bot trafiğini 12:59’da sonlandırdığı "
          f"görülmüştür (Şekil {S('bot')}). Enfekte olduğu bilinen beş makinenin (192.168.10.5, .8, .9, "
          ".14, .15) C&amp;C sunucusuyla (205.174.165.73) bağlantıları gün boyunca sürerken resmî "
          "etiketler bu trafiği öğleden sonra normal olarak işaretlemektedir. Cihaz bazlı modelin bu "
          "saatlerde verdiği alarmların önemli bir kısmı bu nedenle gerçek Bot trafiğine karşılık "
          "gelmektedir. Bu nedenle bu makineler ile C&amp;C sunucusu arasındaki bütün bağlantıların "
          "Bot sayıldığı düzeltilmiş bir etiket sürümü oluşturulmuş ve iki sürümün sonuçları da "
          "raporlanmıştır."),
        sekil("bot", RAPOR_GORSEL / "bot_saat.png",
              "Enfekte makinelerden C&amp;C sunucusuna giden bağlantı sayısı ve resmî etikete göre normal "
              "sayılan pencerelerdeki alarm oranı (cihaz bazlı IF, %1 bütçe)."),
        p("3.8. Canlı Laboratuvar", H2),
        p("Veri setindeki etiket sorunları ve veri setinin eskiliği nedeniyle, etiketleri bizim "
          "tarafımızdan bağımsız olarak tutulan kontrollü bir ortam kurulmuştur. Laboratuvar, UTM "
          "sanallaştırma yazılımı üzerinde çalışan iki hafif Alpine Linux sanal makinesinden "
          f"oluşmaktadır (Şekil {S('topoloji')}). Makineler yalnızca ana makine ağına (host-only) "
          "bağlıdır ve internete erişemez; Mac gözlemci olarak hem Zeek’i hem de toplayıcıyı "
          "çalıştırır."),
        sekil("topoloji", TOPOLOJI, "Canlı laboratuvarın yapısı."),
        p("3.8.1. Normal Trafik", H3),
        p("lab-istemci üzerinde sürekli çalışan bir betik normal kullanıcı davranışını taklit "
          "eder: 2–20 saniye arayla bir ile üç sayfa ziyareti, ara sıra 16 KB–1 MB dosya indirme, "
          "seyrek ve hızı sınırlı (≤ 2 Mbit/s, 5 sn) yedekleme benzeri iperf3 aktarımı ve yaklaşık "
          "30 saniyede bir ping. lab-sunucu istemciye ara sıra ping ve Mac’e küçük syslog benzeri UDP "
          "mesajları gönderir; Mac ise sunucuya 10–30 saniye arayla sağlık kontrolü isteği yapar. "
          "Mac ile sanal makineler arasındaki SSH (port 22) yönetim trafiği değerlendirme dışında "
          "tutulmuştur."),
        p("3.8.2. Canlı İzleme Hattı", H3),
        p(f"Canlı hattın aşamaları Şekil {S('canli')}{de(S('canli'))} verilmiştir. macOS’ta sanal makineler arası "
          "trafik UTM köprüsünün (bridge100) paket süzgecinden geçmediğinden köprü üyeleri olan "
          "vmenet arayüzleri ayrı ayrı dinlenmiştir. Aynı bağlantı iki arayüzde görülebildiğinden "
          "toplayıcı, aynı beşliye (kaynak ve hedef adres ile port, protokol) sahip ve başlangıç "
          "zamanları 1 saniyeden az farklı kayıtları tek bağlantı saymaktadır. Zeek’in varsayılan "
          "yakalama arabelleği macOS’ta 32 MB’a kadar büyüdüğünden kayıtlar 1–4 dakika gecikmeyle "
          "oluşmuş; arabellek 1 MB ile sınırlandığında (Pcap::bufsize=1) gecikme medyanı 6–21 sn, "
          "95. yüzdeliği en fazla 51 sn olarak ölçülmüştür. Bu nedenle bir pencere, bitişinden 120 "
          "saniye sonra kesinleştirilmekte ve daha geç gelen bağlantılar sayılarak atılmaktadır."),
        sekil("canli", CANLI_AKIS, "Canlı izleme hattı."),
        p("3.8.3. Test Protokolü", H3),
        p("Test oturumu tek bir betikle (öğren → eğit → senaryolu test → değerlendir → kaydet) "
          "yürütülmüş ve kurallar test başlamadan sabitlenmiştir. 90 dakikalık öğrenme döneminde "
          f"hiçbir senaryo çalıştırılmamış; {lab_oturum['argumanlar']['ogrenme_dk']} dakikada 369 eğitim ve 164 "
          "doğrulama penceresi toplanmıştır. Ardından 55 dakikalık testte dört senaryo türü iki "
          "turda, sırası ve aralıkları rastgele (tohum 2026, 270–420 sn arayla) olmak üzere "
          f"çalıştırılmıştır (Tablo {T('senaryo')}). Senaryolar yalnızca lab-istemci’den lab-sunucu’ya "
          "yöneliktir ve süre, hız ve hacim olarak sınırlıdır. Her senaryonun başlangıç ve bitiş "
          "zamanı bağımsız bir olay günlüğüne yazılmış, bu günlük modele hiçbir zaman verilmemiştir."),
        tablo("senaryo", "Laboratuvar senaryoları.",
              [["Senaryo", "Uygulama", "Süre", "Beklenen sapma"],
               ["Tarama", "1–300 arası portlara ~10 port/sn bağlantı denemesi", "~33 sn", "Farklı hedef port, başarısız TCP"],
               ["Ani artış", "Saniyede ~10 web isteği", "30 sn", "Bağlantı sayısı"],
               ["Büyük aktarım", "40 Mbit/s iperf3 yükleme (~150 MB deneme verisi)", "30 sn", "Gönderilen bayt, paket"],
               ["Başarısız bağlantı", "Kapalı porta (9999) ~5 deneme/sn", "40 sn", "TCP başarısız oranı"]],
              [3.0 * cm, 6.5 * cm, 1.7 * cm, 4.3 * cm]),
        p("Bir olay, kaynak cihazın [başlangıç − 30 sn, bitiş + 30 sn] aralığıyla kesişen "
          "pencerelerinden en az birinde alarm varsa yakalanmış sayılmıştır; bu aralıklar dışındaki "
          "her alarm penceresi, hangi cihazda olursa olsun, yanlış alarmdır. Test boyunca "
          "309 pencere puanlanmış, bunların 33’ü senaryo aralıklarına düşmüştür."),
        p("3.9. Ağ Gözlem Uygulaması", H2),
        p("Analiz sonuçları, SwiftUI ile geliştirilen Ağ Gözlem adlı macOS uygulamasıyla "
          "görselleştirilmektedir. Uygulamanın iki veri kaynağı vardır. “CICIDS2017 kaydı” kipinde "
          f"Cuma kaydı hızlandırılmış olarak (1×–300×) yeniden oynatılır (Şekil {S('uyg1')}); “Canlı "
          f"laboratuvar” kipinde ise toplayıcının ürettiği veri dosyası izlenir (Şekil {S('uyg2')}). "
          "Her iki kipte ağ haritası cihazları anormallik düzeylerine göre renklendirir, alarm "
          "listesi zaman, cihaz ve anormallik yüzdeliğini gösterir, seçilen cihazın özellikleri "
          "kendi normal üst sınırıyla karşılaştırılır (ör. “bağlantı sayısı 4,6×”). Canlı kipte ek "
          "olarak eşik kaydırıcısı seçilen eşiğin beklenen yanlış alarm sayısını, durum satırı ise "
          "ölçülen kayıt gecikmesini ve pencere bekleme payını gösterir. Bu göstergeler gözlenen "
          "değişimleri gösterir; modelin kararının kesin nedeni olarak yorumlanmamalıdır."),
        sekil("uyg1", KOK / "docs/film/varliklar/uygulama_bot.png",
              "Ağ Gözlem uygulaması, CICIDS2017 kaydı kipi."),
        sekil("uyg2", LAB / "ekran/00283.png",
              "Ağ Gözlem uygulaması, canlı laboratuvar kipi."),
    ]

    # ===================== 4. BULGULAR =====================
    s += bolum("4. BULGULAR", 4) + [
        p("4.1. CICIDS2017: Düzeltilmiş Etiketler", H2),
        p(f"Düzeltilmiş etiketlerle %1 yanlış alarm bütçesinde elde edilen sonuçlar Tablo {T('cic1')}{de(T('cic1'))}, "
          f"saldırı türüne göre yakalama oranları ve farklı bütçelerdeki Bot yakalama oranı Şekil {S('yak')}{de(S('yak'))} "
          "verilmiştir. Saldırı sütunları ilgili saldırıya ait pencerelerin yüzde kaçında alarm "
          "üretildiğini göstermektedir."),
        sonuc_tablosu("cic1", "Düzeltilmiş etiketlerle sonuçlar (%1 yanlış alarm bütçesi).", duz, 0.01),
        p("Aynı bütçede cihaz bazlı yöntem ile ortak modelin yanlış alarm sayıları benzerdir "
          f"(saatte {v(cb1.yanlis_alarm_saat_basi)} ve {v(oi1.yanlis_alarm_saat_basi)}). Cihaz bazlı yaklaşım Bot "
          f"pencerelerinin {yuzde(cb1.yakalama_Bot)}’unu {v(cb1.alarm_precision, 2)} alarm kesinliğiyle "
          f"yakalamıştır; sabit eşik ise Bot’ta {yuzde(se1.yakalama_Bot)} ile zayıf kalırken DDoS "
          f"pencerelerinin {yuzde(se1.yakalama_DDoS)}’ünü yakalamıştır."),
        sekil("yak", RAPOR_GORSEL / "yakalama.png",
              "Saldırı türüne göre yakalama oranı (solda) ve yanlış alarm bütçesine göre Bot yakalama "
              "oranı (sağda), düzeltilmiş etiketler."),
        p(f"Daha sıkı bir bütçede (%0,5) cihaz bazlı ve ortak model saatte yaklaşık {v(cb05.yanlis_alarm_saat_basi)} ve "
          f"{v(oi05.yanlis_alarm_saat_basi)} yanlış alarm üretirken Bot yakalama oranları sırasıyla "
          f"{yuzde(cb05.yakalama_Bot)} ve {yuzde(oi05.yakalama_Bot)} olmuştur (Tablo {T('cic05')})."),
        sonuc_tablosu("cic05", "Düzeltilmiş etiketlerle sonuçlar (%0,5 yanlış alarm bütçesi).", duz, 0.005),
        p("4.2. CICIDS2017: Resmî Etiketler", H2),
        p("Resmî etiketlerle yapılan değerlendirmede öğleden sonraki Bot trafiği normal "
          "sayıldığından Isolation Forest yöntemlerinin yanlış alarm sayısı belirgin biçimde "
          f"yüksek görünmektedir (Tablo {T('cicr')}). İki etiket sürümü arasındaki fark, değerlendirme "
          "sonucunun etiket kalitesine ne kadar duyarlı olduğunu göstermektedir."),
        sonuc_tablosu("cicr", "Resmî etiketlerle sonuçlar (%1 yanlış alarm bütçesi).", resmi, 0.01),
        p("4.3. Canlı Laboratuvar", H2),
        p(f"Laboratuvar test oturumunun %99 eşiğindeki sonuçları Tablo {T('lab99')}{de(T('lab99'))}, diğer eşikler "
          f"Tablo {T('labdiger')}{de(T('labdiger'))} verilmiştir. Sabit eşik 8 olayın tamamını hiç yanlış alarm üretmeden "
          "yakalamıştır. Isolation Forest yöntemleri %99 eşiğinde yalnızca 2 olayı (birer başarısız "
          "bağlantı ve tarama) yakalamış; cihaz bazlı model saatte "
          f"{v(lab('cihaz_bazli_if', 99.0)['yanlis_alarm_saat_basi'])}, ortak model ise hiç yanlış alarm "
          "üretmiştir."),
        lab_tablosu("lab99", "Canlı laboratuvar sonuçları (eşik %99).", 99.0),
        tablo("labdiger", "Canlı laboratuvar sonuçları (eşik %99,5 ve %98).",
              [["Yöntem", "Eşik", "Yakalanan olay", "Yanlış alarm/saat", "Alarm kesinliği"]] +
              [[YONTEM[y], f"%{v(e) if e != 98.0 else '98'}".replace(",0", ""),
                f"{round(lab(y, e)['olay_yakalama'] * 8)}/8", v(lab(y, e)["yanlis_alarm_saat_basi"]),
                v(lab(y, e)["alarm_precision"], 2)] for e in (99.5, 98.0) for y in SIRA],
              [3.2 * cm, 2.0 * cm, 3.0 * cm, 3.3 * cm, 3.0 * cm]),
        p(f"Test penceresi puanlarının zaman içindeki seyri Şekil {S('labzaman')}{de(S('labzaman'))} görülmektedir. "
          "Sabit eşik puanları her senaryoda %99 çizgisini aşarken, Isolation Forest puanları "
          f"senaryoların çoğunda %90–%98 arasında kalmıştır. Olay bazındaki sonuçlar Tablo {T('olay')}{de(T('olay'))} "
          "verilmiştir."),
        sekil("labzaman", LAB_ZAMAN,
              "Laboratuvar test pencerelerinin doğrulama yüzdeliği (turuncu: senaryo aralığı, kesikli çizgi: "
              "%99 eşiği)."),
        tablo("olay", "Laboratuvar olaylarının yöntemlere göre yakalanması (eşik %99).",
              [["Olay", "Sabit eşik", "Ortak IF", "Cihaz bazlı IF"]] +
              [[k.replace("_", " ").replace("buyuk aktarim", "Büyük aktarım").replace("basarisiz", "Başarısız bağlantı")
                .replace("ani artis", "Ani artış").replace("tarama", "Tarama"),
                *("Evet" if lab(y, 99.0)["olaylar"][k] else "Hayır" for y in SIRA)]
               for k in lab("sabit_esik", 99.0)["olaylar"]],
              [5.0 * cm, 3.4 * cm, 3.4 * cm, 3.7 * cm]),
        p("Isolation Forest yöntemlerinin olayları kaçırma nedeni lab-istemci’nin cihaz bazlı modeli "
          f"üzerinde incelenmiştir (Tablo {T('doyma')}). Normalin 20 katı bağlantı veya 58 katı farklı port "
          "içeren pencereler, öğrenmedeki en uç normal pencereden (ham puan 0,669) bile daha düşük "
          "puan almıştır. Isolation Forest bölme noktalarını eğitimde gördüğü değer aralığından "
          "seçtiği için, aralığın çok dışındaki bir değer en uç normal noktalarla aynı kenar "
          "bölmesine düşmekte ve onlardan daha anormal görünmemektedir (puan doyması). Sabit eşik ise "
          "her özelliğin normal üst sınırına doğrudan baktığından bu durumdan etkilenmemiştir."),
        tablo("doyma", "lab-istemci cihaz modelinde Isolation Forest puan doyması.",
              [["Pencere", "Bağlantı (30 sn)", "Farklı hedef port", "Ham IF puanı", "Doğrulama yüzdeliği"],
               ["Öğrenmedeki en büyük normal değerler", "14", "4", "en yüksek 0,669", "–"],
               ["Ani artış", "302", "2", "0,591", "%90,2"],
               ["Tarama", "231", "231", "0,630", "%97,0"],
               ["Başarısız bağlantı", "137", "3", "0,587", "%90,2"],
               ["Büyük aktarım (150 MB)", "6", "3", "0,597", "%94,5"]],
              [5.0 * cm, 2.6 * cm, 2.6 * cm, 2.6 * cm, 2.7 * cm])]

    # ===================== 5. TARTIŞMA VE SONUÇ =====================
    s += bolum("5. TARTIŞMA VE SONUÇ", 5) + [
        p("5.1. Tartışma", H2),
        p("Hipotezin “benzer tespit oranında daha az yanlış alarm” biçimi iki deneyde de "
          "desteklenmemiştir. CICIDS2017’de aynı bütçede cihaz bazlı model ile ortak modelin yanlış "
          "alarm sayıları benzerdir; laboratuvarda ise cihaz bazlı model ortak modelden daha çok "
          "yanlış alarm üretmiştir. Buna karşın aynı yanlış alarm bütçesinde cihaz bazlı yaklaşım, "
          "geçmişi bilinen cihazlardaki uzun süreli ve düşük yoğunluklu davranış değişikliğini (Bot "
          "C&amp;C trafiği) en iyi yakalayan ve alarm kesinliği en yüksek yöntem olmuştur."),
        p("Cihaz bazlı yaklaşımın zayıf kaldığı ilk durum saldırganın geçmişi olmayan bir adres "
          "olmasıdır: DDoS ve PortScan saldırılarının kaynağı 172.16.0.1, Pazartesi günü yalnızca "
          "bir pencerede görüldüğünden bu adres için cihaz modeli oluşturulamamıştır. Bu, cihaz "
          "başına modellemenin doğal bir sınırıdır; N-BaIoT gibi çalışmalarda da her cihaz için önce "
          "zararsız trafikle model eğitilmesi gerekir (Meidan ve diğ., 2018). İkinci durum, "
          "laboratuvarda görülen ölçek dışı sapmalardır: tek bir özellikte normalin onlarca katı "
          "olan sapmalarda Isolation Forest puanı doymakta, basit sabit eşik ise üstün gelmektedir. "
          "Bu bulgu, CICIDS2017’deki hacimsel DDoS saldırısında sabit eşiğin %100 yakalama "
          "sağlamasıyla da tutarlıdır."),
        p("Resmî ve düzeltilmiş etiketlerle elde edilen sonuçlar arasındaki büyük fark, etiket "
          "kalitesinin karşılaştırmanın sonucunu belirleyebileceğini göstermektedir; CICIDS2017 "
          "için benzer bir sonuca Engelen ve diğ. (2021) de ulaşmıştır. Laboratuvarda etiketlerin "
          "trafik üreten betiklerin tuttuğu bağımsız bir günlükten alınması bu sorunu ortadan "
          "kaldırmıştır. Ayrıca canlı izlemede Zeek’in yakalama arabelleği gibi uygulama "
          "ayrıntılarının tespit gecikmesini dakikalar düzeyinde etkileyebildiği görülmüştür."),
        p("5.2. Sınırlılıklar", H2),
        *maddeler([
            "CICIDS2017’de tek bir eğitim ve tek bir test günü kullanılmıştır; Cuma kaydında yalnızca "
            "9 olay bulunduğundan olay düzeyindeki metrikler kabadır.",
            "Laboratuvar sonuçları tek bir oturuma, üç cihaza ve 8 olaya dayanmaktadır; sentetik "
            "kullanıcı davranışı gerçek ağların çeşitliliğini temsil etmez.",
            "Tekrarlar yalnızca modelin rastgeleliğini ölçmekte olup oturumlar arası değişkenliğin "
            "yerini tutmaz; güven aralıkları hesaplanmamıştır.",
            "Bot etiket düzeltmesi bu çalışmada tanımlanan bir kurala dayanmakta ve veri setinin "
            "yazarlarınca doğrulanmamıştır.",
            "Etiket eşlemesi adres çifti ve dakika düzeyinde yapılmaktadır; CICFlowMeter ve Zeek akış "
            "tanımları birebir örtüşmemektedir."]),
        p("5.3. Sonuç", H2),
        p("Bu tezde kayıtlı ve canlı trafik üzerinde uçtan uca çalışan, cihaz ve zaman penceresi "
          "bazında anormallik puanı üreten ve sonuçları açıklanabilir göstergelerle sunan bir "
          "prototip geliştirilmiştir. Üç yaklaşımın aynı yanlış alarm bütçesinde karşılaştırılması, "
          "tek bir yöntemin her durumda üstün olmadığını göstermiştir: cihaz bazlı Isolation Forest "
          "geçmişi bilinen cihazlardaki ince davranış değişikliklerinde, sabit eşik ise hacimsel ve "
          "ölçek dışı sapmalarda daha başarılıdır. Araştırma sorusunun bu nedenle “hangi yöntem "
          "hangi tür sapmada üstündür?” biçiminde ele alınması daha doğru görünmektedir."),
        p("5.4. Öneriler", H2),
        *maddeler([
            "Sabit eşik ile cihaz bazlı modeli birleştiren hibrit bir yaklaşımın (ör. herhangi birinin "
            "alarmı veya puanların birleştirilmesi) aynı bütçede değerlendirilmesi,",
            "Isolation Forest’ın puan doymasını gidermek için eğitim aralığı dışına çıkan özelliklerin "
            "ayrıca işaretlenmesi,",
            "Geçmişi olmayan cihazlar için ayrı bir eşik veya ortak modele ağırlık veren bir “yeni cihaz” "
            "politikası,",
            "CICIDS2017’nin diğer günleri ve çok sayıda laboratuvar oturumuyla güven aralıklarının "
            "hesaplanması,",
            "Laboratuvara daha çeşitli cihaz ve kullanıcı davranışları eklenerek normal trafiğin "
            "zenginleştirilmesi."])]

    # ===================== KAYNAKLAR =====================
    s += bolum("KAYNAKLAR") + [p(k, KAY) for k in [
        "Chandola, V., Banerjee, A. and Kumar, V., 2009, Anomaly detection: A survey, <i>ACM Computing "
        "Surveys</i>, 41 (3), 1-58.",
        "Engelen, G., Rimmer, V. and Joosen, W., 2021, Troubleshooting an intrusion detection dataset: "
        "The CICIDS2017 case study, <i>IEEE Security and Privacy Workshops (SPW)</i>, 7-12.",
        "Lakhina, A., Crovella, M. and Diot, C., 2004, Diagnosing network-wide traffic anomalies, "
        "<i>ACM SIGCOMM Computer Communication Review</i>, 34 (4), 219-230.",
        "Liu, F.T., Ting, K.M. and Zhou, Z.-H., 2008, Isolation forest, <i>Eighth IEEE International "
        "Conference on Data Mining (ICDM)</i>, 413-422.",
        "Liu, F.T., Ting, K.M. and Zhou, Z.-H., 2012, Isolation-based anomaly detection, <i>ACM "
        "Transactions on Knowledge Discovery from Data</i>, 6 (1), 1-39.",
        "Meidan, Y., Bohadana, M., Mathov, Y., Mirsky, Y., Shabtai, A., Breitenbacher, D. and Elovici, "
        "Y., 2018, N-BaIoT: Network-based detection of IoT botnet attacks using deep autoencoders, "
        "<i>IEEE Pervasive Computing</i>, 17 (3), 12-22.",
        "Mirsky, Y., Doitshman, T., Elovici, Y. and Shabtai, A., 2018, Kitsune: An ensemble of "
        "autoencoders for online network intrusion detection, <i>Network and Distributed System "
        "Security Symposium (NDSS)</i>, San Diego.",
        "Moustafa, N. and Slay, J., 2015, UNSW-NB15: A comprehensive data set for network intrusion "
        "detection systems, <i>Military Communications and Information Systems Conference (MilCIS)</i>, "
        "Canberra, 1-6.",
        "Paxson, V., 1999, Bro: A system for detecting network intruders in real-time, <i>Computer "
        "Networks</i>, 31 (23-24), 2435-2463.",
        "Pedregosa, F. ve diğ., 2011, Scikit-learn: Machine learning in Python, <i>Journal of Machine "
        "Learning Research</i>, 12, 2825-2830.",
        "Sharafaldin, I., Lashkari, A.H. and Ghorbani, A.A., 2018, Toward generating a new intrusion "
        "detection dataset and intrusion traffic characterization, <i>4th International Conference on "
        "Information Systems Security and Privacy (ICISSP)</i>, 108-116.",
        "Sommer, R. and Paxson, V., 2010, Outside the closed world: On using machine learning for "
        "network intrusion detection, <i>IEEE Symposium on Security and Privacy</i>, 305-316.",
        "Zeek Project, 2025, conn.log reference, https://docs.zeek.org/en/master/reference/logs/conn.html, "
        "[Ziyaret tarihi: 20 Aralık 2026]."]]

    # ===================== EKLER =====================
    s += bolum("EKLER", "Ek") + [
        p("Ek 1. Yeniden Çalıştırma Bilgileri", H2),
        p(f"Bütün kod ve ayarlar Git deposunda tutulmaktadır. Çalışma ortamı: Python {ayar['python']}, "
          f"scikit-learn {ayar['sklearn']}, pandas {ayar['pandas']}, Zeek 9.0, macOS 15.7 (arm64), UTM ve "
          "Alpine Linux. Deneyler aşağıdaki komutlarla yeniden üretilebilir:"),
        p(".venv/bin/python src/zeek_isle.py &lt;pcap&gt; &lt;cikti_dizini&gt;<br/>"
          ".venv/bin/python src/deney_cicids.py --etiket duzeltilmis<br/>"
          "./lab/kur_lab.sh &amp;&amp; ./lab/kur_lab.sh izole<br/>"
          "sudo ./lab/izle.sh<br/>"
          ".venv/bin/python lab/test_oturumu.py --ogrenme-dk 90 --tur 2 --tohum 2026", KOD),
        p("Laboratuvar oturumunun ham verileri (her arayüz için conn.log ve paket kaydı, olay günlüğü, "
          "öğrenme verisi, model ve puanlanmış pencereler) experiments/lab_20261216_161845 klasöründe "
          "saklanmaktadır."),
        p("Ek 2. Deney Sonuçları Ekranı", H2),
        sekil("ek_deney", KOK / "docs/film/varliklar/uygulama_deney.png",
              "Ağ Gözlem uygulamasının deney sonuçları ekranı.")]

    # ===================== ÖZGEÇMİŞ =====================
    s += bolum("ÖZGEÇMİŞ") + [
        p("<b>Kişisel Bilgiler</b>", N),
        Table([[Paragraph("Adı Soyadı", N_TEK), Paragraph(": " + AD_SOYAD, N_TEK)],
               [Paragraph("Doğum Yeri", N_TEK), Paragraph(": ", N_TEK)],
               [Paragraph("Doğum Tarihi", N_TEK), Paragraph(": ", N_TEK)]],
              colWidths=[4 * cm, GEN - 4 * cm], hAlign="LEFT"),
        p("<b>Eğitim Bilgileri</b>", N),
        Table([[Paragraph("Lisans", N_TEK), Paragraph(": Kırşehir Ahi Evran Üniversitesi", N_TEK)],
               [Paragraph("Fakülte / Bölüm", N_TEK), Paragraph(f": {FAKULTE} / {BOLUM}", N_TEK)],
               [Paragraph("Mezuniyet Yılı", N_TEK), Paragraph(": ", N_TEK)]],
              colWidths=[4 * cm, GEN - 4 * cm], hAlign="LEFT")]
    return s


def derle(toplam):
    ref = [None]
    doc = TezBelgesi(str(CIKTI), pagesize=A4, leftMargin=SOL, rightMargin=SAG, topMargin=UST,
                     bottomMargin=ALT, title=BASLIK.title(), author="Melih Şenel",
                     subject=TEZ_TURU.title())
    ref[0] = doc
    doc.multiBuild(hikaye(toplam, ref), onFirstPage=sayfa, onLaterPages=sayfa)
    return doc


ilk = derle(0)
toplam = ilk.page - 1          # Romen + Arabik numaralı sayfaların toplamı (dış kapak hariç)
derle(toplam)
print(CIKTI, toplam, "sayfa")
