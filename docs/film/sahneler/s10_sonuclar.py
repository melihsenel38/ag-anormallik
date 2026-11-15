"""Sonuçlar: yanlış alarm, saldırı türüne göre yakalama ve iki ana bulgu.

GERÇEK VERİ: veri['deney']['duzeltilmis'] (düzeltilmiş etiketler), %1 bütçe.
Bütün sayılar koddan, veriden okunur ve Türkçe biçimde yazılır.
"""
import math

import numpy as np
from matplotlib.patches import Rectangle

from ortak import (R, YONTEM_AD, YONTEM_RENK, ara, belir, cihaz, cik, cizgi, cumle_bas, cumle_son,
                   kutu, metin, yumusak)

BUTCE = 0.01
YONTEMLER = ["sabit_esik", "ortak_if", "cihaz_bazli_if"]
TURLER = ["Bot", "DDoS", "PortScan"]

# Kart simgeleri için temsilî küçük zaman serileri (modül yüklenirken bir kez)
_rng = np.random.default_rng(42)
_N = 40
SERI1 = 0.30 + 0.07 * np.sin(np.linspace(0, 5 * math.pi, _N)) + 0.04 * _rng.standard_normal(_N)
SERI1[-6:] += np.linspace(0.15, 0.55, 6)          # bilinen cihazın davranışı değişir


def yuzde(v):
    """0.293 → '%29' (Türkçe: yüzde işareti başta)."""
    return f"%{int(math.floor(v * 100 + 0.5 + 1e-9))}"


def ondalik(v):
    return f"{v:.1f}".replace(".", ",")


def _sonuclar(veri):
    d = veri["deney"]["duzeltilmis"]
    return {y: d[(BUTCE, y)] for y in YONTEMLER}


def _ic(a, b, k):
    return a + (b - a) * k


# ---------------------------------------------------------------- yanlış alarm paneli
def yanlis_alarm_paneli(ax, t, cumleler, s, px, py, pw, ph, fs, alfa):
    """px,py,pw,ph: panel geometrisi; fs: yazı ölçeği."""
    if alfa <= 0.001:
        return
    kutu(ax, px, py, pw, ph, renk=R["panel"], alfa=0.92 * alfa, yaricap=22, z=1)
    ust = py + ph
    pad = 44 * fs
    metin(ax, px + pad, ust - 56 * fs, "Saatte yanlış alarm", boyut=34 * fs, kalin=True, ha="left",
          alfa=alfa, zorder=4)
    metin(ax, px + pad, ust - 104 * fs, f"Düzeltilmiş etiketler · {yuzde(BUTCE)} bütçe", boyut=24 * fs,
          renk=R["soluk"], ha="left", alfa=alfa, zorder=4)

    c0 = cumle_bas(cumleler, 0)
    dur0 = cumle_son(cumleler, 0) - c0
    maks = 16.0
    bar_g = pw - 2 * pad - 120 * fs
    satir_h = (ph - 260 * fs) / 3
    for i, y in enumerate(YONTEMLER):
        v = s[y]["yanlis_alarm_saat"]
        ry = ust - 200 * fs - i * satir_h
        a = belir(t, c0 + 0.2 + 0.25 * i, 0.5) * alfa
        k = cik(ara(t, c0 + 0.3 + 0.25 * i, c0 + 1.5 + 0.25 * i))
        metin(ax, px + pad, ry + 34 * fs, YONTEM_AD[y], boyut=26 * fs, ha="left", alfa=a, zorder=4)
        h = 34 * fs
        ax.add_patch(Rectangle((px + pad, ry - h / 2 - 8 * fs), bar_g * v / maks * k, h,
                               fc=YONTEM_RENK[y], ec="none", alpha=a, zorder=3))
        metin(ax, px + pad + bar_g * v / maks * k + 16 * fs, ry - 8 * fs, ondalik(v * k),
              boyut=30 * fs, kalin=True, ha="left", renk=YONTEM_RENK[y] if y != "sabit_esik" else R["yazi"],
              alfa=a, zorder=4)
    # Not: üçü de benzer
    a = belir(t, c0 + 0.55 * dur0, 0.6) * alfa
    vs = [s[y]["yanlis_alarm_saat"] for y in YONTEMLER]
    lo, hi = round(min(vs)), round(max(vs))
    metin(ax, px + pad, py + 50 * fs, f"Üçü de benzer: saatte ≈ {lo}–{hi}", boyut=26 * fs,
          renk=R["dikkat"], kalin=True, ha="left", alfa=a, zorder=4)


