"""Ağ Gözlem uygulaması: gerçek ekran görüntüleri gölgeli bir kartta, Ken Burns
yakınlaştırmaları (harita → alarm düğümleri, sonra 'Gözlenen sapmalar' paneli).

Ekran görüntüleri 1600 x 956 px'tir; görüntü koordinatları (u, v) sol üstten.
Görünür bölge her karede tam sayı sınırlarla kırpılır ve extent ile alt piksel
hassasiyetinde yerleştirilir (kayma sırasında titreme olmaz).
"""
import math
from functools import lru_cache
from datetime import datetime, timezone

import numpy as np
from PIL import Image

from ortak import (R, VARLIK, _resim_oku, ara, belir, cik, cumle_bas, cumle_son, daire, kutu,
                   metin, yumusak, zipla)

# ---------------------------------------------------------------- görseller
IW, IH = 1600, 956
ORAN = IW / IH


def _yukle(ad):
    img = _resim_oku(str(VARLIK / ad))
    if img.dtype != np.uint8:
        img = (np.clip(img, 0, 1) * 255).astype(np.uint8)
    return np.ascontiguousarray(img)


P_BOT = Image.fromarray(_yukle("uygulama_bot.png")).convert("RGBA")
P_DDOS = Image.fromarray(_yukle("uygulama_ddos.png")).convert("RGBA")

# Ekrandaki pencere (kart) yeri
VX, VY, VW = 80, 190, 1250
VH = VW / ORAN                       # ≈ 747
SAG_X = VX + VW + 50                 # sağ bilgi sütunu (≈1380 … 1860)

# Görünümler: (merkez_u, merkez_v, genişlik)
G_TAM = (800, 478, 1600)
G_KB = (800, 478, 1500)                # açılışta hafif yakınlaşma
G_HARITA = (735, 495, 900)             # ağ haritası
G_HARITA2 = (745, 490, 860)            # harita üstünde yavaş kayma
# 'Gözlenen sapmalar' paneli: büyütme en çok ~1,7 kat (bulanıklık olmasın); panel sağ
# altta kalır, solundaki/üstündeki bölge karartılarak panel öne çıkarılır.
G_PANEL = (1220, 729, 760)
G_PANEL2 = (1230, 735, 740)
PANEL_U, PANEL_V = 1150, 688           # panelin sol ve üst kenarı (görüntü pikseli)

# DDoS anı görüntüsünde alarm (kırmızı) düğümler ve seçilen cihaz (172.16.0.1)
ALARM_DUGUM = [(392, 475), (607, 568)]
SECILI = (973, 433)
# 'Gözlenen sapmalar' satırları (u0, v0, u1, v1)
SATIRLAR = [(1156, 750, 1594, 800), (1156, 801, 1594, 851), (1156, 852, 1594, 902)]


def _ara_gorunum(a, b, x):
    x = yumusak(x)
    # genişliği logaritmik ara (yakınlaşma hızı eşit hissedilir)
    w = math.exp(math.log(a[2]) * (1 - x) + math.log(b[2]) * x)
    return (a[0] + (b[0] - a[0]) * x, a[1] + (b[1] - a[1]) * x, w)


def _kirp(g):
    """Görünümü görüntü sınırları içine al."""
    cx, cy, w = g
    w = min(w, IW)
    h = w / ORAN
    cx = min(max(cx, w / 2), IW - w / 2)
    cy = min(max(cy, h / 2), IH - h / 2)
    return cx, cy, w


def _gorunum(t, c):
    c1, c2 = cumle_bas(c, 1), cumle_bas(c, 2)
    s2 = cumle_son(c, 2)
    if t < c1 + 0.3:
        g = _ara_gorunum(G_TAM, G_KB, ara(t, 0.3, c1 + 0.3))
    elif t < c1 + 1.9:
        g = _ara_gorunum(G_KB, G_HARITA, ara(t, c1 + 0.3, c1 + 1.9))
    elif t < c2 + 1.3:
        g = _ara_gorunum(G_HARITA, G_HARITA2, ara(t, c1 + 1.9, c2 + 1.3))
    elif t < c2 + 3.0:
        g = _ara_gorunum(G_HARITA2, G_PANEL, ara(t, c2 + 1.3, c2 + 3.0))
    else:
        g = _ara_gorunum(G_PANEL, G_PANEL2, ara(t, c2 + 3.0, s2 + 1.2))
    return _kirp(g)


