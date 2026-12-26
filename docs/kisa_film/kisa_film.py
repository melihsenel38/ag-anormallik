"""1 dakikalık proje tanıtım animasyonu: docs/kisa_film/kisa_film.mp4

    .venv/bin/python docs/kisa_film/kisa_film.py                 # bütün film
    .venv/bin/python docs/kisa_film/kisa_film.py --kare 3 12 25   # seçili saniyelerden PNG önizleme

Bölümler: 1) Temel fikir  2) Ne yaptım?  3) İlk bulgular  4) Proje nasıl ilerleyecek?
Sayılar docs/ilk_deney_notlari.md (düzeltilmiş etiketler, %1 bütçe) ile aynıdır.
"""
import argparse
import logging
import math
import subprocess
import wave
from multiprocessing import Pool
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
logging.getLogger("matplotlib.font_manager").setLevel(logging.ERROR)
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.patches import Circle, FancyBboxPatch, Polygon, Rectangle  # noqa: E402

KLASOR = Path(__file__).resolve().parent
CIKTI = KLASOR / "kisa_film.mp4"
G, Y, FPS = 1920, 1080, 30
W, H = 16.0, 9.0  # çizim koordinatları

plt.rcParams["font.family"] = ["Avenir Next", "Helvetica Neue", "DejaVu Sans"]

ARKA = "#0b1220"
YUZEY = "#141f33"
CIZGI = "#2a3a57"
METIN = "#e6edf7"
SOLUK = "#8fa1bd"
CAMGOBEGI = "#38bdf8"
KIRMIZI = "#f87171"
YESIL = "#4ade80"
SARI = "#fbbf24"
GRI = "#a3b1c6"
MAVI = "#60a5fa"
YONTEM_RENK = {"Sabit eşik": GRI, "Ortak IF": MAVI, "Cihaz bazlı IF": KIRMIZI}

# (başlangıç, süre)
SAHNELER = [("acilis", 6.0), ("temel", 13.0), ("yapilan", 16.0),
            ("bulgular", 12.0), ("yol", 10.0), ("kapanis", 5.5)]
TOPLAM = sum(d for _, d in SAHNELER)


# ------------------------------------------------------------ yardımcılar
def ara(t, a, b):
    return float(np.clip((t - a) / (b - a), 0.0, 1.0))


def yumusak(x):
    x = float(np.clip(x, 0, 1))
    return x * x * (3 - 2 * x)


def belir(t, a, sure=0.6):
    return yumusak(ara(t, a, a + sure))


def kutu(ax, x, y, w, h, renk=YUZEY, kenar=CIZGI, alfa=1.0, lw=1.6, r=0.18, z=2):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0,rounding_size={r}",
                                fc=renk, ec=kenar, lw=lw, alpha=alfa, zorder=z))


def yazi(ax, x, y, s, boyut=20, renk=METIN, alfa=1.0, agirlik="regular", ha="center", va="center", z=5, **k):
    if alfa <= 0.001:
        return
    ax.text(x, y, s, fontsize=boyut, color=renk, alpha=alfa, fontweight=agirlik, ha=ha, va=va,
            zorder=z, linespacing=1.25, **k)


def bolum_basligi(ax, u, no, baslik):
    a = belir(u, 0.0, 0.5)
    yazi(ax, 0.75, 8.35, f"{no}", 17, CAMGOBEGI, a, "bold", ha="left")
    yazi(ax, 1.15, 8.35, baslik, 24, METIN, a, "demibold", ha="left")
    ax.plot([0.75, 0.75 + 3.2 * a], [7.95, 7.95], color=CAMGOBEGI, lw=2.5, alpha=a, zorder=4)


def altyazi(ax, u, parcalar):
    """parcalar: [(bas, son, metin)] sahne zamanına göre."""
    for b, s, m in parcalar:
        a = min(belir(u, b, 0.35), 1 - belir(u, s - 0.35, 0.35))
        if a > 0:
            kutu(ax, 1.0, 0.32, 14.0, 0.95, renk="#060b14", kenar="#060b14", alfa=0.78 * a, z=8)
            yazi(ax, 8.0, 0.80, m, 21, METIN, a, z=9)


