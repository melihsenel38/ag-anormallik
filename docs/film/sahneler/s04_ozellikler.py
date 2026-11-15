"""Cihaz × 30 saniye özellikleri.

Gerçek veri: 192.168.10.25 (macOS istemci) cihazının Cuma günü ardışık 8 penceresi
(veri['uygulama']['pencereler'], meta.ozellikler, taban[ip].p99).

1. cümle: cihazın zaman çizgisi (ekranın ortasında); bağlantılar noktalar halinde akar, çizgi 30 sn'lik
   dilimlere bölünür.
2. cümle: zaman çizgisi yukarı kayar; bir dilim büyüyüp 13 özelliklik bir karta dönüşür (değer çubuklarıyla).
3. cümle: kart bir tablo satırına küçülür (içerik satıra çapraz geçer); diğer pencereler de satır olarak
   alt alta dizilir.
"""
from datetime import datetime, timezone
from functools import lru_cache

import numpy as np
from matplotlib.artist import Artist
from matplotlib.collections import LineCollection, PolyCollection
from matplotlib.patches import Rectangle

from ortak import (R, ara, belir, cihaz, cik, cizgi, cumle_bas, cumle_son, kutu, metin, yukle_veri,
                   yumusak)

CIHAZ_IP = "192.168.10.25"
BAS_SAAT = "11:36:30"        # seçilen 8 pencerenin ilki (yerel saat)
N = 8                        # zaman çizgisindeki pencere sayısı
SECILI = 1                   # karta dönüşen pencere

KISA = ["Bağlantı\nsayısı", "Farklı\nhedef IP", "Farklı\nhedef port", "Gönderilen\nbayt",
        "Alınan\nbayt", "Paket\nsayısı", "Ort.\nsüre (s)", "Medyan\nsüre (s)", "En uzun\nbağl. (s)",
        "TCP\nbaşarısız", "UDP\nyanıtsız", "Ort.\naralık (s)", "Aralık\nstd (s)"]

# zaman çizgisi geometrisi: 1. cümlede ortada (TL_Y_ORTA), 2. cümle başında yukarı (TL_Y) kayar
TL_X0, TL_X1, TL_Y = 270, 1830, 830
TL_Y_ORTA = 590
WG = (TL_X1 - TL_X0) / N
# kart geometrisi
KX, KY, KG, KH = 250, 170, 1420, 500
# tablo geometrisi
TB_X0, TB_SAAT_G = 60, 128
TB_SUT = (1860 - TB_X0 - TB_SAAT_G) / 13
TB_UST = 590                 # ilk satırın üst kenarı
TB_SH = 47                   # satır yüksekliği
TB_BASLIK_Y = 628


@lru_cache(maxsize=1)
def _hassasiyet():
    """Süre/aralık sütunlarında sütun başına sabit ondalık sayısı (8 pencerenin en büyüğüne göre)."""
    oz = _hazirla()["oz"]
    return {j: (3 if oz[:, j].max() < 1 else 2 if oz[:, j].max() < 1000 else 1) for j in (6, 7, 8, 11, 12)}


def _sayi(v, k):
    """Türkçe biçim: binlik nokta, ondalık virgül, oranlar başta % ile; sütunda sabit hassasiyet."""
    if k in (9, 10):
        return f"%{int(round(v * 100))}"
    if k <= 5:
        return f"{int(round(v)):,}".replace(",", ".")
    s = f"{v:,.{_hassasiyet()[k]}f}"
    return s.replace(",", "_").replace(".", ",").replace("_", ".")