class _Donusum:
    def __init__(self, g, x, y, w, h):
        cx, cy, gw = g
        gh = gw / ORAN
        self.u0, self.v0 = cx - gw / 2, cy - gh / 2
        self.s = w / gw
        self.x, self.y, self.w, self.h = x, y, w, h

    def ekran(self, u, v):
        return self.x + (u - self.u0) * self.s, self.y + self.h - (v - self.v0) * self.s


@lru_cache(maxsize=8)
def _kose_maskesi(W, H, r=16):
    """Yuvarlak köşeler için alfa maskesi (H x W, 0–255)."""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32) + 0.5
    cx = np.clip(xx, r, W - r)
    cy = np.clip(yy, r, H - r)
    uz = np.hypot(xx - cx, yy - cy)
    return (np.clip(r + 0.5 - uz, 0, 1) * 255).astype(np.uint8)


def _goruntu_ciz(ax, d, gecis, alfa, karart=0.0):
    """Görünür bölgeyi PIL ile tam ekran pikseline yeniden örnekle (alt piksel kutu) ve
    tek bir imshow ile çiz; çapraz geçiş de burada harmanlanır."""
    if alfa <= 0.001:
        return
    X0, Y0 = int(round(d.x)), int(round(d.y))
    W, H = int(round(d.w)), int(round(d.h))
    ul = d.u0 + (X0 - d.x) / d.s
    ur = d.u0 + (X0 + W - d.x) / d.s
    vt = d.v0 + (d.y + d.h - (Y0 + H)) / d.s
    vb = d.v0 + (d.y + d.h - Y0) / d.s
    kutu_ = (max(ul, 0.0), max(vt, 0.0), min(ur, IW), min(vb, IH))

    def ornek(p):
        return p.resize((W, H), Image.BILINEAR, box=kutu_, reducing_gap=None)

    if gecis <= 0:
        im = ornek(P_BOT)
    elif gecis >= 1:
        im = ornek(P_DDOS)
    else:
        im = Image.blend(ornek(P_BOT), ornek(P_DDOS), gecis)
    a = np.array(im)
    # geçiş ortasında hafif kararma (çift görüntü hissini bastırır)
    kat = np.ones((H, W), np.float32) if (0 < gecis < 1 or karart > 0.001) else None
    if 0 < gecis < 1:
        kat *= 1 - 0.55 * math.sin(math.pi * gecis)
    if karart > 0.001:
        us = ul + (np.arange(W) + 0.5) * (ur - ul) / W
        vs = vt + (np.arange(H) + 0.5) * (vb - vt) / H
        dis = (us[None, :] < PANEL_U) | (vs[:, None] < PANEL_V)
        kat[dis] *= 1 - 0.6 * karart
    if kat is not None:
        a[:, :, :3] = (a[:, :, :3] * kat[:, :, None]).astype(np.uint8)
    a[:, :, 3] = np.minimum(a[:, :, 3], _kose_maskesi(W, H))
    ax.imshow(a, extent=(X0, X0 + W, Y0, Y0 + H), alpha=alfa if alfa < 0.999 else None, zorder=5,
              interpolation="nearest", aspect="auto")


def _halka(ax, x, y, r, renk, faz, alfa):
    daire(ax, x, y, r * (1 + 0.9 * faz), "none", kenar=renk, alfa=alfa * (1 - faz), lw=3.5, z=8)
    daire(ax, x, y, r, "none", kenar=renk, alfa=alfa, lw=4, z=8)


# ---------------------------------------------------------------- veri
def _veri_metinleri(veri):
    m = veri["uygulama"]["meta"]

    def saat(e):
        return datetime.fromtimestamp(e + m["utc_fark_sn"], tz=timezone.utc).strftime("%H:%M")

    gun = m["gun"].split(" (")[0]
    p99 = veri["uygulama"]["taban"]["_genel"]["p99"]
    oz = m["ozellikler"]
    i = oz.index("Bağlantı sayısı")
    return {
        "gun": gun,
        "saat": f"{saat(m['baslangic'])} – {saat(m['bitis'])}",
        "oz_sayi": len(oz),
        "bag_p99": f"{p99[i]:,.0f}".replace(",", "."),
        "pencere": m["pencere_sn"],
    }


# ---------------------------------------------------------------- sağ sütun
def _cip(ax, x, y, s, renk, alfa, dolu=False, boyut=20, g=None):
    g = g or (22 + 12.5 * len(s))
    kutu(ax, x, y - 22, g, 44, renk=renk if dolu else R["panel2"], kenar=renk, alfa=alfa,
         yaricap=12, lw=2, z=6)
    metin(ax, x + g / 2, y, s, boyut=boyut, kalin=dolu, alfa=alfa,
          renk="white" if dolu else R["yazi"], zorder=7)
    return g


