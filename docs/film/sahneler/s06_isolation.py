"""Isolation Forest sezgisi: rastgele bölmelerle bir noktayı yalnız bırakmak.

Solda olağan dışı (aykırı) nokta, sağda kümenin ortasındaki olağan nokta için gerçek
Isolation Forest yolu (rastgele özellik + o hücredeki noktaların min–max aralığından
rastgele bölme değeri) adım adım çizilir. Aykırı nokta 3 bölmede, olağan nokta 11
bölmede yalnız kalır. Bölme sayıları modül yüklenirken hesaplanan yollardan okunur.
"""
import math
from functools import lru_cache

import numpy as np
from matplotlib.collections import LineCollection
from matplotlib.patches import Rectangle

from ortak import (R, ara, belir, cik, cizgi, cumle_bas, cumle_son, daire, kutu, metin, yumusak,
                   zipla)

# ---------------------------------------------------------------- veri (temsilî, sabit tohum)
_rng = np.random.default_rng(42)
_KUME = np.clip(_rng.normal([0.40, 0.42], [0.10, 0.10], size=(120, 2)), 0.05, 0.95)
NOKTALAR = np.vstack([_KUME, [[0.86, 0.83]]])
AYKIRI = len(NOKTALAR) - 1
# kümenin merkezine en yakın nokta = olağan nokta
OLAGAN = int(np.argmin(np.sum((_KUME - _KUME.mean(0)) ** 2, axis=1)))


def _yol(hedef, tohum):
    """Gerçek IF bölme yolu: her adımda hücre sınırları, bölme ve hedefi içeren yeni hücre."""
    rng = np.random.default_rng(tohum)
    sin = [0.0, 1.0, 0.0, 1.0]      # x0, x1, y0, y1
    maske = np.ones(len(NOKTALAR), bool)
    adimlar = []
    while maske.sum() > 1 and len(adimlar) < 30:
        ozl = int(rng.integers(2))
        d = NOKTALAR[maske, ozl]
        if d.max() - d.min() < 1e-9:
            ozl = 1 - ozl
            d = NOKTALAR[maske, ozl]
        v = float(rng.uniform(d.min(), d.max()))
        hedef_sol = NOKTALAR[hedef, ozl] < v
        eski = list(sin)
        if hedef_sol:
            sin[2 * ozl + 1] = v
            maske &= NOKTALAR[:, ozl] < v
        else:
            sin[2 * ozl] = v
            maske &= NOKTALAR[:, ozl] >= v
        adimlar.append({"oz": ozl, "v": v, "eski": eski, "yeni": list(sin), "maske": maske.copy()})
    return adimlar


def _bul(hedef, uzunluk, en_az_her_eksen):
    """İstenen uzunluktaki yollar arasından görsel olarak en okunaklısını seç
    (iki eksende de bölme var; son hücrenin kısa kenarı en geniş)."""
    en_iyi, puan = None, -1.0
    for tohum in range(3000):
        y = _yol(hedef, tohum)
        if len(y) != uzunluk:
            continue
        oz = [a["oz"] for a in y]
        if min(oz.count(0), oz.count(1)) < en_az_her_eksen:
            continue
        c = y[-1]["yeni"]
        aralik = min(abs(a["v"] - b["v"]) for a, b in zip(y, y[1:]) if a["oz"] == b["oz"]) \
            if any(a["oz"] == b["oz"] for a, b in zip(y, y[1:])) else 1.0
        p = min(c[1] - c[0], c[3] - c[2]) + 0.5 * min(aralik, 0.1)
        if p > puan:
            en_iyi, puan = y, p
    if en_iyi is None:
        raise RuntimeError("yol bulunamadı")
    return en_iyi


# _bul(AYKIRI, 3, 1) -> tohum 2540, _bul(OLAGAN, 11, 4) -> tohum 2651 (bir kez arandı; her
# süreçte 3000 tohum denememek için sabitlendi). Uzunluk tutmazsa aramaya geri dönülür.
YOL_A = _yol(AYKIRI, 2540)    # olağan dışı nokta
YOL_O = _yol(OLAGAN, 2651)    # olağan nokta
if len(YOL_A) != 3:
    YOL_A = _bul(AYKIRI, 3, 1)
