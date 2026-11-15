"""Film için ortak stil, çizim yardımcıları ve sahne sözleşmesi.

SAHNE SÖZLEŞMESİ
----------------
Her sahne `docs/film/sahneler/sNN_ad.py` dosyasıdır ve şunu tanımlar:

    def ciz(ax, t, T, cumleler, veri):
        ...

- ax      : 1920 x 1080 piksellik eksen. Koordinatlar piksel; (0, 0) sol alt,
            (1920, 1080) sağ üst. Arka plan zaten boyanmıştır.
- t       : sahnenin başından beri geçen süre (saniye).
- T       : sahnenin toplam süresi (seslendirmeye göre hesaplanır, sabit değil!).
- cumleler: [(bas, son, altyazi), ...] her anlatım cümlesinin sahne içi zamanı.
            Animasyon vuruşlarını bu zamanlara bağlayın (ör. 3. cümle başlarken
            ikinci kutu belirsin). Süreler değişebilir; sabit saniye kullanmayın.
- veri    : yukle_veri() sonucu (bkz. aşağı).

Sahne şunları ÇİZMEZ (çerçeve çizer): altyazı, sahne başlığı, sahne geçiş
kararması. Kullanılabilir alan: y = ALT_SINIR … UST_SINIR.

Bütün yazılar Türkçe olmalı ve ARIAL ile yazılmalıdır (Türkçe karakterler).
"""
import json
import math
from functools import lru_cache
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Circle, FancyArrowPatch, FancyBboxPatch, Rectangle

KOK = Path(__file__).resolve().parents[2]
FILM = Path(__file__).resolve().parent
VARLIK = FILM / "varliklar"

G, Y = 1920, 1080          # kare boyutu (piksel)
FPS = 30
ALT_SINIR = 150            # altyazı bandının üstü
UST_SINIR = 960            # sahne başlığının altı

plt.rcParams["font.family"] = "Arial"

# Uygulama ve raporla aynı palet (koyu tema)
R = {
    "arka": "#121c28",
    "panel": "#1b2838",
    "panel2": "#233347",
    "cizgi": "#33475f",
    "yazi": "#e9eef5",
    "soluk": "#8ea3bb",
    "vurgu": "#5b8fd6",
    "normal": "#54a24b",
    "dikkat": "#e8a33d",
    "alarm": "#e45756",
    "sabit": "#8c8c8c",
    "ortak": "#4c78a8",
    "cihaz": "#e45756",
    "Bot": "#9467bd",
    "DDoS": "#f58518",
    "PortScan": "#2a9d8f",
}
YONTEM_AD = {"sabit_esik": "Sabit eşik", "ortak_if": "Ortak IF", "cihaz_bazli_if": "Cihaz bazlı IF"}
YONTEM_RENK = {"sabit_esik": R["sabit"], "ortak_if": R["ortak"], "cihaz_bazli_if": R["cihaz"]}


# ---------------------------------------------------------------- zamanlama
def ara(t, t0, t1):
    """t, [t0, t1] aralığında 0→1 ilerler (dışında kırpılır)."""
    if t1 <= t0:
        return 1.0 if t >= t1 else 0.0
    return float(min(max((t - t0) / (t1 - t0), 0.0), 1.0))


def yumusak(x):
    """Kolay giriş-çıkış (smoothstep)."""
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def cik(x):
    """Hızlı başlayıp yavaşlayan (ease-out cubic)."""
    x = min(max(x, 0.0), 1.0)
    return 1 - (1 - x) ** 3


def zipla(x):
    """Hafif taşmalı belirme (ease-out back)."""
    x = min(max(x, 0.0), 1.0)
    c = 1.70158
    return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2


def belir(t, t0, sure=0.5):
    """t0 anından itibaren `sure` saniyede 0→1 yumuşak belirme."""
    return yumusak(ara(t, t0, t0 + sure))


def cumle_bas(cumleler, i):
    """i. cümlenin başlangıcı (i taşarsa son cümlenin sonu)."""
    if i < len(cumleler):
        return cumleler[i][0]
    return cumleler[-1][1] if cumleler else 0.0


def cumle_son(cumleler, i):
    return cumleler[min(i, len(cumleler) - 1)][1] if cumleler else 0.0


# ---------------------------------------------------------------- çizim
def metin(ax, x, y, s, boyut=28, renk=None, alfa=1.0, kalin=False, ha="center", va="center",
          **kw):
    if alfa <= 0.001:
        return None
    return ax.text(x, y, s, fontsize=boyut, color=renk or R["yazi"], alpha=alfa,
                   fontweight="bold" if kalin else "normal", ha=ha, va=va, **kw)