def _nokta_satir(ax, x, y, renk, s, alfa):
    daire(ax, x + 10, y, 10, renk, kenar="none", alfa=alfa, z=7)
    metin(ax, x + 34, y, s, boyut=21, ha="left", alfa=alfa, zorder=7)


def _sag_sutun(ax, t, c, vm):
    c1, c2 = cumle_bas(c, 1), cumle_bas(c, 2)
    x = SAG_X
    ust = VY + VH - 10

    # Cümle 1: uygulama tanıtımı
    a = belir(t, 0.6, 0.6) * (1 - belir(t, c1 - 0.35, 0.35))
    if a > 0.001:
        k = cik(ara(t, 0.6, 1.3))
        dx = 30 * (1 - k)
        metin(ax, x + dx, ust - 30, "Ağ Gözlem", boyut=40, kalin=True, ha="left", alfa=a)
        metin(ax, x + dx, ust - 82, "macOS uygulaması", boyut=26, ha="left", renk=R["vurgu"], alfa=a)
        metin(ax, x, ust - 160, "Üç sekme:", boyut=21, ha="left", renk=R["soluk"], alfa=a)
        for j, s in enumerate(["Canlı izleme", "Deney sonuçları", "Nasıl çalışır?"]):
            aj = a * belir(t, 1.4 + 0.35 * j, 0.45)
            _cip(ax, x + 12 * (1 - aj), ust - 215 - 62 * j, s, R["vurgu"], aj, dolu=(j == 0), boyut=21,
                 g=250)
        a2 = a * belir(t, 2.8, 0.5)
        metin(ax, x, ust - 450, "Bütün süreç tek\npencerede izlenir.", boyut=22, ha="left",
              renk=R["soluk"], alfa=a2, linespacing=1.35)

    # Cümle 2: hızlandırılmış Cuma + alarm rengi
    a = belir(t, c1 + 0.1, 0.5) * (1 - belir(t, c2 - 0.5, 0.35))
    if a > 0.001:
        metin(ax, x, ust - 30, "Cuma yeniden oynatılır", boyut=30, kalin=True, ha="left", alfa=a)
        metin(ax, x, ust - 76, f"{vm['gun']} · {vm['saat']}", boyut=20, ha="left",
              renk=R["soluk"], alfa=a)
        metin(ax, x, ust - 136, "Oynatma hızı", boyut=21, ha="left", renk=R["soluk"], alfa=a)
        xx = x
        for j, s in enumerate(["1×", "10×", "60×", "300×"]):
            aj = a * belir(t, c1 + 0.5 + 0.18 * j, 0.4)
            xx += _cip(ax, xx, ust - 186, s, R["vurgu"], aj, dolu=(s == "60×"), boyut=20, g=94) + 14
        a2 = a * belir(t, c1 + 2.0, 0.5)
        metin(ax, x, ust - 270, "Haritadaki renkler", boyut=21, ha="left", renk=R["soluk"], alfa=a2)
        for j, (renk, s) in enumerate([(R["normal"], "Olağan"), (R["dikkat"], "Olağan dışına yakın"),
                                       (R["alarm"], "Alarm")]):
            aj = a * belir(t, c1 + 2.2 + 0.3 * j, 0.4)
            _nokta_satir(ax, x, ust - 318 - 48 * j, renk, s, aj)
        a3 = a * belir(t, c1 + 3.4, 0.5)
        metin(ax, x, ust - 490, f"Her nokta bir cihazın\n{vm['pencere']} saniyelik penceresi.",
              boyut=20, ha="left", renk=R["soluk"], alfa=a3, linespacing=1.35)

    # Cümle 3: seçili cihaz ve sapmalar
    a = belir(t, c2 - 0.15, 0.45)
    if a > 0.001:
        metin(ax, x, ust - 30, "Gözlenen sapmalar", boyut=30, kalin=True, ha="left", alfa=a)
        metin(ax, x, ust - 76, "Seçilen cihaz: 172.16.0.1", boyut=21, ha="left", renk=R["vurgu"],
              alfa=a)
        a2 = a * belir(t, c2 + 0.9, 0.5)
        metin(ax, x, ust - 160,
              f"{vm['oz_sayi']} özelliğin her biri\nnormal üst sınırla (p99)\nkarşılaştırılır.",
              boyut=22, ha="left", alfa=a2, linespacing=1.35)
        a3 = a * belir(t, c2 + 3.3, 0.5)
        kutu(ax, x - 4, ust - 410, 470, 120, renk=R["panel"], kenar=R["alarm"], alfa=a3, yaricap=14,
             lw=2, z=6)
        metin(ax, x + 18, ust - 322, "Örnek: bağlantı sayısı", boyut=20, ha="left", renk=R["soluk"],
              alfa=a3, zorder=7)
        metin(ax, x + 18, ust - 370, f"normal üst sınır {vm['bag_p99']}", boyut=22, ha="left",
              kalin=True, alfa=a3, zorder=7)
        a4 = a * belir(t, c2 + 4.2, 0.5)
        metin(ax, x, ust - 480, "Çubuk ne kadar uzunsa,\nsapma o kadar büyük.", boyut=20, ha="left",
              renk=R["soluk"], alfa=a4, linespacing=1.35)


