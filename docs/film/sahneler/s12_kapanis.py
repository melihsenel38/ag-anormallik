"""Kapanış: veri akışı tek satırda özetlenir, ön bulgu uyarısı, proje başlığı ve imza."""
import numpy as np
from matplotlib.patches import Circle, Rectangle, Polygon

from ortak import (R, ara, belir, cik, cizgi, cumle_bas, cumle_son, daire, kutu, metin, ok,
                   yumusak, zipla)

# Akış satırı: 6 aşama, yatay
XS = [230 + 292 * i for i in range(6)]
YM = 610          # simge merkezlerinin yüksekliği
RD = 60           # simge dairesi yarıçapı

# Eşik simgesindeki dağılım eğrisi (bir kez hesaplanır)
_EGRI_X = np.linspace(-1, 1, 30)
_EGRI_Y = np.exp(-((_EGRI_X + 0.2) ** 2) / 0.18)

# Anlatımdaki dört kavram ve kapsadıkları aşamalar (ilk, son)
KAVRAMLAR = [("paketler", 0, 0, R["vurgu"]),
             ("bağlantılar", 1, 1, R["ortak"]),
             ("cihaz davranışı", 2, 3, R["normal"]),
             ("alarmlar", 4, 5, R["alarm"])]


def _asamalar(veri):
    m = veri["uygulama"]["meta"]
    n_oz = len(m["ozellikler"])
    pencere = m["pencere_sn"]
    esikler = sorted(set(e for lst in m["esikler"].values() for e in lst))
    yaz = lambda e: f"%{e:g}".replace(".", ",")
    esik_yazi = f"{yaz(esikler[0])}–{yaz(esikler[-1])}"
    return [
        ("PCAP", "ham paketler", R["vurgu"]),
        ("Zeek", "bağlantı kayıtları", R["ortak"]),
        ("Özellikler", f"{n_oz} özellik · {pencere} sn", R["normal"]),
        ("Model", "cihaz bazlı IF", R["cihaz"]),
        ("Eşik", f"{esik_yazi} yüzdelik", R["dikkat"]),
        ("Alarm", "sapma → uyarı", R["alarm"]),
    ]


# ---------------------------------------------------------------- simgeler
def _simge(ax, i, x, y, a, z=6):
    """Her aşama için sade beyaz simge (az sayıda yama)."""
    w = dict(fc="white", ec="none", alpha=a, zorder=z)
    s = RD * 0.5
    if i == 0:      # PCAP: üst üste paketler (küçük kareler)
        for k, (dx, dy) in enumerate([(-0.55, -0.35), (0.0, 0.15), (0.55, -0.35)]):
            ax.add_patch(Rectangle((x + dx * s - 9, y + dy * s - 9), 18, 18, **w))
        ax.add_patch(Rectangle((x - s * 0.9, y - s * 0.75), s * 1.8, 3, **w))
    elif i == 1:    # Zeek: iki uç ve aralarında bağlantı
        ax.add_patch(Circle((x - s * 0.7, y), 8, **w))
        ax.add_patch(Circle((x + s * 0.7, y), 8, **w))
        ax.plot([x - s * 0.7, x + s * 0.7], [y, y], color="white", lw=3, alpha=a, zorder=z)
        ax.plot([x - s * 0.7, x + s * 0.7], [y + 12, y + 12], color="white", lw=1.5, alpha=a * 0.6,
                zorder=z)
        ax.plot([x - s * 0.7, x + s * 0.7], [y - 12, y - 12], color="white", lw=1.5, alpha=a * 0.6,
                zorder=z)
    elif i == 2:    # Özellikler: küçük çubuk grafik
        for k, h in enumerate([0.5, 1.0, 0.7, 1.3]):
            ax.add_patch(Rectangle((x - s * 0.85 + k * s * 0.45, y - s * 0.7), s * 0.3, s * h, **w))
    elif i == 3:    # Model: ağaç (Isolation Forest)
        dugum = [(x, y + s * 0.75), (x - s * 0.6, y), (x + s * 0.6, y),
                 (x - s * 0.9, y - s * 0.75), (x - s * 0.3, y - s * 0.75), (x + s * 0.6, y - s * 0.75)]
        kenarlar = [(0, 1), (0, 2), (1, 3), (1, 4), (2, 5)]
        for p, q in kenarlar:
            ax.plot([dugum[p][0], dugum[q][0]], [dugum[p][1], dugum[q][1]], color="white", lw=2.2,
                    alpha=a, zorder=z)
        for (px, py) in dugum:
            ax.add_patch(Circle((px, py), 6.5, **w))
    elif i == 4:    # Eşik: dağılım ve kesik çizgi
        xs, ys = _EGRI_X, _EGRI_Y
        ax.plot(x + xs * s * 0.95, y - s * 0.6 + ys * s * 1.2, color="white", lw=2.5, alpha=a, zorder=z)
        ax.plot([x + s * 0.5, x + s * 0.5], [y - s * 0.8, y + s * 0.8], color="white", lw=2.5,
                ls=(0, (3, 2)), alpha=a, zorder=z)
    else:           # Alarm: üçgen ve ünlem
        ax.add_patch(Polygon([(x - s * 0.85, y - s * 0.6), (x + s * 0.85, y - s * 0.6), (x, y + s * 0.85)],
                             closed=True, fc="none", ec="white", lw=3, alpha=a, zorder=z,
                             joinstyle="round"))
        metin(ax, x, y - s * 0.02, "!", boyut=24, kalin=True, renk="white", alfa=a, zorder=z)