if len(YOL_O) != 11:
    YOL_O = _bul(OLAGAN, 11, 4)
N_A, N_O = len(YOL_A), len(YOL_O)


def _c(n):
    return 2 * (math.log(n - 1) + 0.5772156649) - 2 * (n - 1) / n


# IF puanı s = 2^(-h / c(n)) (temsilî gösterim için)
PUAN_A = 2 ** (-N_A / _c(len(NOKTALAR)))
PUAN_O = 2 ** (-N_O / _c(len(NOKTALAR)))

# ---------------------------------------------------------------- yerleşim
PANEL_Y0, PANEL_H = 345, 540
PANELLER = [(130, 770), (1020, 770)]   # (x0, genişlik)
PAD = 22


def _px(panel, x, y):
    x0, g = PANELLER[panel]
    return x0 + PAD + x * (g - 2 * PAD), PANEL_Y0 + PAD + y * (PANEL_H - 2 * PAD)


_PX = [np.column_stack(_px(p, NOKTALAR[:, 0], NOKTALAR[:, 1])) for p in (0, 1)]


def _zamanlar(cumleler):
    """Her iki yol için bölme başlangıç zamanları (cümlelere bağlı).

    İlk üç bölme iki panelde AYNI anda çizilir: aykırı nokta 3. bölmede yalnız kalırken
    olağan nokta için bölmeler sürer ve ancak 2. cümlenin sonuna doğru yalnız kalır.
    """
    b0, s0 = cumle_bas(cumleler, 0), cumle_son(cumleler, 0)
    b1, s1 = cumle_bas(cumleler, 1), cumle_son(cumleler, 1)
    # cümle 1: her iki panelde ilk iki bölme (rastgele çizgiler)
    bas0 = b0 + 0.25 * (s0 - b0)
    adim0 = (s0 - bas0) / 2.2
    ortak = [bas0, bas0 + adim0, b1 + 0.1]
    # cümle 2: 3. bölme ikisinde birlikte; olağan noktanın kalanları cümlenin %88'ine kadar
    kalan = N_O - 3
    adim1 = (0.88 * (s1 - b1) - 0.1) / (kalan + 1)
    zo = ortak + [b1 + 0.1 + (k + 1) * adim1 for k in range(kalan)]
    return ortak[:N_A], zo[:N_O]