@lru_cache(maxsize=1)
def _hazirla():
    v = yukle_veri()["uygulama"]
    m, p = v["meta"], v["pencereler"]
    assert len(m["ozellikler"]) == len(KISA) == 13
    ci = next(i for i, c in enumerate(v["cihazlar"]) if c["ip"] == CIHAZ_IP)

    def yerel(ts):
        return datetime.fromtimestamp(m["baslangic"] + ts + m["utc_fark_sn"], tz=timezone.utc)

    idx = sorted((i for i, c in enumerate(p["cihaz"]) if c == ci), key=lambda i: p["t"][i])
    bas = next(k for k, i in enumerate(idx) if yerel(p["t"][i]).strftime("%H:%M:%S") == BAS_SAAT)
    sec = idx[bas:bas + N]
    t0 = p["t"][sec[0]]
    assert [p["t"][i] - t0 for i in sec] == [m["pencere_sn"] * k for k in range(N)]

    oz = np.array([p["oz"][i] for i in sec], dtype=float)
    p99 = np.array(v["taban"][CIHAZ_IP]["p99"], dtype=float)
    oran = np.clip(np.divide(oz, p99, out=np.zeros_like(oz), where=p99 > 0), 0, 1)
    saatler = [yerel(p["t"][i]).strftime("%H:%M:%S") for i in sec]
    bitis = yerel(p["t"][sec[-1]] + m["pencere_sn"]).strftime("%H:%M:%S")

    # bağlantı noktaları: her penceredeki GERÇEK bağlantı sayısı kadar nokta; konumlar temsilî.
    # dys: çizgiye göre dikey sapma (çizgi kaydığı için mutlak y her karede eklenir)
    rng = np.random.default_rng(42)
    xs, dys, pen = [], [], []
    for k in range(N):
        n = int(oz[k, 0])
        xs.extend(TL_X0 + WG * k + WG * (0.08 + 0.84 * np.sort(rng.random(n))))
        dys.extend(rng.uniform(-38, 38, n))
        pen.extend([k] * n)
    rol = next(c["rol"] for c in v["cihazlar"] if c["ip"] == CIHAZ_IP)
    return {"ad": m["ozellikler"], "oz": oz, "oran": oran, "saat": saatler, "bitis": bitis,
            "xs": np.array(xs), "dys": np.array(dys), "pen": np.array(pen), "rol": rol,
            "pencere_sn": m["pencere_sn"]}


# ---------------------------------------------------------------- önceden çizilmiş yazı görselleri
# Çok sayıda yazı her karede yeniden dizilirse kare süresi uzar. Tablo satırları, başlıklar, saat
# etiketleri ve kart satırları BİR KEZ uint8 görsele çizilir; her karede yalnızca imshow(alpha=…) ile
# yerleştirilir (kare başına büyük dizi kurulmaz).
def _gorsel(w, h, zemin, ciz_fn):
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure
    fig = Figure(figsize=(w / 100, h / 100), dpi=100, facecolor=zemin)
    FigureCanvasAgg(fig)
    a2 = fig.add_axes([0, 0, 1, 1])
    a2.set_xlim(0, w)
    a2.set_ylim(0, h)
    a2.axis("off")
    ciz_fn(a2)
    fig.canvas.draw()
    return np.asarray(fig.canvas.buffer_rgba())[:, :, :3].copy()


def _yazi_gorseli(w, h, renk, ciz_fn):
    """Saydam zeminli, tek renkli yazı görseli (uint8 RGBA): beyaz-üstü-siyah çizim alfa maskesi olur."""
    maske = _gorsel(w, h, "black", ciz_fn)[:, :, 0]
    rgba = np.empty((h, w, 4), dtype=np.uint8)
    rgba[:, :, :3] = np.array(_rgb(renk)) * 255
    rgba[:, :, 3] = maske
    return _alttan(rgba)


def _alttan(rgba):
    """Görseli doğrudan çizime hazırlar: uint8 RGBA, satırlar alttan yukarı, bitişik bellek."""
    return np.ascontiguousarray(rgba[::-1])


class _HazirGorsel(Artist):
    """Önceden hazırlanmış piksel görselini yeniden örneklemeden (renderer.draw_image) koyar.
    imshow her karede görseli float'a çevirip yeniden örnekler (büyük görselde ~30 ms); bu ~1 ms."""

    def __init__(self, img, x, y):
        super().__init__()
        self._img, self._x, self._y = img, x, y

    def draw(self, renderer):
        if not self.get_visible():
            return
        px, py = self.axes.transData.transform((self._x, self._y))
        gc = renderer.new_gc()
        renderer.draw_image(gc, int(round(px)), int(round(py)), self._img)
        gc.restore()