# ---------------------------------------------------------------- yakalama grafiği
GX0, GX1 = 690, 1860
GY0, GY1 = 170, 940
TABAN, TAVAN = 270, 740      # %0 ve %100


def yakalama_grafigi(ax, t, cumleler, s, alfa):
    if alfa <= 0.001:
        return
    c1, c2 = cumle_bas(cumleler, 1), cumle_bas(cumleler, 2)
    kutu(ax, GX0, GY0, GX1 - GX0, GY1 - GY0, renk=R["panel"], alfa=0.92 * alfa, yaricap=22, z=1)
    metin(ax, GX0 + 44, GY1 - 56, "Saldırı türüne göre yakalama oranı", boyut=34, kalin=True, ha="left",
          alfa=alfa, zorder=4)
    # açıklama (lejant)
    lx = GX0 + 44
    for y in YONTEMLER:
        ax.add_patch(Rectangle((lx, GY1 - 124), 26, 26, fc=YONTEM_RENK[y], ec="none", alpha=alfa,
                               zorder=4))
        metin(ax, lx + 38, GY1 - 111, YONTEM_AD[y], boyut=22, renk=R["soluk"], ha="left", alfa=alfa,
              zorder=4)
        lx += 70 + 13 * len(YONTEM_AD[y]) + 40

    # %0 / %50 / %100 kılavuz çizgileri
    for p in (0.0, 0.5, 1.0):
        yy = TABAN + (TAVAN - TABAN) * p
        cizgi(ax, [GX0 + 110, GX1 - 40], [yy, yy], renk=R["cizgi"], lw=1.5 if p else 2.5, alfa=alfa, z=1.5)
        metin(ax, GX0 + 96, yy, yuzde(p), boyut=20, renk=R["soluk"], ha="right", alfa=alfa, zorder=4)

    # grup vurgusu: c1'de Bot, c2'de DDoS
    gecis = yumusak(ara(t, c2 - 0.2, c2 + 0.5))
    agirlik = {"Bot": 1 - gecis, "DDoS": gecis, "PortScan": 0.0}
    alan_x0 = GX0 + 130
    gw = (GX1 - 50 - alan_x0) / 3
    bw, bosluk = 82, 14
    vurgu_x = alan_x0 + gw * (0 * (1 - gecis) + 1 * gecis)
    va = belir(t, c1 + 0.5, 0.5) * alfa
    kutu(ax, vurgu_x + 12, TABAN - 80, gw - 24, TAVAN - TABAN + 130, renk=R["panel2"], alfa=0.9 * va,
         yaricap=18, z=1.2)

    for gi, tur in enumerate(TURLER):
        gx = alan_x0 + gw * gi + gw / 2
        w = 0.35 + 0.65 * agirlik[tur]
        metin(ax, gx, TABAN - 40, tur, boyut=26, kalin=True, renk=R[tur], alfa=alfa * (0.55 + 0.45 * w),
              zorder=4)
        for bi, y in enumerate(YONTEMLER):
            v = s[y][tur]
            bx = gx + (bi - 1) * (bw + bosluk) - bw / 2
            t0 = c1 + 0.5 + 0.3 * gi + 0.12 * bi
            k = cik(ara(t, t0, t0 + 1.0))
            a = alfa * belir(t, t0, 0.3) * w
            h = (TAVAN - TABAN) * v * k
            ax.add_patch(Rectangle((bx, TABAN), bw, max(h, 0.0), fc=YONTEM_RENK[y], ec="none", alpha=a,
                                   zorder=3))
            metin(ax, bx + bw / 2, TABAN + h + 24, yuzde(v * k), boyut=20 + 6 * agirlik[tur], kalin=True,
                  renk=YONTEM_RENK[y] if y != "sabit_esik" else R["yazi"], alfa=a * ara(k, 0.1, 0.4),
                  zorder=4)