def ok(ax, x1, x2, y, alfa, renk=SOLUK):
    if alfa <= 0:
        return
    ax.annotate("", (x2, y), (x1, y), zorder=3,
                arrowprops=dict(arrowstyle="-|>,head_length=0.5,head_width=0.25", color=renk,
                                lw=2, alpha=alfa))


# ------------------------------------------------------------ simgeler
def sunucu(ax, x, y, renk, a):
    for i in range(3):
        kutu(ax, x - 0.42, y + i * 0.22, 0.84, 0.18, renk=YUZEY, kenar=renk, alfa=a, lw=1.8, r=0.04, z=4)
        ax.add_patch(Circle((x + 0.28, y + i * 0.22 + 0.09), 0.035, color=renk, alpha=a, zorder=5))


def dizustu(ax, x, y, renk, a):
    kutu(ax, x - 0.38, y + 0.16, 0.76, 0.48, renk=YUZEY, kenar=renk, alfa=a, lw=1.8, r=0.05, z=4)
    ax.add_patch(Polygon([[x - 0.52, y], [x + 0.52, y], [x + 0.42, y + 0.12], [x - 0.42, y + 0.12]],
                         closed=True, fc=renk, alpha=a, zorder=4))


def telefon(ax, x, y, renk, a):
    kutu(ax, x - 0.2, y, 0.4, 0.66, renk=YUZEY, kenar=renk, alfa=a, lw=1.8, r=0.07, z=4)
    ax.add_patch(Circle((x, y + 0.08), 0.03, color=renk, alpha=a, zorder=5))


# ------------------------------------------------------------ arka plan ağı
_rng = np.random.default_rng(7)
DUGUMLER = np.column_stack([_rng.uniform(0.5, 15.5, 26), _rng.uniform(0.8, 8.4, 26)])
KENARLAR = [(i, j) for i in range(26) for j in range(i + 1, 26)
            if np.hypot(*(DUGUMLER[i] - DUGUMLER[j])) < 3.3]


def arka_ag(ax, t, guc=1.0):
    for k, (i, j) in enumerate(KENARLAR):
        a = 0.10 * guc
        (x1, y1), (x2, y2) = DUGUMLER[i], DUGUMLER[j]
        ax.plot([x1, x2], [y1, y2], color=CAMGOBEGI, lw=0.8, alpha=a, zorder=1)
        f = (t * 0.35 + k * 0.37) % 1.0
        ax.add_patch(Circle((x1 + (x2 - x1) * f, y1 + (y2 - y1) * f), 0.03,
                            color=CAMGOBEGI, alpha=0.35 * guc, zorder=1))
    for x, y in DUGUMLER:
        ax.add_patch(Circle((x, y), 0.07, color=CAMGOBEGI, alpha=0.30 * guc, zorder=1))


# ------------------------------------------------------------ sahneler
def s_acilis(ax, u, D, t):
    arka_ag(ax, t, belir(u, 0, 1.2))
    a = belir(u, 0.6, 0.9)
    kutu(ax, 2.2, 3.35, 11.6, 2.75, renk=ARKA, kenar=ARKA, alfa=0.75 * a, z=3)
    yazi(ax, 8, 5.25, "Ağ Trafiğinde Anormallik Tespiti", 50, METIN, a, "bold")
    yazi(ax, 8, 4.25, "Cihaz davranışına dayalı bir yaklaşım", 27, CAMGOBEGI, belir(u, 1.3, 0.8))
    yazi(ax, 8, 2.6, "Projem 1 dakikada", 20, SOLUK, belir(u, 2.2, 0.8))