def _panel(ax, t, p, yol, zamanlar, hedef, renk_hedef, baslik, alfa, sure):
    x0, g = PANELLER[p]
    kutu(ax, x0, PANEL_Y0, g, PANEL_H, renk=R["panel"], kenar=R["cizgi"], alfa=alfa, yaricap=16, z=1)
    metin(ax, x0 + g / 2, PANEL_Y0 + PANEL_H + 42, baslik, boyut=30, kalin=True, renk=renk_hedef,
          alfa=alfa)
    if alfa <= 0.001:
        return 0, False
    # kaç bölme tamamlandı / çiziliyor
    tamam = sum(1 for z in zamanlar if t >= z + sure)
    # elenen bölgeleri koyulaştır (her bölmede hedefin olmadığı taraf)
    for k, (adim, z) in enumerate(zip(yol, zamanlar)):
        a = yumusak(ara(t, z + sure * 0.6, z + sure * 1.3))
        if a <= 0:
            continue
        ex0, ex1, ey0, ey1 = adim["eski"]
        nx0, nx1, ny0, ny1 = adim["yeni"]
        if adim["oz"] == 0:
            bx0, bx1 = (nx1, ex1) if nx0 == ex0 else (ex0, nx0)
            by0, by1 = ey0, ey1
        else:
            by0, by1 = (ny1, ey1) if ny0 == ey0 else (ey0, ny0)
            bx0, bx1 = ex0, ex1
        (px0, py0), (px1, py1) = _px(p, bx0, by0), _px(p, bx1, by1)
        ax.add_patch(Rectangle((px0, py0), px1 - px0, py1 - py0, fc="#0b121b", ec="none",
                               alpha=0.55 * a * alfa, zorder=2))
    # noktalar: aktif hücrede olanlar parlak, elenenler soluk (yumuşak geçiş)
    parlak = np.ones(len(NOKTALAR))
    onceki = np.ones(len(NOKTALAR), bool)
    for adim, z in zip(yol, zamanlar):
        a = yumusak(ara(t, z + sure * 0.6, z + sure * 1.3))
        if a <= 0:
            break
        elenen = onceki & ~adim["maske"]
        parlak[elenen] = 1 - 0.75 * a
        onceki = adim["maske"]
    renkler = np.tile(np.array([0x8e, 0xa3, 0xbb, 255]) / 255.0, (len(NOKTALAR), 1))
    renkler[:, 3] = parlak * alfa * 0.9
    m = np.arange(len(NOKTALAR)) != hedef
    ax.scatter(_PX[p][m, 0], _PX[p][m, 1], s=70, c=renkler[m], edgecolors="none", zorder=4)
    # bölme çizgileri
    for k, (adim, z) in enumerate(zip(yol, zamanlar)):
        a = cik(ara(t, z, z + sure))
        if a <= 0:
            continue
        ex0, ex1, ey0, ey1 = adim["eski"]
        if adim["oz"] == 0:
            (xa, ya), (_, yb) = _px(p, adim["v"], ey0), _px(p, adim["v"], ey1)
            cizgi(ax, [xa, xa], [ya, ya + (yb - ya) * a], renk=R["vurgu"], lw=3.2, alfa=alfa, z=5)
        else:
            (xa, ya), (xb, _) = _px(p, ex0, adim["v"]), _px(p, ex1, adim["v"])
            cizgi(ax, [xa, xa + (xb - xa) * a], [ya, ya], renk=R["vurgu"], lw=3.2, alfa=alfa, z=5)
    # hedefin hücresi: sınırlar yumuşakça daralır
    sin = [0.0, 1.0, 0.0, 1.0]
    for adim, z in zip(yol, zamanlar):
        a = yumusak(ara(t, z + sure * 0.6, z + sure * 1.3))
        sin = [s + (n - s) * a for s, n in zip(adim["eski"], adim["yeni"])]
        if a < 1:
            break
    yalniz = tamam >= len(yol) and t >= zamanlar[-1] + sure * 1.3
    if tamam > 0 or t > zamanlar[0] + sure * 0.6:
        (cx0, cy0), (cx1, cy1) = _px(p, sin[0], sin[2]), _px(p, sin[1], sin[3])
        ax.add_patch(Rectangle((cx0, cy0), cx1 - cx0, cy1 - cy0, fc="none", ec=renk_hedef, lw=2.5,
                               alpha=0.9 * alfa, zorder=6, ls="--"))
    # hedef nokta
    hx, hy = _PX[p][hedef]
    daire(ax, hx, hy, 11, renk_hedef, kenar="white", alfa=alfa, lw=2, z=7)
    return min(tamam + (1 if any(z <= t < z + sure for z in zamanlar) else 0), len(yol)), yalniz


# olağan noktanın son hücresi çok küçük: panelin boş sağ alt köşesinde büyütülmüş görünüm
INSET = (1474, 378, 290, 212)      # x, y, genişlik, yükseklik (piksel)
INSET_BASLIK = 34                  # üstteki etiket şeridi