# ---------------------------------------------------------------- bulgu kartları
KART_Y, KART_H, KART_W = 210, 540, 780
KART_X = [140, 1000]


def _kart_tabani(ax, x, y, renk, a):
    kutu(ax, x, y, KART_W, KART_H, renk=R["panel"], kenar=renk, alfa=0.95 * a, yaricap=24, lw=2.5, z=1)
    ax.add_patch(Rectangle((x + 24, y + KART_H - 10), KART_W - 48, 6, fc=renk, ec="none", alpha=a, zorder=2))


def kart1(ax, t, s, a, dy):
    if a <= 0.001:
        return
    x, y = KART_X[0], KART_Y + dy
    _kart_tabani(ax, x, y, R["cihaz"], a)
    # simge + temsilî geçmiş serisi
    cihaz(ax, x + 110, y + 430, r=44, renk=R["Bot"], alfa=a, z=5)
    sx = np.linspace(x + 210, x + KART_W - 70, len(SERI1))
    sy = y + 380 + 110 * SERI1
    cizgi(ax, sx[:-5], sy[:-5], renk=R["normal"], lw=3, alfa=a, z=4)
    cizgi(ax, sx[-6:], sy[-6:], renk=R["alarm"], lw=3.5, alfa=a, z=4)
    metin(ax, x + 210, y + 365, "bilinen geçmiş", boyut=17, renk=R["soluk"], ha="left", alfa=a, zorder=4)
    metin(ax, x + KART_W - 70, y + 365, "değişim", boyut=17, renk=R["alarm"], ha="right", alfa=a, zorder=4)
    metin(ax, x + KART_W / 2, y + 290, "Bilinen cihazın davranışı değişirse", boyut=28, kalin=True,
          alfa=a, zorder=4)
    metin(ax, x + KART_W / 2, y + 205, "→ Cihaz bazlı IF güçlü", boyut=34, kalin=True, renk=R["cihaz"],
          alfa=a, zorder=4)
    metin(ax, x + KART_W / 2, y + 120,
          f"Bot: cihaz bazlı {yuzde(s['cihaz_bazli_if']['Bot'])} · ortak {yuzde(s['ortak_if']['Bot'])}"
          f" · sabit {yuzde(s['sabit_esik']['Bot'])}", boyut=22, renk=R["soluk"], alfa=a, zorder=4)
    metin(ax, x + KART_W - 24, y + 22, "temsilî görsel", boyut=13, renk=R["soluk"], ha="right",
          alfa=0.7 * a, zorder=4)