def _yerlestir(ax, img, x, y, alfa, z, kirp=None):
    """img: _alttan() ile hazırlanmış görsel; (x, y) sol alt köşe. kirp verilirse imshow (kırpmalı) yolu."""
    if alfa <= 0.001:
        return None
    h, w = img.shape[:2]
    if kirp is not None:
        im = ax.imshow(img[::-1], extent=(x, x + w, y, y + h), alpha=min(alfa, 1.0), zorder=z,
                       interpolation="nearest", aspect="auto")
        im.set_clip_path(kirp)
        return im
    if alfa < 0.999:
        img = img.copy()
        img[:, :, 3] = (img[:, :, 3] * alfa).astype(np.uint8)
    sanat = _HazirGorsel(img, x, y)
    sanat.set_zorder(z)
    ax.add_artist(sanat)
    return sanat


SATIR_KIRP = 10  # yuvarlak köşelere değmemek için satır görselinin yandan kırpılması


@lru_cache(maxsize=None)
def _satir_gorseli(k):
    d = _hazirla()
    x, _, g, h = _satir_kutusu(k)
    w = int(g - 2 * SATIR_KIRP)
    h = int(h)
    zemin = R["panel2"] if k == SECILI else R["panel"]

    def f(a2):
        x0 = TB_X0 + SATIR_KIRP
        for j in range(13):
            cx = TB_X0 + TB_SAAT_G + TB_SUT * j - x0
            o = d["oran"][k, j]
            if o > 0.02:
                a2.add_patch(Rectangle((cx + 6, 4), TB_SUT - 12, h - 8, fc=R["vurgu"], ec="none",
                                       alpha=0.12 + 0.5 * o))
            a2.text(cx + TB_SUT / 2, h / 2, _sayi(d["oz"][k, j], j), fontsize=20, color=R["yazi"],
                    ha="center", va="center")
        a2.text(TB_X0 + TB_SAAT_G / 2 - x0, h / 2, d["saat"][k], fontsize=20, color=R["soluk"],
                ha="center", va="center")
    rgb = _gorsel(w, h, zemin, f)
    return _alttan(np.dstack([rgb, np.full(rgb.shape[:2], 255, np.uint8)]))


@lru_cache(maxsize=1)
def _baslik_gorseli():
    w, h = 1860 - TB_X0, 64

    def f(a2):
        a2.text(TB_SAAT_G / 2, h / 2, "Saat", fontsize=19, fontweight="bold", color="white",
                ha="center", va="center")
        for j, s in enumerate(KISA):
            a2.text(TB_SAAT_G + TB_SUT * (j + 0.5), h / 2, s, fontsize=17, color="white",
                    ha="center", va="center", linespacing=1.05)
    return _yazi_gorseli(w, h, R["soluk"], f)


@lru_cache(maxsize=1)
def _saat_seridi():
    d = _hazirla()
    w, h = TL_X1 - TL_X0, 40

    def f(a2):
        for k in range(N):
            a2.text(WG * (k + 0.5), h / 2, d["saat"][k], fontsize=20, color="white", ha="center",
                    va="center")
    return _yazi_gorseli(w, h, R["soluk"], f)


KART_SATIR_G, KART_SATIR_H = 680, 50


@lru_cache(maxsize=None)
def _kart_satir_gorseli(k):
    d = _hazirla()

    def f(a2):
        a2.text(0, KART_SATIR_H / 2, d["ad"][k], fontsize=20, color="white", ha="left", va="center")
        a2.text(660, KART_SATIR_H / 2, _sayi(d["oz"][SECILI, k], k), fontsize=21, fontweight="bold",
                color="white", ha="right", va="center")
    return _yazi_gorseli(KART_SATIR_G, KART_SATIR_H, R["yazi"], f)


def _karisim(a, b, x):
    return a + (b - a) * x


def _renk_karisim(a, b, x):
    return tuple(_karisim(p, q, x) for p, q in zip(_rgb(a), _rgb(b)))


def _satir_kutusu(r):
    """Tablodaki r. satırın (x, y, g, h) dikdörtgeni."""
    y = TB_UST - (r + 1) * TB_SH
    return TB_X0, y + 3, 1860 - TB_X0, TB_SH - 6