# ---------------------------------------------------------------- bölümler
def _akis(ax, t, cumleler, veri, genel):
    """Birinci bölüm: altı aşamalı akış satırı ve kavram parantezleri."""
    if genel <= 0.001:
        return
    asamalar = _asamalar(veri)
    b0, s0 = cumle_bas(cumleler, 0), cumle_son(cumleler, 0)
    d0 = max(s0 - b0, 1.0)
    # aşamaların belirme anları: ilk cümlenin %0–%75'ine yayılır
    anlar = [b0 - 0.3 + d0 * 0.8 * i / 5 for i in range(6)]

    # aşamalar arası oklar
    for i in range(5):
        a = belir(t, anlar[i + 1] - 0.25, 0.45) * genel
        x0, x1 = XS[i] + RD + 10, XS[i + 1] - RD - 10
        xm = x0 + (x1 - x0) * yumusak(a / max(genel, 1e-6))
        if xm - x0 > 6:
            ok(ax, x0, YM, xm, YM, renk=R["soluk"], alfa=a, lw=3, bas=16)

    for i, (ad, alt, renk) in enumerate(asamalar):
        p = ara(t, anlar[i], anlar[i] + 0.5)
        if p <= 0:
            continue
        a = yumusak(p) * genel
        r = RD * (0.6 + 0.4 * zipla(p))
        # alarm aşaması, alarm sözcüğü söylenince yanıp halka yayar
        if i == 5 and t > anlar[5] + 0.5:
            faz = ((t - anlar[5] - 0.5) % 1.4) / 1.4
            daire(ax, XS[i], YM, RD + 6 + 34 * faz, "none", kenar=R["alarm"], alfa=0.7 * (1 - faz) * genel,
                  lw=3, z=4)
        daire(ax, XS[i], YM, r, renk, kenar="white", alfa=a, lw=2.5, z=5)
        _simge(ax, i, XS[i], YM, a * min(1.0, r / RD), z=6)
        metin(ax, XS[i], YM - RD - 50, ad, boyut=27, kalin=True, alfa=a, va="baseline")
        metin(ax, XS[i], YM - RD - 78, alt, boyut=20, renk=R["soluk"], alfa=a)

    # akan veri noktası: aşamalar belirdikten sonra soldan sağa dolaşır
    if t > anlar[5] + 0.5:
        a = belir(t, anlar[5] + 0.5, 0.5) * genel
        ilerleme = ((t - anlar[5] - 0.5) * 0.28) % 1.0
        x = XS[0] + (XS[5] - XS[0]) * ilerleme
        kenar_sol = ara(ilerleme, 0.0, 0.06)
        kenar_sag = 1 - ara(ilerleme, 0.94, 1.0)
        ax.add_patch(Circle((x, YM), 8, fc=R["yazi"], ec="none",
                            alpha=a * min(kenar_sol, kenar_sag) * 0.95, zorder=4))

    # kavram parantezleri: anlatımdaki sözcüklerle aynı sırada belirir
    for k, (sozcuk, i0, i1, renk) in enumerate(KAVRAMLAR):
        tk = anlar[i1] + 0.1
        a = belir(t, tk, 0.5) * genel
        if a <= 0.001:
            continue
        xa, xb = XS[i0] - RD + 6, XS[i1] + RD - 6
        yb = YM + RD + 48
        g = yumusak(a / max(genel, 1e-6))
        xm = (xa + xb) / 2
        cizgi(ax, [xm - (xm - xa) * g, xm + (xb - xm) * g], [yb, yb], renk=renk, lw=4, alfa=a)
        cizgi(ax, [xa, xa], [yb - 14, yb], renk=renk, lw=4, alfa=a * g)
        cizgi(ax, [xb, xb], [yb - 14, yb], renk=renk, lw=4, alfa=a * g)
        metin(ax, xm, yb + 34 + 10 * (1 - g), sozcuk, boyut=26, kalin=True, renk=renk, alfa=a)