def kart2(ax, t, s, a, dy):
    if a <= 0.001:
        return
    x, y = KART_X[1], KART_Y + dy
    _kart_tabani(ax, x, y, R["sabit"], a)
    cihaz(ax, x + 110, y + 430, r=44, renk=R["DDoS"], tur="saldirgan", alfa=a, z=5)
    # geçmiş yok (kesikli) → ani hacim sıçraması
    x0, x1 = x + 210, x + KART_W - 70
    ax.plot([x0, x1 - 70], [y + 395, y + 395], color=R["soluk"], lw=2.5, ls=(0, (6, 6)), alpha=a, zorder=4)
    for i in range(4):
        hx = x1 - 60 + i * 16
        ax.add_patch(Rectangle((hx, y + 395), 11, 60 + 18 * i, fc=R["DDoS"], ec="none", alpha=a, zorder=4))
    metin(ax, x0, y + 365, "geçmiş yok (yeni adres)", boyut=17, renk=R["soluk"], ha="left", alfa=a, zorder=4)
    metin(ax, x1 + 4, y + 365, "hacim", boyut=17, renk=R["DDoS"], ha="right", alfa=a, zorder=4)
    metin(ax, x + KART_W / 2, y + 290, "Yeni adresten hacimsel saldırı", boyut=28, kalin=True,
          alfa=a, zorder=4)
    metin(ax, x + KART_W / 2, y + 205, "→ Sabit eşik güçlü", boyut=34, kalin=True, renk=R["yazi"],
          alfa=a, zorder=4)
    metin(ax, x + KART_W / 2, y + 120,
          f"DDoS: sabit {yuzde(s['sabit_esik']['DDoS'])} · ortak {yuzde(s['ortak_if']['DDoS'])}"
          f" · cihaz bazlı {yuzde(s['cihaz_bazli_if']['DDoS'])}", boyut=22, renk=R["soluk"], alfa=a,
          zorder=4)
    metin(ax, x + KART_W - 24, y + 22, "temsilî görsel", boyut=13, renk=R["soluk"], ha="right",
          alfa=0.7 * a, zorder=4)


# ---------------------------------------------------------------- sahne
def ciz(ax, t, T, cumleler, veri):
    s = _sonuclar(veri)
    c1, c3, c4 = cumle_bas(cumleler, 1), cumle_bas(cumleler, 3), cumle_bas(cumleler, 4)
    d3 = cumle_son(cumleler, 3) - c3

    # 1-3. cümleler: grafikler; 4. cümlede kaybolur
    a_graf = 1 - belir(t, c3 - 0.1, 0.6)
    k = yumusak(ara(t, c1 - 0.35, c1 + 0.55))           # yanlış alarm paneli sola küçülür
    px, py = _ic(360, 60, k), _ic(230, GY0, k)
    pw, ph = _ic(1200, 590, k), _ic(660, GY1 - GY0, k)
    fs = _ic(1.0, 0.8, k)
    yanlis_alarm_paneli(ax, t, cumleler, s, px, py, pw, ph, fs, a_graf * belir(t, 0.0, 0.5))
    yakalama_grafigi(ax, t, cumleler, s, a_graf * belir(t, c1 + 0.3, 0.5))

    # 4. cümle: iki bulgu kartı
    a1 = belir(t, c3 + 0.35, 0.6)
    kart1(ax, t, s, a1, -30 * (1 - cik(ara(t, c3 + 0.35, c3 + 1.1))))
    t2 = c3 + 0.5 * d3
    a2 = belir(t, t2, 0.6)
    kart2(ax, t, s, a2, -30 * (1 - cik(ara(t, t2, t2 + 0.75))))

    # üst satır: önce soru, 5. cümlede hipotez sonucu
    soru = belir(t, c3 + 0.35, 0.6) * (1 - belir(t, c4 - 0.2, 0.4))
    metin(ax, 960, 860, "Hangi yöntem neyi yakalıyor?", boyut=34, kalin=True, renk=R["soluk"], alfa=soru)
    ab = belir(t, c4, 0.6)
    if ab > 0.001:
        z = cik(ara(t, c4, c4 + 0.7))
        bw = 1100
        kutu(ax, 960 - bw / 2, 810 + 12 * (1 - z), bw, 120, renk=R["panel2"], kenar=R["dikkat"],
             alfa=0.95 * ab, yaricap=20, lw=3, z=5)
        metin(ax, 960, 890 + 12 * (1 - z), "Hipotez bu biçimiyle desteklenmedi", boyut=36, kalin=True,
              renk=R["dikkat"], alfa=ab, zorder=6)
        d4 = cumle_son(cumleler, 4) - c4
        metin(ax, 960, 840 + 12 * (1 - z), "ama her yöntem farklı bir sapma türünde güçlü", boyut=24,
              renk=R["yazi"], alfa=ab * belir(t, c4 + 0.45 * d4, 0.6), zorder=6)