@lru_cache(maxsize=8)
def _rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def ciz(ax, t, T, cumleler, veri):
    d = _hazirla()
    c0, c1, c2 = (cumle_bas(cumleler, i) for i in range(3))
    s0, s1 = cumle_son(cumleler, 0), cumle_son(cumleler, 1)

    # ---------------------------------------------------------------- zaman çizgisi
    # 1. cümlede ortada; 2. cümle başlarken kart için yukarı kayar
    Y = _karisim(TL_Y_ORTA, TL_Y, yumusak(ara(t, c1 - 0.15, c1 + 0.55)))
    a_tl = belir(t, 0.25, 0.6)
    cihaz(ax, 150, Y, r=40, renk=R["normal"], alfa=a_tl)
    metin(ax, 150, Y - 72, CIHAZ_IP, boyut=20, renk=R["yazi"], kalin=True, alfa=a_tl)
    metin(ax, 150, Y - 102, "macOS istemci", boyut=20, renk=R["soluk"], alfa=a_tl)
    uz = yumusak(ara(t, 0.3, c0 + 0.6))
    cizgi(ax, [TL_X0, TL_X0 + (TL_X1 - TL_X0) * uz], [Y, Y], renk=R["cizgi"], lw=3, alfa=a_tl, z=1)
    if uz > 0.98:
        ax.annotate("", xy=(TL_X1 + 22, Y), xytext=(TL_X1 - 4, Y),
                    arrowprops=dict(arrowstyle="-|>", color=R["cizgi"], lw=3), alpha=a_tl)
    metin(ax, TL_X1, Y + 100, "zaman →", boyut=20, renk=R["soluk"], ha="right", alfa=a_tl * 0.9)

    # bağlantı noktaları süpürme ile belirir
    supur = TL_X0 + (TL_X1 - TL_X0 + 60) * yumusak(ara(t, 0.5, c0 + 0.5 * (s0 - c0)))
    gor = d["xs"] <= supur
    if gor.any():
        renkler = np.zeros((gor.sum(), 4))
        renkler[:] = (0x5b / 255, 0x8f / 255, 0xd6 / 255, 0.9)
        # henüz yeni beliren noktalar yumuşak gelsin
        yeni = np.clip((supur - d["xs"][gor]) / 60, 0, 1)
        renkler[:, 3] = 0.9 * yeni
        # seçili pencere dışı noktalar kart/tablo sırasında biraz söner
        son = 1 - 0.45 * belir(t, c1, 0.6) * (1 - belir(t, c2 + 0.3, 0.8))
        renkler[d["pen"][gor] != SECILI, 3] *= son
        ax.scatter(d["xs"][gor], Y + d["dys"][gor], s=70, c=renkler, edgecolors="none", zorder=4)
    # not: çizginin altında, saat etiketlerinin altında; kart gelirken söner (kalabalık olmasın)
    metin(ax, TL_X0, Y - 132, "her nokta bir bağlantı (gerçek sayılar, konumlar temsilî)", boyut=18,
          renk=R["soluk"], ha="left", alfa=a_tl * 0.8 * belir(t, 1.0, 0.6) * (1 - belir(t, c1, 0.4)))

    # 30 sn'lik bölmeler: soldan sağa düşen kesikli çizgiler + saat etiketleri
    b_bas, b_son = c0 + 0.45 * (s0 - c0), s0 - 0.1

    def b_an(k):
        return b_bas + (b_son - b_bas) * k / (N + 1)

    seg = []
    for k in range(N + 1):
        a = cik(ara(t, b_an(k), b_an(k) + 0.35))
        if a > 0:
            x = TL_X0 + WG * k
            seg.append([(x, Y - 62), (x, Y - 62 + 124 * a)])
    if seg:
        ax.add_collection(LineCollection(seg, colors=R["soluk"], linewidths=2, linestyles=(0, (5, 4)),
                                         alpha=0.85, zorder=3))
    if t >= b_an(N) + 0.4:
        # hepsi belirdikten sonra tek görsel (kare süresi için)
        _yerlestir(ax, _saat_seridi(), TL_X0, Y - 88 - 20, a_tl, 3)
    else:
        for k in range(N):
            a = belir(t, b_an(k + 1), 0.4)
            metin(ax, TL_X0 + WG * (k + 0.5), Y - 88, d["saat"][k], boyut=20, renk=R["soluk"], alfa=a)
    # "30 sn" köşeli ayracı ilk pencerenin üstünde; ilk pencere kapanır kapanmaz ("otuz saniyelik")
    a = belir(t, b_an(1) + 0.2, 0.5) * (1 - belir(t, c1, 0.5))
    if a > 0:
        xa, xb, yy = TL_X0 + 8, TL_X0 + WG - 8, Y + 54
        cizgi(ax, [xa, xa, xb, xb], [yy - 10, yy, yy, yy - 10], renk=R["dikkat"], lw=2.5, alfa=a)
        metin(ax, (xa + xb) / 2, yy + 24, f"{d['pencere_sn']} sn", boyut=22, kalin=True, renk=R["dikkat"],
              alfa=a)

    # seçili pencere vurgusu (2. cümleden itibaren)
    a_vur = belir(t, c1, 0.5) * (1 - belir(t, c2 + 0.3, 0.6))
    kutu(ax, TL_X0 + WG * SECILI + 4, Y - 60, WG - 8, 120, renk=R["vurgu"], kenar=R["vurgu"],
         alfa=0.16 * a_vur, yaricap=10, lw=0, z=2)
    kutu(ax, TL_X0 + WG * SECILI + 4, Y - 60, WG - 8, 120, renk="none", kenar=R["vurgu"],
         alfa=a_vur, yaricap=10, lw=2.5, z=2)

    # 3. cümlede pencereler sırayla tabloya iner: aktif pencere çerçevelenir
    for k in range(N):
        a = _satir_alfa(t, k, c2)
        parla = a * (1 - belir(t, c2 + 0.7 + 0.2 * k + 0.45, 0.5))
        if parla > 0.01:
            kutu(ax, TL_X0 + WG * k + 4, Y - 60, WG - 8, 120, renk="none", kenar=R["normal"],
                 alfa=parla, yaricap=10, lw=2.5, z=2)

    # ---------------------------------------------------------------- kart (2. cümle)
    _kart(ax, t, d, c1, s1, c2, Y)

    # ---------------------------------------------------------------- tablo (3. cümle)
    _tablo(ax, t, d, c2)