# ---------------------------------------------------------------- ana
def ciz(ax, t, T, cumleler, veri):
    c = cumleler
    c1, c2 = cumle_bas(c, 1), cumle_bas(c, 2)
    vm = _veri_metinleri_onbellek(veri)

    # Kart belirişi (hafif büyüyerek)
    a_kart = belir(t, 0.05, 0.6)
    k = 0.94 + 0.06 * zipla(ara(t, 0.05, 0.75))
    w, h = VW * k, VH * k
    x, y = VX + (VW - w) / 2, VY + (VH - h) / 2

    # Gölge
    for j, (d, al) in enumerate([(26, 0.10), (16, 0.14), (8, 0.20)]):
        kutu(ax, x - d + 6, y - d - 10, w + 2 * d - 12, h + 2 * d, renk="#000000", alfa=al * a_kart,
             yaricap=22 + d, z=2)
    cerceve = kutu(ax, x, y, w, h, renk="#1e1e1e", kenar=R["cizgi"], alfa=a_kart, yaricap=16, lw=1.5,
                   z=3)
    if cerceve is None:
        return

    g = _gorunum(t, c)
    d = _Donusum(g, x, y, w, h)

    # Bot görüntüsü → DDoS anı görüntüsü (çapraz geçiş)
    gecis = yumusak(ara(t, c1 - 0.15, c1 + 0.4))
    karart = belir(t, c2 + 2.0, 0.9)
    _goruntu_ciz(ax, d, gecis, a_kart, karart)
    # ince kenar üstte
    kutu(ax, x, y, w, h, renk="none", kenar="#3d4a5c", alfa=a_kart, yaricap=16, lw=1.5, z=9)

    # Cümle 2: alarm düğümleri etrafında halka
    a_h = belir(t, c1 + 1.8, 0.5) * (1 - belir(t, c2 + 1.3, 0.4))
    if a_h > 0.001:
        for j, (u, v) in enumerate(ALARM_DUGUM):
            sx, sy = d.ekran(u, v)
            faz = ((t - c1 - 1.8 + 0.4 * j) % 1.4) / 1.4
            _halka(ax, sx, sy, 34 * d.s, R["alarm"], faz, a_h)

    # Cümle 3: cihaz seçimi (mavi halka) → sapmalar paneli
    a_s = belir(t, c2 + 0.2, 0.4) * (1 - belir(t, c2 + 1.4, 0.4))
    if a_s > 0.001:
        sx, sy = d.ekran(*SECILI)
        r = 33 * d.s * (0.8 + 0.2 * zipla(ara(t, c2 + 0.2, c2 + 0.7)))
        daire(ax, sx, sy, r, "none", kenar=R["vurgu"], alfa=a_s, lw=5, z=8)
        tik = belir(t, c2 + 0.5, 0.25)
        daire(ax, sx + 30 * d.s, sy + 28 * d.s, 12 * (0.6 + 0.4 * tik), "white", kenar=R["vurgu"], alfa=a_s * tik,
              lw=3, z=10)
    for j, (u0, v0, u1, v1) in enumerate(SATIRLAR):
        aj = belir(t, c2 + 3.2 + 0.35 * j, 0.45)
        if aj > 0.001:
            x0, y1 = d.ekran(u0, v0)
            x1, y0 = d.ekran(u1, v1)
            x0, x1 = max(x0 - 4, x + 8), min(x1 + 4, x + w - 8)
            kutu(ax, x0, y0 + 2, x1 - x0, y1 - y0 - 4, renk="none", kenar=R["alarm"],
                 alfa=aj * 0.9, yaricap=10, lw=3, z=8)

    _sag_sutun(ax, t, c, vm)


_ONBELLEK = {}


def _veri_metinleri_onbellek(veri):
    k = id(veri)
    if k not in _ONBELLEK:
        _ONBELLEK[k] = _veri_metinleri(veri)
    return _ONBELLEK[k]