def s_temel(ax, u, D, t):
    bolum_basligi(ax, u, 1, "Temel fikir")
    cihazlar = [("Sunucu", 4.0, sunucu, 3.0, 0.25, 3.6), ("Dizüstü", 8.0, dizustu, 1.1, 0.15, 1.55),
                ("Telefon", 12.0, telefon, 0.7, 0.1, 1.05)]
    taban = 3.1
    tek_esik = 2.2
    faz_b = belir(u, 4.2, 0.7) * (1 - belir(u, 8.3, 0.7))
    faz_c = belir(u, 8.6, 0.8)
    for k, (ad, x, simge, h0, sal, kendi) in enumerate(cihazlar):
        a = belir(u, 0.3 + 0.35 * k, 0.6)
        h = h0 * belir(u, 0.5 + 0.35 * k, 1.2) + sal * math.sin(2.3 * t + k * 1.7) * belir(u, 1.5, 1)
        alarm = faz_b > 0.5 and h > tek_esik
        renk = KIRMIZI if alarm else (YESIL if faz_c > 0.5 else CAMGOBEGI)
        # kendi normal bandı
        if faz_c > 0:
            ax.add_patch(Rectangle((x - 0.95, taban), 1.9, kendi, fc=YESIL, alpha=0.10 * faz_c, zorder=2))
            ax.plot([x - 0.95, x + 0.95], [taban + kendi] * 2, color=YESIL, lw=2.2, ls=(0, (5, 3)),
                    alpha=faz_c, zorder=3)
            yazi(ax, x + 1.05, taban + kendi, "kendi normali", 14, YESIL, faz_c, ha="left")
        ax.add_patch(Rectangle((x - 0.55, taban), 1.1, max(h, 0.01), fc=renk, alpha=0.85 * a, zorder=3))
        simge(ax, x, 2.2, renk, a)
        yazi(ax, x, 1.98, ad, 16, SOLUK, a, va="top")
        if alarm:
            p = 0.5 + 0.5 * math.sin(10 * t)
            yazi(ax, x, taban + h + 0.45, "Yanlış alarm!", 19, KIRMIZI, faz_b * (0.6 + 0.4 * p), "bold")
    if faz_b > 0:
        ax.plot([2.2, 13.8], [taban + tek_esik] * 2, color=KIRMIZI, lw=2.4, ls=(0, (6, 4)), alpha=faz_b, zorder=4)
        yazi(ax, 13.9, taban + tek_esik, "herkese\ntek eşik", 13, KIRMIZI, faz_b, ha="left")
    yazi(ax, 8, 7.35, "Soru: Her cihaza kendi “normal”ini öğretmek, yanlış alarmları azaltır mı?",
         21, SARI, belir(u, 10.0, 0.7), "demibold")
    altyazi(ax, u, [(0.2, 4.3, "Ağdaki her cihazın kendine özgü bir trafik alışkanlığı vardır."),
                    (4.3, 8.5, "Herkese tek bir eşik uygulanırsa, yoğun ama masum sunucu alarm verir."),
                    (8.5, D, "Benim fikrim: her cihaz için ayrı bir “normal” profili öğrenmek.")])


HAT = [("PCAP", "ham paketler"), ("Zeek", "bağlantı kaydı"), ("Özellikler", "30 sn × 13"),
       ("3 yöntem", "anormallik puanı"), ("Eşik", "%1 alarm bütçesi"), ("Alarm", "+ Ağ Gözlem paneli")]