KUCUL_SURE = 0.8   # kartın tablo satırına küçülme süresi (3. cümle başından)


def _satir_alfa(t, k, c2):
    if k == SECILI:
        # seçili satırı küçülen kart getirir; küçülme bitince tablo devralır (kesintisiz)
        return 1.0 if t >= c2 + KUCUL_SURE else 0.0
    return belir(t, c2 + 0.7 + 0.2 * k, 0.45)


def _pisir(ciz_fn, x0, y0, w, h):
    """ciz_fn(a2) çizimini sahne koordinatlarında [x0, x0+w] × [y0, y0+h] bölgesinden saydam zeminli
    tek bir uint8 RGBA görsele pişirir (durağan anlarda onlarca sanatçı yerine tek imshow)."""
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure
    fig = Figure(figsize=(w / 100, h / 100), dpi=100, facecolor="none")
    FigureCanvasAgg(fig)
    a2 = fig.add_axes([0, 0, 1, 1])
    a2.set_xlim(x0, x0 + w)
    a2.set_ylim(y0, y0 + h)
    a2.axis("off")
    a2.patch.set_visible(False)
    ciz_fn(a2)
    fig.canvas.draw()
    return _alttan(np.asarray(fig.canvas.buffer_rgba()))


KART_PAY = 12   # pişmiş kart görselinin kenar payı (kenar çizgisi taşmasın)


def _kart_durgun(c1, s1):
    """Kartın bütün satır/çubuklarının yerine oturduğu an."""
    sure = max(s1 - c1 - 1.2, 1.0)
    return max(c1 + 0.8 + sure * 0.45 + 0.8, c1 + 2.0) + 0.05


@lru_cache(maxsize=4)
def _kart_pismis(c1, s1, c2):
    d = _hazirla()
    td = _kart_durgun(c1, s1)
    return _pisir(lambda a2: _kart(a2, td, d, c1, s1, c2, TL_Y, pisir=False),
                  KX - KART_PAY, KY - KART_PAY, KG + 2 * KART_PAY, KH + 2 * KART_PAY)