def kutu(ax, x, y, g, y_, renk=None, kenar=None, alfa=1.0, yaricap=18, lw=2, z=1):
    """Sol alt köşesi (x, y), genişliği g, yüksekliği y_ olan yuvarlak köşeli kutu."""
    if alfa <= 0.001:
        return None
    p = FancyBboxPatch((x, y), g, y_, boxstyle=f"round,pad=0,rounding_size={yaricap}",
                       fc=renk or R["panel"], ec=kenar or "none", lw=lw, alpha=alfa, zorder=z)
    ax.add_patch(p)
    return p


def daire(ax, x, y, r, renk, kenar="white", alfa=1.0, lw=2, z=3):
    if alfa <= 0.001:
        return None
    c = Circle((x, y), r, fc=renk, ec=kenar, lw=lw, alpha=alfa, zorder=z)
    ax.add_patch(c)
    return c


def ok(ax, x0, y0, x1, y1, renk=None, alfa=1.0, lw=3, bas=18, z=2, egri=0.0):
    if alfa <= 0.001:
        return None
    a = FancyArrowPatch((x0, y0), (x1, y1), arrowstyle=f"-|>,head_length={bas / 10},head_width={bas / 18}",
                        mutation_scale=10, color=renk or R["soluk"], lw=lw, alpha=alfa, zorder=z,
                        connectionstyle=f"arc3,rad={egri}")
    ax.add_patch(a)
    return a


def cizgi(ax, xs, ys, renk=None, lw=2, alfa=1.0, z=2, **kw):
    if alfa <= 0.001:
        return None
    return ax.plot(xs, ys, color=renk or R["soluk"], lw=lw, alpha=alfa, zorder=z,
                   solid_capstyle="round", **kw)[0]


def cihaz(ax, x, y, r=34, renk=None, alfa=1.0, etiket=None, tur="istemci", z=4):
    """Ağ cihazı simgesi: renkli daire + içinde basit simge + altında etiket."""
    if alfa <= 0.001:
        return
    renk = renk or R["normal"]
    daire(ax, x, y, r, renk, alfa=alfa, lw=2.5, z=z)
    s = r * 0.42
    if tur == "sunucu":
        for k in (-1, 0, 1):
            ax.add_patch(Rectangle((x - s, y + k * s * 0.62 - s * 0.24), 2 * s, s * 0.48,
                                   fc="white", ec="none", alpha=alfa * 0.95, zorder=z + 1))
    elif tur == "dis":
        ax.add_patch(Circle((x, y), s, fc="none", ec="white", lw=2, alpha=alfa, zorder=z + 1))
        ax.plot([x - s, x + s], [y, y], color="white", lw=1.6, alpha=alfa, zorder=z + 1)
        ax.add_patch(matplotlib.patches.Ellipse((x, y), s, 2 * s, fc="none", ec="white", lw=1.6,
                                                alpha=alfa, zorder=z + 1))
    elif tur == "saldirgan":
        ax.text(x, y, "!", fontsize=r * 0.9, color="white", ha="center", va="center",
                fontweight="bold", alpha=alfa, zorder=z + 1)
    else:  # istemci: ekran
        ax.add_patch(Rectangle((x - s, y - s * 0.35), 2 * s, s * 1.15, fc="white", ec="none",
                               alpha=alfa * 0.95, zorder=z + 1))
        ax.add_patch(Rectangle((x - s * 0.3, y - s * 0.75), s * 0.6, s * 0.3, fc="white", ec="none",
                               alpha=alfa * 0.95, zorder=z + 1))
    if etiket:
        metin(ax, x, y - r - 22, etiket, boyut=17, renk=R["soluk"], alfa=alfa, z=z)


def paket(ax, x0, y0, x1, y1, ilerleme, renk=None, boyut=9, alfa=1.0):
    """İki nokta arasında hareket eden küçük paket noktası (ilerleme 0–1)."""
    if alfa <= 0.001 or not (0 <= ilerleme <= 1):
        return
    x = x0 + (x1 - x0) * ilerleme
    y = y0 + (y1 - y0) * ilerleme
    ax.add_patch(Circle((x, y), boyut, fc=renk or R["vurgu"], ec="none", alpha=alfa, zorder=3))


def cubuk_grafik(ax, x, y, g, y_, degerler, renkler, ust=None, alfa=1.0, ilerleme=1.0,
                 etiketler=None, deger_yazisi=None, bosluk=0.25):
    """Basit dikey çubuk grafik. ilerleme ile çubuklar yükselir."""
    n = len(degerler)
    ust = ust or max(degerler) or 1
    w = g / n
    for i, (v, c) in enumerate(zip(degerler, renkler)):
        h = y_ * (v / ust) * ilerleme
        ax.add_patch(Rectangle((x + i * w + w * bosluk / 2, y), w * (1 - bosluk), max(h, 0),
                               fc=c, ec="none", alpha=alfa, zorder=3))
        if etiketler:
            metin(ax, x + i * w + w / 2, y - 26, etiketler[i], boyut=18, renk=R["soluk"], alfa=alfa)
        if deger_yazisi and ilerleme > 0.95:
            metin(ax, x + i * w + w / 2, y + h + 22, deger_yazisi[i], boyut=20, kalin=True,
                  renk=c, alfa=alfa * ara(ilerleme, 0.95, 1.0))