def _not(ax, t, veri, a, y=300):
    """Ön bulgu uyarısı (veri kümesindeki test gününü veriden okur)."""
    if a <= 0.001:
        return
    gun = veri["uygulama"]["meta"]["gun"]
    g = 1180
    kutu(ax, 960 - g / 2, y - 52, g, 104, renk=R["panel"], kenar=R["dikkat"], alfa=0.92 * a, lw=2,
         yaricap=20, z=7)
    cizgi(ax, [960 - g / 2 + 24, 960 - g / 2 + 24], [y - 30, y + 30], renk=R["dikkat"], lw=6, alfa=a, z=8)
    metin(ax, 960 - g / 2 + 52, y + 16, "Sonuçlar tek bir test gününe dayanan ön bulgulardır.", boyut=27,
          kalin=True, ha="left", alfa=a, zorder=8)
    metin(ax, 960 - g / 2 + 52, y - 22, f"Test günü: {gun}", boyut=20, renk=R["soluk"], ha="left",
          alfa=a, zorder=8)


def _kunye(ax, t, a, g):
    """Son kart: proje başlığı ve imza."""
    if a <= 0.001:
        return
    dy = 24 * (1 - g)
    metin(ax, 960, 760 + dy, "Cihaz Davranışına Dayalı", boyut=50, kalin=True, alfa=a)
    metin(ax, 960, 685 + dy, "Ağ Trafiği Anormallik Tespiti", boyut=50, kalin=True, renk=R["vurgu"], alfa=a)
    w = 300 * yumusak(ara(g, 0.3, 1.0))
    cizgi(ax, [960 - w, 960 + w], [618, 618], renk=R["alarm"], lw=5, alfa=a)
    metin(ax, 960, 560, "İzlediğiniz için teşekkürler", boyut=32, renk=R["soluk"], alfa=a)
    metin(ax, 960, 480, "Melih Şenel", boyut=30, kalin=True, alfa=a)
    metin(ax, 960, 438, "Kırşehir Ahi Evran Üniversitesi", boyut=24, renk=R["soluk"], alfa=a)


# ---------------------------------------------------------------- sahne
def ciz(ax, t, T, cumleler, veri):
    b1, s1 = cumle_bas(cumleler, 1), cumle_son(cumleler, 1)
    d1 = max(s1 - b1, 1.0)
    # ikinci cümlenin ilk yarısı uyarı; "teşekkürler"e doğru künye kartına geçilir.
    # Geçiş sıralıdır: önce akış ve uyarı kutusu tamamen söner, sonra künye belirir.
    gecis0 = b1 + d1 * 0.55
    sonme = gecis0 + 0.5           # akış + kutu bu anda tamamen sönmüş olur
    kunye0, kunye1 = sonme + 0.05, sonme + 0.75

    # sonda yavaş kararma: içerik son ~1 sn'de söner
    son = 1 - yumusak(ara(t, T - 1.2, T - 0.2))

    disari = yumusak(ara(t, gecis0, sonme))
    akis_alfa = 1 - disari
    _akis(ax, t, cumleler, veri, akis_alfa)

    # uyarı notu: ikinci cümleyle belirir; kutu söndükten sonra künyenin altında küçük satır olarak kalır
    not_a = belir(t, b1 - 0.2, 0.6)
    if disari < 1:
        _not(ax, t, veri, not_a * (1 - disari) * son, y=330)

    a_kunye = yumusak(ara(t, kunye0, kunye1)) * son
    g = cik(ara(t, kunye0, kunye1 + 0.3))
    _kunye(ax, t, a_kunye, g)
    if a_kunye > 0.001:
        metin(ax, 960, 330, "Sonuçlar tek bir test gününe dayanan ön bulgulardır.", boyut=22,
              renk=R["dikkat"], alfa=a_kunye * 0.9)