def s_yapilan(ax, u, D, t):
    bolum_basligi(ax, u, 2, "Ne yaptım?")
    bw, bh, y0 = 2.15, 1.45, 5.0
    xs = [1.5 + i * 2.6 for i in range(6)]
    for i, (ust, alt) in enumerate(HAT):
        a = belir(u, 0.4 + i * 0.85, 0.5)
        sicrama = 1 + 0.08 * math.sin(math.pi * ara(u, 0.4 + i * 0.85, 0.9 + i * 0.85))
        w, h = bw * sicrama, bh * sicrama
        kenar = CAMGOBEGI if i < 5 else KIRMIZI
        kutu(ax, xs[i] - w / 2, y0 - h / 2 + 0.3, w, h, kenar=kenar, alfa=a, lw=2)
        yazi(ax, xs[i], y0 + 0.55, ust, 21, METIN, a, "bold")
        yazi(ax, xs[i], y0 + 0.02, alt, 14, SOLUK, a)
        if i:
            ok(ax, xs[i - 1] + bw / 2 + 0.05, xs[i] - bw / 2 - 0.05, y0 + 0.3, a)
    # akan veri noktaları
    if u > 5.4:
        for k in range(14):
            f = ((t * 0.18 + k / 14) % 1.0)
            x = xs[0] + (xs[-1] - xs[0]) * f
            ax.add_patch(Circle((x, y0 - 0.65), 0.06, color=CAMGOBEGI,
                                alpha=0.8 * belir(u, 5.4, 0.6), zorder=3))
    # veri kartları
    a1, a2 = belir(u, 10.6, 0.5), belir(u, 11.2, 0.5)
    kutu(ax, 0.9, 2.65, 6.6, 0.85, kenar=YESIL, alfa=a1)
    yazi(ax, 1.2, 3.07, "Eğitim", 17, YESIL, a1, "bold", ha="left")
    yazi(ax, 2.55, 3.07, "Pazartesi · yalnızca normal trafik", 17, METIN, a1, ha="left")
    kutu(ax, 0.9, 1.6, 6.6, 0.85, kenar=KIRMIZI, alfa=a2)
    yazi(ax, 1.2, 2.02, "Test", 17, KIRMIZI, a2, "bold", ha="left")
    yazi(ax, 2.55, 2.02, "Cuma · Bot, port taraması, DDoS", 17, METIN, a2, ha="left")
    yazi(ax, 1.0, 3.85, "CICIDS2017 veri seti", 15, SOLUK, a1, "demibold", ha="left")
    # yöntemler
    for k, (ad, aciklama) in enumerate([("Sabit eşik", "her özellik için üst sınır"),
                                         ("Ortak IF", "tüm cihazlara tek Isolation Forest"),
                                         ("Cihaz bazlı IF", "her cihaza kendi modeli")]):
        a = belir(u, 12.0 + 0.5 * k, 0.5)
        yy = 3.07 - k * 0.6
        ax.add_patch(Circle((8.85, yy), 0.13, color=YONTEM_RENK[ad], alpha=a, zorder=4))
        yazi(ax, 9.2, yy, ad, 17, METIN, a, "bold", ha="left")
        yazi(ax, 11.6, yy, aciklama, 15, SOLUK, a, ha="left")
    yazi(ax, 8.7, 3.85, "Karşılaştırılan yöntemler", 15, SOLUK, belir(u, 12.0, 0.5), "demibold", ha="left")
    altyazi(ax, u, [(0.2, 5.4, "Ham paketleri Zeek ile “kim, kime, ne kadar” bağlantı kayıtlarına çevirdim."),
                    (5.4, 10.4, "Her cihazın trafiğini 30 saniyelik pencerelere bölüp 13 özellik hesapladım."),
                    (10.4, D, "Pazartesi ile eğitilen üç yöntemi, hiç görmedikleri Cuma gününde test ettim.")])