def _kart(ax, t, d, c1, s1, c2, Y, pisir=True):
    if pisir and _kart_durgun(c1, s1) <= t < c2:
        _yerlestir(ax, _kart_pismis(c1, s1, c2), KX - KART_PAY, KY - KART_PAY, 1.0, 6)
        return
    buyu = cik(ara(t, c1, c1 + 0.8))                       # pencereden karta büyüme
    kucul = yumusak(ara(t, c2, c2 + KUCUL_SURE))           # karttan tablo satırına küçülme
    if buyu <= 0 or t >= c2 + KUCUL_SURE:
        return
    # başlangıç: zaman çizgisindeki pencere; bitiş: tablo satırı
    px, py, pg, ph = TL_X0 + WG * SECILI + 4, Y - 60, WG - 8, 120
    sx, sy, sg, sh = _satir_kutusu(SECILI)
    x = _karisim(px, KX, buyu)
    y = _karisim(py, KY, buyu)
    g = _karisim(pg, KG, buyu)
    h = _karisim(ph, KH, buyu)
    x, y, g, h = (_karisim(x, sx, kucul), _karisim(y, sy, kucul), _karisim(g, sg, kucul),
                  _karisim(h, sh, kucul))
    a_kutu = min(1.0, buyu * 1.5)
    kutu(ax, x, y, g, h, renk=_renk_karisim(R["panel"], R["panel2"], kucul), kenar=R["vurgu"],
         alfa=a_kutu, yaricap=_karisim(18, 10, kucul), lw=_karisim(2.5, 2, kucul), z=6)

    # küçülürken: kart içeriği kutuya kırpılarak söner, tablo satırının içeriği kutunun ortasında belirir
    kirp = Rectangle((x, y), g, h, transform=ax.transData) if kucul > 0 else None
    a_satir = ara(kucul, 0.4, 0.85)
    if a_satir > 0:
        # satır görseli kutunun genişliğine oturtulur (son anda birebir boyut), yüksekliği sabit
        img = _satir_gorseli(SECILI)[::-1]
        yc = y + h / 2
        ax.imshow(img, extent=(x + SATIR_KIRP, x + g - SATIR_KIRP, yc - sh / 2, yc + sh / 2),
                  alpha=a_satir, zorder=7, interpolation="bilinear", aspect="auto")

    ic = ara(buyu, 0.75, 1.0) * (1 - ara(kucul, 0.0, 0.45))
    if ic <= 0.01:
        return
    sanatcilar = []
    # başlık
    sanatcilar.append(metin(ax, KX + 36, KY + KH - 42, f"Pencere {d['saat'][SECILI]} – {d['saat'][SECILI + 1]}",
                            boyut=26, kalin=True, ha="left", alfa=ic, zorder=8))
    sanatcilar.append(metin(ax, KX + 530, KY + KH - 42, f"·  {CIHAZ_IP}", boyut=22, renk=R["soluk"],
                            ha="left", alfa=ic, zorder=8))
    sanatcilar.append(kutu(ax, KX + KG - 232, KY + KH - 66, 196, 48, renk=R["vurgu"], alfa=ic * 0.95,
                           yaricap=24, z=7))
    sanatcilar.append(metin(ax, KX + KG - 134, KY + KH - 42, f"{len(d['ad'])} özellik", boyut=22, kalin=True,
                            renk="white", alfa=ic, zorder=8))
    sanatcilar.append(cizgi(ax, [KX + 30, KX + KG - 30], [KY + KH - 84, KY + KH - 84], renk=R["cizgi"],
                            lw=1.5, alfa=ic, z=7))

    # 13 satır, iki sütun (7 + 6); kademeli belirir
    satir_h = 54
    ust = KY + KH - 126
    bar_g = 200
    sure = max(s1 - c1 - 1.2, 1.0)
    arka, on, ac, oc = [], [], [], []
    for k in range(len(d["ad"])):
        sut, sat = divmod(k, 7)
        x0 = KX + 40 + sut * 700
        yy = ust - sat * satir_h
        gec = c1 + 0.8 + sure * 0.45 * k / 12
        a = ic * belir(t, gec, 0.45)
        if a <= 0.01:
            continue
        kay = 14 * (1 - belir(t, gec, 0.45))
        _yerlestir(ax, _kart_satir_gorseli(k), x0 + kay, yy - KART_SATIR_H / 2, a, 8, kirp=kirp)
        bx = x0 + 355
        dolu = d["oran"][SECILI, k] * cik(ara(t, gec + 0.1, gec + 0.8))
        w = max(dolu * bar_g, 0.0)
        arka.append([(bx, yy - 9), (bx + bar_g, yy - 9), (bx + bar_g, yy + 9), (bx, yy + 9)])
        ac.append((*_rgb(R["cizgi"]), 0.8 * a))
        if w > 0.5:
            on.append([(bx, yy - 9), (bx + w, yy - 9), (bx + w, yy + 9), (bx, yy + 9)])
            oc.append((*_rgb(R["vurgu"]), a))
    if arka:
        pc = PolyCollection(arka, facecolors=ac, edgecolors="none", zorder=8)
        ax.add_collection(pc)
        sanatcilar.append(pc)
        if on:
            pc = PolyCollection(on, facecolors=oc, edgecolors="none", zorder=9)
            ax.add_collection(pc)
            sanatcilar.append(pc)
    sanatcilar.append(metin(ax, KX + KG - 36, KY + 22, "çubuk: cihazın kendi normalinin %99'luk değerine göre",
                            boyut=18, renk=R["soluk"], ha="right", alfa=ic * belir(t, c1 + 1.4, 0.6),
                            zorder=8))
    if kirp is not None:
        for s in sanatcilar:
            if s is not None:
                s.set_clip_on(True)
                s.set_clip_path(kirp)