@lru_cache(maxsize=1)
def _inset_geo():
    x0, y0, g, h = INSET
    alan = (x0 + 10, y0 + 10, g - 20, h - 20 - INSET_BASLIK)       # yakınlaştırma alanı
    son = YOL_O[-1]["yeni"]
    (cx0, cy0), (cx1, cy1) = _px(1, son[0], son[2]), _px(1, son[1], son[3])
    merkez = ((cx0 + cx1) / 2, (cy0 + cy1) / 2)
    z = min(alan[2] / ((cx1 - cx0) * 2.6), alan[3] / ((cy1 - cy0) * 2.6))
    hedef = (alan[0] + alan[2] / 2, alan[1] + alan[3] / 2)

    def don(px, py):
        return hedef[0] + (np.asarray(px) - merkez[0]) * z, hedef[1] + (np.asarray(py) - merkez[1]) * z

    # bölme çizgileri (tam boy; pencereye kırpılacak)
    seg = []
    for adim in YOL_O:
        ex0, ex1, ey0, ey1 = adim["eski"]
        if adim["oz"] == 0:
            (xa, ya), (_, yb) = _px(1, adim["v"], ey0), _px(1, adim["v"], ey1)
            seg.append(np.column_stack(don([xa, xa], [ya, yb])))
        else:
            (xa, ya), (xb, _) = _px(1, ex0, adim["v"]), _px(1, ex1, adim["v"])
            seg.append(np.column_stack(don([xa, xb], [ya, ya])))
    nx, ny = don(_PX[1][:, 0], _PX[1][:, 1])
    m = ((nx > alan[0] + 6) & (nx < alan[0] + alan[2] - 6) & (ny > alan[1] + 6) & (ny < alan[1] + alan[3] - 6)
         & (np.arange(len(NOKTALAR)) != OLAGAN))
    hucre = (*don(cx0, cy0), (cx1 - cx0) * z, (cy1 - cy0) * z)
    kaynak = (cx0, cy0, cx1 - cx0, cy1 - cy0)
    return alan, seg, np.column_stack([nx[m], ny[m]]), hucre, kaynak, hedef


def _yakinlastir(ax, t, t_y, alfa):
    a = belir(t, t_y, 0.5) * alfa
    if a <= 0.001:
        return
    x0, y0, g, h = INSET
    alan, seg, nok, hucre, kaynak, hedef = _inset_geo()
    yesil = R["normal"]
    # ana paneldeki küçük hücreyi işaretle ve büyütülmüş görünüme bağla
    m = 7
    kx, ky, kg, kh = kaynak
    ax.add_patch(Rectangle((kx - m, ky - m), kg + 2 * m, kh + 2 * m, fc="none", ec=yesil, lw=2,
                           alpha=0.9 * a, zorder=8))
    ilerle = cik(ara(t, t_y, t_y + 0.5))
    sx, sy = kx + kg + m, ky + kh / 2
    cizgi(ax, [sx, sx + (x0 - sx) * ilerle], [sy, sy + (y0 + h / 2 - sy) * ilerle], renk=yesil, lw=2,
          alfa=0.7 * a, z=8, ls=(0, (4, 3)))
    # kutu
    kutu(ax, x0, y0, g, h, renk=R["panel2"], kenar=yesil, alfa=a, yaricap=12, z=9)
    metin(ax, x0 + g / 2, y0 + h - INSET_BASLIK / 2 - 6, "11 bölmede yalnız", boyut=21, kalin=True,
          renk=yesil, alfa=a, zorder=11)
    kirp = Rectangle(alan[:2], alan[2], alan[3], transform=ax.transData, fc="none", ec="none")
    ax.add_patch(Rectangle(alan[:2], alan[2], alan[3], fc="#0b121b", ec="none", alpha=0.6 * a, zorder=9.5))
    hx, hy, hg, hh = hucre
    ax.add_patch(Rectangle((hx, hy), hg, hh, fc=yesil, ec=yesil, lw=2.5, alpha=0.28 * a, zorder=9.6))
    lc = LineCollection(seg, colors=R["vurgu"], linewidths=3, alpha=a, zorder=9.7)
    ax.add_collection(lc)
    lc.set_clip_path(kirp)
    if len(nok):
        ax.scatter(nok[:, 0], nok[:, 1], s=70, color=R["soluk"], alpha=0.45 * a, edgecolors="none", zorder=9.8)
    daire(ax, hedef[0], hedef[1], 11, yesil, kenar="white", alfa=a, lw=2, z=10)