def s_bulgular(ax, u, D, t):
    bolum_basligi(ax, u, 3, "İlk bulgular")
    yazi(ax, 15.3, 8.35, "ön sonuç · tek test günü · %1 yanlış alarm bütçesi", 14, SOLUK,
         belir(u, 0.3), ha="right")
    gruplar = [("Bot yakalama", [1, 21, 29]), ("DDoS yakalama", [100, 44, 15])]
    x0, y0, yuk = 1.3, 1.85, 4.9
    ga = belir(u, 0.2, 0.5)
    ax.plot([x0, 8.7], [y0, y0], color=CIZGI, lw=1.5, alpha=ga, zorder=2)
    for yuzde in (50, 100):
        yy = y0 + yuk * yuzde / 100
        ax.plot([x0, 8.7], [yy, yy], color=CIZGI, lw=0.8, ls=":", alpha=ga, zorder=1)
        yazi(ax, x0 - 0.12, yy, f"%{yuzde}", 12, SOLUK, ga, ha="right")
    adlar = list(YONTEM_RENK)
    for gi, (gad, degerler) in enumerate(gruplar):
        gx = 2.0 + gi * 3.6
        yazi(ax, gx + 1.25, y0 - 0.32, gad, 16, METIN, ga, "demibold")
        for k, v in enumerate(degerler):
            b = yumusak(ara(u, 0.6 + gi * 0.4 + k * 0.15, 2.6 + gi * 0.4 + k * 0.15))
            vurgu = (gi == 0 and k == 2 and 4.0 < u < 8.0) or (gi == 1 and k == 0 and 4.0 < u < 8.0)
            soluk = 4.0 < u < 8.0 and not vurgu
            x = gx + k * 0.85
            h = max(yuk * v / 100 * b, 0.02)
            ax.add_patch(Rectangle((x, y0), 0.7, h, fc=YONTEM_RENK[adlar[k]],
                                   alpha=(0.35 if soluk else 0.95) * ga, zorder=3))
            yazi(ax, x + 0.35, y0 + h + 0.22, f"%{round(v * b)}", 14, METIN, ga * b * (0.5 if soluk else 1), "bold")
    for k, ad in enumerate(adlar):
        lx = 1.4 + k * 2.5
        ax.add_patch(Rectangle((lx, 7.2), 0.28, 0.28, fc=YONTEM_RENK[ad], alpha=ga, zorder=3))
        yazi(ax, lx + 0.4, 7.34, ad, 14, SOLUK, ga, ha="left")
    kartlar = [(3.8, KIRMIZI, "Bilinen cihaz değişirse (Bot)", "→ cihaz bazlı model en iyisi"),
               (5.0, GRI, "Yeni adresten yoğun saldırı (DDoS)", "→ basit sabit eşik en iyisi"),
               (7.6, SARI, "Yan bulgu: resmî Bot etiketleri eksik", "→ düzeltilmiş etiket sürümü")]
    for k, (bas, renk, s1, s2) in enumerate(kartlar):
        a = belir(u, bas, 0.5)
        yy = 5.55 - k * 1.55
        kutu(ax, 9.6, yy, 5.8, 1.25, kenar=renk, alfa=a, lw=2)
        ax.add_patch(Rectangle((9.6, yy + 0.15), 0.09, 0.95, fc=renk, alpha=a, zorder=4))
        yazi(ax, 9.95, yy + 0.84, s1, 16, METIN, a, "demibold", ha="left")
        yazi(ax, 9.95, yy + 0.38, s2, 16, renk, a, ha="left")
    altyazi(ax, u, [(0.2, 3.9, "Aynı yanlış alarm bütçesinde yöntemler farklı saldırılarda öne çıktı."),
                    (3.9, 8.0, "Cihaz bazlı model Bot'u, sabit eşik ise DDoS'u daha iyi yakaladı."),
                    (8.0, D, "Hipotez bu haliyle desteklenmedi: yöntemler birbirini tamamlıyor.")])


YOL = [("İlk deney", "rapor + Ağ Gözlem\nuygulaması", True),
       ("Ek test günleri", "Salı–Perşembe ile\ngüven aralığı", False),
       ("Yeni cihaz kuralı", "geçmişi olmayan\ncihazlar için eşik", False),
       ("Hibrit model", "sabit eşik +\ncihaz bazlı model", False),
       ("Sanal laboratuvar", "UTM'de temiz\netiketli deneyler", False)]