TB_PIS_Y0, TB_PIS_Y1 = TB_UST - N * TB_SH - 6, TB_BASLIK_Y + 40   # pişmiş tablo görselinin dikey sınırları


def _tablo_durgun(c2):
    return max(c2 + 0.7 + 0.2 * (N - 1) + 0.45, c2 + 0.55 + 0.5) + 0.05


@lru_cache(maxsize=4)
def _tablo_pismis(c2):
    d = _hazirla()
    return _pisir(lambda a2: _tablo(a2, _tablo_durgun(c2), d, c2, pisir=False, notu=False),
                  TB_X0 - 4, TB_PIS_Y0, 1860 - TB_X0 + 8, TB_PIS_Y1 - TB_PIS_Y0)


def _tablo(ax, t, d, c2, pisir=True, notu=True):
    a_bas = belir(t, c2 + 0.55, 0.5)
    if a_bas <= 0.01:
        return
    if pisir and t >= _tablo_durgun(c2):
        _yerlestir(ax, _tablo_pismis(c2), TB_X0 - 4, TB_PIS_Y0, 1.0, 6)
    else:
        _tablo_satirlari(ax, t, d, c2, a_bas)
    if notu:
        _tablo_notu(ax, t, c2)


def _tablo_satirlari(ax, t, d, c2, a_bas):
    # sütun başlıkları
    _yerlestir(ax, _baslik_gorseli(), TB_X0, TB_BASLIK_Y - 32, a_bas, 5)
    cizgi(ax, [TB_X0, 1860], [TB_UST + 2, TB_UST + 2], renk=R["cizgi"], lw=2, alfa=a_bas)

    for k in range(N):
        a = _satir_alfa(t, k, c2)
        if a <= 0.01:
            continue
        x, y, g, h = _satir_kutusu(k)
        y += 18 * (1 - cik(a))          # satırlar 18 px yukarıdan inerek yerine oturur
        secili = k == SECILI
        kutu(ax, x, y, g, h, renk=R["panel2"] if secili else R["panel"], alfa=a, yaricap=10, lw=0, z=6)
        _yerlestir(ax, _satir_gorseli(k), x + SATIR_KIRP, y, a, 7)
        if secili:
            kutu(ax, x, y, g, h, renk="none", kenar=R["vurgu"], alfa=a, yaricap=10, lw=2, z=8)


def _tablo_notu(ax, t, c2):
    # özet notu
    a = belir(t, c2 + 0.7 + 0.2 * N + 0.3, 0.6)
    metin(ax, 960, 182, "1 satır = 1 cihaz × 30 saniye = 13 sayı", boyut=24, kalin=True,
          renk=R["vurgu"], alfa=a)