def ciz(ax, t, T, cumleler, veri):
    za, zo = _zamanlar(cumleler)
    sure_a = 0.55
    sure_o = min(0.55, 0.9 * (zo[-1] - zo[-2])) if N_O > 2 else 0.55
    a0 = belir(t, max(0.0, cumle_bas(cumleler, 0) - 0.6), 0.6)
    b2 = cumle_bas(cumleler, 2)

    # paneller
    n_a, yalniz_a = _panel(ax, t, 0, YOL_A, za, AYKIRI, R["alarm"], "Olağan dışı nokta", a0, sure_a)
    n_o, yalniz_o = _panel(ax, t, 1, YOL_O, zo, OLAGAN, R["normal"], "Olağan nokta", a0, sure_o)
    metin(ax, PANELLER[1][0] + PANELLER[1][1] - 6, PANEL_Y0 + PANEL_H + 8, "temsilî görsel", boyut=16,
          renk=R["soluk"], ha="right", va="bottom", alfa=0.8 * a0, zorder=8)

    # aykırı nokta yalnız kalınca kırmızı parlar
    if yalniz_a:
        t_y = za[-1] + sure_a * 1.3
        hx, hy = _PX[0][AYKIRI]
        faz = ((t - t_y) % 1.4) / 1.4
        daire(ax, hx, hy, 14 + 34 * faz, "none", kenar=R["alarm"], alfa=0.85 * (1 - faz), lw=3, z=7)
        a = zipla(ara(t, t_y, t_y + 0.5))
        metin(ax, hx, hy - 62, "yalnız kaldı!", boyut=22, kalin=True, renk=R["alarm"],
              alfa=min(max(a, 0), 1), zorder=8,
              bbox=dict(boxstyle="round,pad=0.35", fc=R["panel2"], ec="none", alpha=0.92 * min(max(a, 0), 1)))
    if yalniz_o:
        t_y = zo[-1] + sure_o * 1.3
        hx, hy = _PX[1][OLAGAN]
        _yakinlastir(ax, t, t_y, a0)

    # sayaçlar
    sayac_y = 278
    for p, n, renk, son in ((0, n_a, R["alarm"], yalniz_a), (1, n_o, R["normal"], yalniz_o)):
        x0, g = PANELLER[p]
        ac = belir(t, cumle_bas(cumleler, 0) + 0.2, 0.5)
        kutu(ax, x0, sayac_y - 38, 300, 76, renk=R["panel2"], kenar=renk if son else R["cizgi"],
             alfa=ac, yaricap=14, z=2)
        metin(ax, x0 + 26, sayac_y, "bölme:", boyut=28, renk=R["soluk"], ha="left", alfa=ac)
        metin(ax, x0 + 200, sayac_y, f"{n}", boyut=40, kalin=True, renk=renk if son else R["yazi"],
              ha="center", alfa=ac)

    # son cümle: puan çubukları ve özet
    a3 = belir(t, b2, 0.6)
    if a3 > 0:
        for p, puan, renk, ad in ((0, PUAN_A, R["alarm"], "yüksek puan"),
                                  (1, PUAN_O, R["normal"], "düşük puan")):
            x0, g = PANELLER[p]
            bx, bg = x0 + 330, g - 330
            metin(ax, bx, sayac_y + 22, "anormallik puanı", boyut=21, renk=R["soluk"], ha="left", va="bottom",
                  alfa=a3)
            kutu(ax, bx, sayac_y - 22, bg, 26, renk=R["cizgi"], alfa=a3 * 0.8, yaricap=8, z=2)
            dol = bg * puan * cik(ara(t, b2 + 0.2, b2 + 1.2))
            if dol > 4:
                kutu(ax, bx, sayac_y - 22, dol, 26, renk=renk, alfa=a3, yaricap=8, z=3)
            metin(ax, bx + bg, sayac_y + 22, ad, boyut=21, kalin=True, renk=renk, ha="right", va="bottom",
                  alfa=a3 * belir(t, b2 + 0.9, 0.5))
        a4 = belir(t, b2 + 0.35 * (cumle_son(cumleler, 2) - b2), 0.6)
        kutu(ax, 560, 172, 800, 58, renk=R["panel2"], kenar=R["vurgu"], alfa=a4 * 0.95, yaricap=29, z=2)
        metin(ax, 960, 201, "az bölme  =  yüksek anormallik puanı", boyut=27, kalin=True, alfa=a4)