def s_yol(ax, u, D, t):
    bolum_basligi(ax, u, 4, "Proje nasıl ilerleyecek?")
    yy = 4.9
    xs = [1.8 + i * 3.1 for i in range(5)]
    sx = (xs[0] + xs[1]) / 2
    ilerleme = yumusak(ara(u, 0.4, 7.0))
    ax.plot([xs[0], xs[0] + (xs[-1] - xs[0]) * ilerleme], [yy, yy], color=SOLUK, lw=3, ls=(0, (2, 2.5)),
            alpha=0.7, zorder=2)
    ax.plot([xs[0], xs[0] + (sx - xs[0]) * yumusak(ara(u, 0.4, 1.4))], [yy, yy], color=YESIL, lw=4,
            alpha=0.95, zorder=3, solid_capstyle="round")
    for i, (ad, aciklama, bitti) in enumerate(YOL):
        a = belir(u, 0.4 + i * 1.4, 0.5)
        renk = YESIL if bitti else CAMGOBEGI
        ax.add_patch(Circle((xs[i], yy), 0.38, fc=ARKA, ec=renk, lw=3, alpha=a, zorder=4))
        yazi(ax, xs[i], yy, "✓" if bitti else str(i), 20 if bitti else 18, renk, a, "bold",
             fontfamily="DejaVu Sans" if bitti else None)
        yazi(ax, xs[i], yy + 0.9, ad, 18, METIN, a, "bold")
        yazi(ax, xs[i], yy - 1.15, aciklama, 15, SOLUK, a)
    # "şu an" işareti
    a = belir(u, 1.3, 0.5)
    bob = 0.08 * math.sin(4 * t)
    kutu(ax, sx - 0.65, 6.55 + bob, 1.3, 0.55, renk=SARI, kenar=SARI, alfa=a, r=0.25)
    yazi(ax, sx, 6.82 + bob, "şu an", 15, ARKA, a, "bold")
    ax.add_patch(Polygon([[sx - 0.15, 6.56 + bob], [sx + 0.15, 6.56 + bob], [sx, 6.3 + bob]],
                         fc=SARI, alpha=a, zorder=4))
    yazi(ax, 8, 2.15, "Amaç: hangi yöntemin hangi durumda işe yaradığını güvenilir biçimde göstermek",
         17, SARI, belir(u, 7.2, 0.6), "demibold")
    altyazi(ax, u, [(0.2, 4.4, "İlk deney tamamlandı; sırada sonuçların ne kadar sağlam olduğunu ölçmek var."),
                    (4.4, D, "Sonra yeni cihazlar için kural, hibrit model ve kendi sanal laboratuvarım.")])


def s_kapanis(ax, u, D, t):
    arka_ag(ax, t, 0.4 * belir(u, 0, 1))
    adimlar = ["paket", "bağlantı", "cihaz davranışı", "alarm"]
    xs = [3.0, 6.0, 9.7, 13.0]
    for i, s in enumerate(adimlar):
        a = belir(u, 0.2 + i * 0.35, 0.4)
        yazi(ax, xs[i], 6.3, s, 22, CAMGOBEGI if i < 3 else KIRMIZI, a, "demibold")
        if i:
            ok(ax, xs[i - 1] + (0.75 if i != 3 else 1.35), xs[i] - (1.4 if i == 2 else 0.6), 6.3, a)
    a = belir(u, 1.8, 0.7)
    kutu(ax, 2.5, 2.6, 11.0, 2.6, renk=ARKA, kenar=ARKA, alfa=0.75 * a, z=3)
    yazi(ax, 8, 4.5, "Ağ Trafiğinde Cihaz Bazlı Anormallik Tespiti", 34, METIN, a, "bold")
    yazi(ax, 8, 3.6, "Melih Şenel · Kırşehir Ahi Evran Üniversitesi", 20, SOLUK, a)
    yazi(ax, 8, 3.0, "İzlediğiniz için teşekkürler", 17, CAMGOBEGI, belir(u, 2.4, 0.7))


CIZICILER = {"acilis": s_acilis, "temel": s_temel, "yapilan": s_yapilan,
             "bulgular": s_bulgular, "yol": s_yol, "kapanis": s_kapanis}


# ------------------------------------------------------------ kare üretimi
_fig = _ax = None


def kare(t):
    global _fig, _ax
    if _fig is None:
        _fig = plt.figure(figsize=(G / 100, Y / 100), dpi=100)
        _ax = _fig.add_axes([0, 0, 1, 1])
    ax = _ax
    ax.clear()
    ax.set_xlim(0, W)
    ax.set_ylim(0, H)
    ax.axis("off")
    _fig.set_facecolor(ARKA)
    ax.set_facecolor(ARKA)
    bas = 0.0
    for ad, D in SAHNELER:
        if t < bas + D or ad == SAHNELER[-1][0]:
            u = t - bas
            CIZICILER[ad](ax, u, D, t)
            # sahne geçişi: kararma
            k = max(1 - ara(u, 0, 0.4), ara(u, D - 0.4, D) if ad != "kapanis" else ara(u, D - 1.2, D))
            if k > 0:
                ax.add_patch(Rectangle((0, 0), W, H, fc=ARKA, alpha=k, zorder=20))
            break
        bas += D
    # ilerleme çubuğu
    ax.add_patch(Rectangle((0, 0), W * t / TOPLAM, 0.06, fc=CAMGOBEGI, alpha=0.7, zorder=21))
    _fig.canvas.draw()
    return np.asarray(_fig.canvas.buffer_rgba())[:, :, :3].copy()