def resim(ax, yol, x, y, g, alfa=1.0, z=2):
    """PNG/JPG görseli sol alt köşesi (x, y), genişliği g piksel olacak şekilde yerleştirir."""
    if alfa <= 0.001:
        return
    img = _resim_oku(str(yol))
    h = g * img.shape[0] / img.shape[1]
    ax.imshow(img, extent=(x, x + g, y, y + h), alpha=alfa, zorder=z, interpolation="antialiased")
    return h


@lru_cache(maxsize=16)
def _resim_oku(yol):
    return plt.imread(yol)


# ---------------------------------------------------------------- veri
@lru_cache(maxsize=1)
def yukle_veri():
    """Uygulama veri dosyası (src/uygulama_verisi.py) ve deney ortalamaları.

    Dönen sözlük:
      uygulama : veri.json içeriği (meta, cihazlar, dugumler, pencereler, akislar, olaylar, deney)
      deney    : {'duzeltilmis'|'resmi': {(butce, yontem): {...metrikler}}}
      sayilar  : raporda geçen sabit sayılar
    """
    v = json.loads((KOK / "data/processed/uygulama/veri.json").read_text())
    deney = {}
    for etiket, satirlar in v["deney"].items():
        deney[etiket] = {(s["butce"], s["yontem"]): s for s in satirlar}
    sayilar = {
        "pazartesi_gb": 10.8, "cuma_gb": 8.8, "pazartesi_baglanti": 375412, "cuma_baglanti": 547336,
        "pazartesi_zeek_sn": 66, "ozellik_sayisi": 13, "pencere_sn": 30, "gecmisli_cihaz": 13,
        "egitim_pencere": 5813, "dogrulama_pencere": 3024, "test_pencere": 9450,
    }
    return {"uygulama": v, "deney": deney, "sayilar": sayilar}


# ---------------------------------------------------------------- çerçeve
def yeni_kare():
    fig = plt.figure(figsize=(G / 100, Y / 100), dpi=100)
    ax = fig.add_axes([0, 0, 1, 1])
    return fig, ax


@lru_cache(maxsize=1)
def _arka_plan():
    ust, alt = np.array([0x1a, 0x2a, 0x3d]) / 255, np.array([0x10, 0x18, 0x22]) / 255
    k = np.linspace(0, 1, 256)[:, None]
    return np.repeat((ust * (1 - k) + alt * k)[:, None, :], 2, axis=1)


def kareyi_hazirla(ax):
    ax.clear()
    ax.set_xlim(0, G)
    ax.set_ylim(0, Y)
    ax.axis("off")
    # yukarıdan aşağı yumuşak geçişli arka plan (sert kenar yok)
    ax.imshow(_arka_plan(), extent=(0, G, 0, Y), zorder=-10, aspect="auto", interpolation="bilinear")


def sahne_basligi(ax, no, toplam, baslik, alfa=1.0):
    if alfa <= 0.001 or not baslik:
        return
    kutu(ax, 60, 985, 18 + 15 * len(baslik) + 120, 58, renk=R["panel"], alfa=0.9 * alfa, yaricap=14, z=20)
    metin(ax, 84, 1014, f"{no:02d}", boyut=22, renk=R["vurgu"], kalin=True, ha="left", alfa=alfa, zorder=21)
    metin(ax, 136, 1014, baslik, boyut=22, renk=R["yazi"], kalin=True, ha="left", alfa=alfa, zorder=21)
    # ilerleme noktaları
    for i in range(toplam):
        ax.add_patch(Circle((G - 70 - (toplam - 1 - i) * 26, 1014), 6.5,
                            fc=R["vurgu"] if i < no else R["cizgi"], ec="none", alpha=alfa, zorder=21))


def altyazi(ax, s, alfa=1.0):
    if alfa <= 0.001 or not s:
        return
    import textwrap
    satirlar = textwrap.wrap(s, 92)
    h = 40 + 38 * len(satirlar)
    kutu(ax, 160, 30, G - 320, h, renk="#0b121b", alfa=0.82 * alfa, yaricap=16, z=30)
    metin(ax, G / 2, 30 + h / 2, "\n".join(satirlar), boyut=27, renk="white", alfa=alfa, zorder=31,
          linespacing=1.3)


def kararma(ax, alfa):
    if alfa <= 0.001:
        return
    ax.add_patch(Rectangle((0, 0), G, Y, fc=R["arka"], ec="none", alpha=min(alfa, 1), zorder=50))


def fig_rgb(fig):
    fig.canvas.draw()
    return np.asarray(fig.canvas.buffer_rgba())[:, :, :3]