# ------------------------------------------------------------ müzik
def muzik(sure, sr=44100):
    """Yumuşak sentez fon müziği + sahne geçişlerinde hafif 'whoosh'."""
    n = int(sure * sr)
    t = np.arange(n) / sr
    iz = np.zeros(n)
    akorlar = [[220.0, 261.63, 329.63], [174.61, 220.0, 261.63], [196.0, 246.94, 293.66], [164.81, 207.65, 246.94]]
    blok = 4.0
    for b in range(int(sure / blok) + 1):
        i0, i1 = int(b * blok * sr), min(int((b + 1) * blok * sr + sr), n)
        if i0 >= n:
            break
        tt = t[i0:i1] - b * blok
        zarf = np.minimum(1, tt / 1.2) * np.exp(-np.maximum(0, tt - blok) * 3)
        for f in akorlar[b % 4]:
            iz[i0:i1] += 0.05 * zarf * (np.sin(2 * np.pi * f * tt) + 0.3 * np.sin(2 * np.pi * 2 * f * tt))
        # hafif arpej
        for k in range(8):
            f = akorlar[b % 4][k % 3] * 2
            s0 = int(i0 + k * 0.5 * sr)
            s1 = min(s0 + int(0.5 * sr), n)
            if s0 >= n:
                break
            ts = np.arange(s1 - s0) / sr
            iz[s0:s1] += 0.035 * np.sin(2 * np.pi * f * ts) * np.exp(-ts * 6)
    bas = 0
    rng = np.random.default_rng(1)
    for _, D in SAHNELER[:-1]:
        bas += D
        i0, m = int((bas - 0.6) * sr), int(1.0 * sr)
        gur = rng.normal(0, 1, m)
        gur = np.convolve(gur, np.ones(40) / 40, mode="same")
        z = np.sin(np.pi * np.arange(m) / m) ** 2
        iz[i0:i0 + m] += 0.25 * gur * z
    iz *= np.minimum(1, t / 1.5) * np.minimum(1, (sure - t) / 2.5)
    iz = iz / (np.abs(iz).max() + 1e-9) * 0.6
    return np.column_stack([iz, iz])


def ffmpeg():
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--kare", nargs="*", type=float)
    x = a.parse_args()
    if x.kare:
        hedef = KLASOR / "onizleme"
        hedef.mkdir(exist_ok=True)
        from PIL import Image
        for s in x.kare:
            yol = hedef / f"t{s:05.1f}.png"
            Image.fromarray(kare(s)).save(yol)
            print(yol)
        return

    ses = KLASOR / "muzik.wav"
    veri = (np.clip(muzik(TOPLAM), -1, 1) * 32767).astype("<i2")
    with wave.open(str(ses), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(44100)
        w.writeframes(veri.tobytes())

    kareler = int(TOPLAM * FPS)
    p = subprocess.Popen([ffmpeg(), "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                          "-s", f"{G}x{Y}", "-r", str(FPS), "-i", "-", "-i", str(ses),
                          "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
                          "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart",
                          "-metadata", "title=Ağ Trafiğinde Cihaz Bazlı Anormallik Tespiti — 1 dakikada",
                          str(CIKTI)], stdin=subprocess.PIPE)
    with Pool(8) as havuz:
        for i, img in enumerate(havuz.imap(kare, [k / FPS for k in range(kareler)], chunksize=8)):
            p.stdin.write(img.tobytes())
            if i % 300 == 0:
                print(f"  {i}/{kareler} kare", flush=True)
    p.stdin.close()
    p.wait()
    ses.unlink()
    print(f"Hazır: {CIKTI} ({CIKTI.stat().st_size / 1e6:.1f} MB, {TOPLAM:.1f} sn)")


if __name__ == "__main__":
    main()
