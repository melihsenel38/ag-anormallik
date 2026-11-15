"""Bir bulgu: eksik etiketler.

GERÇEK VERİ: Bot bulaşmış beş makineden C&C sunucusuna giden saatlik bağlantı
sayıları (veri['uygulama']['akislar']), bu makinelerdeki cihaz bazlı IF
alarmları (%1 bütçe eşiği, veri['uygulama']['pencereler']) ve resmî etiketin
Bot'u bitirdiği an (CICIDS2017 resmî CSV'sinden; okunamazsa 12:59).
"""
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
from matplotlib.collections import LineCollection, PolyCollection
from matplotlib.artist import Artist
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.patches import Rectangle

from ortak import (KOK, R, ara, belir, cihaz, cik, cizgi, cumle_bas, cumle_son, daire, kutu,
                   paket, yukle_veri, yumusak)

KURBANLAR = ["192.168.10.5", "192.168.10.8", "192.168.10.9", "192.168.10.14", "192.168.10.15"]
CC = "205.174.165.73"
SARI = "#f2c84b"
KURBAN_RENK = ["#c9b3e6", "#b496dc", "#9f7bd0", "#8a62c2", "#7550ad"]  # Bot moru tonları

# Grafik geometrisi (piksel)
X0, X1 = 300, 1800            # 09:00 → 18:00
DK0, DK1 = 9 * 60, 18 * 60    # günün dakikası (yerel)
CUBUK_Y0, CUBUK_Y1 = 250, 545
ALARM_Y = [640, 655, 670, 685, 700]
RESMI_Y, DUZ_Y, SERIT_H = 778, 734, 34
BASLIK_Y = 905


def xdk(dk):
    """Yerel günün dakikası → x pikseli."""
    return X0 + (X1 - X0) * (dk - DK0) / (DK1 - DK0)


TIK = [[(xdk(h * 60), CUBUK_Y0 - 8), (xdk(h * 60), CUBUK_Y0)] for h in range(9, 19)]
KILAVUZ = [[(xdk(h * 60), CUBUK_Y0), (xdk(h * 60), RESMI_Y + SERIT_H)] for h in range(9, 19)]


# ---------------------------------------------------------------- hızlı metin
# Agg her karede metni glif glif yeniden rasterleştirir (kare başına ~1–5 ms/metin).
# Bu sahnede ~50 metin var; her farklı yazıyı BİR KEZ bitmap'e çizip önbellekliyoruz,
# karede yalnızca hazır bitmap'i (alfa ile) yapıştırıyoruz. Görünüm metin() ile aynıdır.
@lru_cache(maxsize=512)
def _metin_bitmap(s, boyut, renk, kalin, ha, va):
    gw, gy = 2000, 300
    cx, cy = 1000, 150
    fig = Figure(figsize=(gw / 100, gy / 100), dpi=100)
    FigureCanvasAgg(fig)
    fig.patch.set_alpha(0)
    fig.text(cx / gw, cy / gy, s, fontsize=boyut, color=renk, fontweight="bold" if kalin else "normal",
             ha=ha, va=va)
    fig.canvas.draw()
    buf = np.asarray(fig.canvas.buffer_rgba())
    ys, xs = np.nonzero(buf[..., 3])
    if len(ys) == 0:
        return None, 0, 0
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    # draw_image satırları alttan üste bekler → dikey çevir
    return np.ascontiguousarray(buf[y0:y1, x0:x1][::-1]), x0 - cx, (gy - y1) - cy


class _HazirMetin(Artist):
    def __init__(self, x, y, anahtar, alfa, z):
        super().__init__()
        self._xy, self._anahtar, self._alfa = (x, y), anahtar, alfa
        self.set_zorder(z)

    def draw(self, renderer):
        img, dx, dy = _metin_bitmap(*self._anahtar)
        if img is None:
            return
        px, py = self.axes.transData.transform(self._xy)
        gc = renderer.new_gc()
        gc.set_alpha(self._alfa)
        renderer.draw_image(gc, int(round(px)) + dx, int(round(py)) + dy, img)
        gc.restore()


def metin(ax, x, y, s, boyut=28, renk=None, alfa=1.0, kalin=False, ha="center", va="center", zorder=3):
    """ortak.metin ile aynı imza ve görünüm; önbellekli bitmap ile çizer."""
    if alfa <= 0.001:
        return None
    a = _HazirMetin(x, y, (s, boyut, renk or R["yazi"], bool(kalin), ha, va), min(alfa, 1.0), zorder)
    ax.add_artist(a)
    return a


def saat_metni(dk):
    dk = int(round(dk))
    return f"{dk // 60:02d}:{dk % 60:02d}"


def _resmi_bot_son_utc_dakika():
    """Resmî CSV'de kurban↔C&C Bot akışlarının son dakikası (UTC epoch dakikası)."""
    try:
        sys.path.insert(0, str(KOK / "src"))
        from etiketler import saldiri_akislari
        yollar = sorted((KOK / "data/raw/cicids2017/etiketler").glob("Friday-WorkingHours-Morning*.csv"))
        a = saldiri_akislari([str(y) for y in yollar])
        b = a[(a["tur"] == "Bot") & ((a["a"] == CC) | (a["b"] == CC))]
        return int(b["dakika"].max()) if len(b) else None
    except Exception:
        return None


@lru_cache(maxsize=1)
def hazirla():
    v = yukle_veri()["uygulama"]
    m = v["meta"]
    yerel0 = ((m["baslangic"] + m["utc_fark_sn"]) % 86400) / 60.0   # dakika 0'ın yerel saati (dk)

    ad = [d["ad"] for d in v["dugumler"]]
    kd = [ad.index(ip) for ip in KURBANLAR]
    ccd = ad.index(CC)
    A = np.array(v["akislar"], dtype=float)
    a, b = A[:, 1].astype(int), A[:, 2].astype(int)
    saatler = list(range(9, 18))
    sayim = np.zeros((len(saatler), len(KURBANLAR)), dtype=int)
    cc_dk = []
    for j, k in enumerate(kd):
        s = ((a == k) & (b == ccd)) | ((a == ccd) & (b == k))
        dk = yerel0 + A[s, 0]
        cc_dk.append(dk)
        for i, h in enumerate(saatler):
            sayim[i, j] = int(A[s, 3][(dk // 60) == h].sum())
    tum = np.concatenate(cc_dk)
    cc_bas, cc_son = float(tum.min()), float(tum.max()) + 1   # dakika sonu dahil

    # Alarmlar: cihaz bazlı IF, %1 bütçe eşiği
    yon = "cihaz_bazli_if"
    esik = m["esikler"][yon][m["butceler"].index(0.01)]
    P = v["pencereler"]
    ips = [c["ip"] for c in v["cihazlar"]]
    ci = np.array(P["cihaz"])
    t = np.array(P["t"], dtype=float)
    puan = np.array(P["puan"][yon], dtype=float)
    alarm_x, alarm_y, alarm_dk = [], [], []
    for j, ip in enumerate(KURBANLAR):
        s = (ci == ips.index(ip)) & (puan > esik)
        dk = yerel0 + t[s] / 60.0
        alarm_dk.append(dk)
        alarm_x.append(xdk(dk + m["pencere_sn"] / 120.0))
        alarm_y.append(np.full(dk.shape, ALARM_Y[j]))
    alarm_dk = np.concatenate(alarm_dk)
    alarm_x, alarm_y = np.concatenate(alarm_x), np.concatenate(alarm_y)
    sira = np.argsort(alarm_x)
    alarm_x, alarm_y, alarm_dk = alarm_x[sira], alarm_y[sira], alarm_dk[sira]
    once = int((alarm_dk < 13 * 60).sum())
    sonra = int((alarm_dk >= 13 * 60).sum())

    son = _resmi_bot_son_utc_dakika()
    if son is None:
        resmi_son = 12 * 60 + 59 + 1
    else:
        resmi_son = ((son * 60 + m["utc_fark_sn"]) % 86400) / 60.0 + 1   # 12:59 dakikasının sonu
    return {
        "saatler": saatler, "sayim": sayim, "cc_bas": cc_bas, "cc_son": cc_son,
        "alarm_x": alarm_x, "alarm_y": alarm_y, "once": once, "sonra": sonra,
        "esik_butce": 0.01, "resmi_son": resmi_son,
    }


H = hazirla()


# ---------------------------------------------------------------- parçalar
def baslik_agi(ax, t, c):
    """Üstte: 5 kurban makine → C&C sunucusu."""
    a = belir(t, 0.4, 0.7)
    xs = [140 + 95 * j for j in range(5)]
    ccx = 860
    metin(ax, 330, 958, "Bot bulaşmış 5 makine", boyut=20, renk=R["soluk"], alfa=a)
    for j, x in enumerate(xs):
        aj = belir(t, 0.5 + 0.12 * j, 0.5)
        cihaz(ax, x, BASLIK_Y, r=26, renk=R["Bot"], alfa=aj)
        # not: ortak.cihaz(etiket=...) metin()'e geçersiz 'z' gönderiyor; etiketi burada yazıyoruz
        metin(ax, x, BASLIK_Y - 46, "." + KURBANLAR[j].split(".")[-1], boyut=20, renk=R["soluk"], alfa=aj)
    ok(ax, 560, BASLIK_Y, ccx - 40, BASLIK_Y, a)
    cihaz(ax, ccx, BASLIK_Y, r=34, renk=R["alarm"], tur="saldirgan", alfa=belir(t, 0.9, 0.6))
    a2 = belir(t, 1.0, 0.6)
    metin(ax, ccx + 52, BASLIK_Y + 16, "C&C sunucusu", boyut=22, kalin=True, ha="left", alfa=a2)
    metin(ax, ccx + 52, BASLIK_Y - 16, CC, boyut=20, renk=R["soluk"], ha="left", alfa=a2)
    if t > 1.3:  # akan paketler
        for k in range(3):
            ilerleme = (t * 0.5 + k / 3) % 1.0
            paket(ax, 600, BASLIK_Y, ccx - 40, BASLIK_Y, ilerleme, renk=R["Bot"], boyut=7,
                  alfa=belir(t, 1.3, 0.5) * min(1, 6 * ilerleme, 6 * (1 - ilerleme)))


def ok(ax, x0, y0, x1, y1, a):
    from ortak import ok as _ok
    _ok(ax, x0, y0, x1, y1, renk=R["Bot"], alfa=0.8 * a, lw=3, bas=16)


def eksen(ax, t, c):
    a = belir(t, cumle_bas(c, 0) + 0.6, 0.7)
    if a <= 0.001:
        return
    cizgi(ax, [X0, X1], [CUBUK_Y0, CUBUK_Y0], renk=R["cizgi"], lw=2, alfa=a)
    ax.add_collection(LineCollection(TIK, colors=R["cizgi"], linewidths=2, alpha=a, zorder=2))
    ax.add_collection(LineCollection(KILAVUZ, colors=R["cizgi"], linewidths=1, alpha=0.25 * a, zorder=0))
    for h in range(9, 19):
        metin(ax, xdk(h * 60), CUBUK_Y0 - 30, f"{h:02d}:00", boyut=20, renk=R["soluk"], alfa=a)
    metin(ax, (X0 + X1) / 2, CUBUK_Y0 - 68, "Cuma, yerel saat", boyut=20, renk=R["soluk"], alfa=a * 0.8)


def alarmlar(ax, t, c):
    t0, t1 = cumle_bas(c, 1), cumle_son(c, 1)
    a = belir(t, t0 - 0.2, 0.5)
    if a <= 0.001:
        return
    metin(ax, X0 - 24, (ALARM_Y[0] + ALARM_Y[-1]) / 2 + 12, "Alarmlar", boyut=22, kalin=True,
          ha="right", renk=R["alarm"], alfa=a)
    metin(ax, X0 - 24, (ALARM_Y[0] + ALARM_Y[-1]) / 2 - 16, "cihaz bazlı IF", boyut=20,
          ha="right", renk=R["soluk"], alfa=a)
    # soldan sağa süpüren tarama çizgisi
    ilerleme = yumusak(ara(t, t0 + 0.2, t0 + 0.2 + 0.7 * (t1 - t0)))
    xs = X0 + (X1 - X0) * ilerleme
    g = H["alarm_x"] <= xs
    if g.any():
        ax.scatter(H["alarm_x"][g], H["alarm_y"][g], s=26, c=R["alarm"], alpha=0.85 * a,
                   edgecolors="none", zorder=4)
    if 0 < ilerleme < 1:
        cizgi(ax, [xs, xs], [ALARM_Y[0] - 14, ALARM_Y[-1] + 14], renk="white", lw=2, alfa=0.6 * a)
    # öğleden sonra yoğunlaşma: 13:00 sonrası bölgeyi çerçevele
    b = belir(t, t0 + 0.75 * (t1 - t0), 0.6) * (1 - belir(t, cumle_bas(c, 3), 0.6) * 0.6)
    if b > 0.001:
        x13, xs_ = xdk(13 * 60), xdk(H["cc_son"])
        kutu(ax, x13, ALARM_Y[0] - 16, xs_ - x13, ALARM_Y[-1] - ALARM_Y[0] + 32, renk="none",
             kenar=R["alarm"], alfa=b * 0.9, yaricap=10, lw=2, z=3)


def sayac_cipi(ax, t, c):
    """Sağ üstte: 13:00 öncesi / sonrası alarm sayısı (gerçek veri)."""
    t0, t1 = cumle_bas(c, 1), cumle_son(c, 1)
    a = belir(t, t0 + 0.75 * (t1 - t0), 0.6) * (1 - belir(t, cumle_bas(c, 3) - 0.3, 0.5))
    if a <= 0.001:
        return
    x, y = 1330, 850
    # panel2 zemin + ince kenar: kart arka plandan ayrışsın
    kutu(ax, x, y, 520, 92, renk=R["panel2"], kenar=R["cizgi"], lw=2, alfa=0.95 * a, yaricap=14, z=5)
    cizgi(ax, [x + 260, x + 260], [y + 16, y + 76], renk=R["cizgi"], lw=2, alfa=a, z=6)
    metin(ax, x + 130, y + 62, "13:00 öncesi", boyut=20, renk=R["soluk"], alfa=a, zorder=6)
    metin(ax, x + 130, y + 28, f"{H['once']} alarm", boyut=24, kalin=True, alfa=a, zorder=6)
    metin(ax, x + 390, y + 62, "13:00 sonrası", boyut=20, renk=R["soluk"], alfa=a, zorder=6)
    metin(ax, x + 390, y + 28, f"{H['sonra']} alarm", boyut=24, kalin=True, renk=R["alarm"], alfa=a,
          zorder=6)


def cubuklar(ax, t, c):
    t0, t1 = cumle_bas(c, 2), cumle_son(c, 2)
    a = belir(t, t0 - 0.2, 0.5)
    if a <= 0.001:
        return
    metin(ax, X0 - 24, (CUBUK_Y0 + CUBUK_Y1) / 2 + 14, "C&C bağlantısı", boyut=22, kalin=True,
          ha="right", renk=R["Bot"], alfa=a)
    metin(ax, X0 - 24, (CUBUK_Y0 + CUBUK_Y1) / 2 - 16, "saat başına", boyut=20, ha="right",
          renk=R["soluk"], alfa=a)
    ust = H["sayim"].sum(axis=1).max()
    pay = 0.4 * (t1 - t0)          # cümlenin ilk %40'ında çubuklar yükselir
    kutular, renkler = [], []
    for i, h in enumerate(H["saatler"]):
        e = cik(ara(t, t0 + 0.1 + i * pay / 12, t0 + 0.1 + i * pay / 12 + pay / 3))
        if e <= 0.001:
            continue
        xa, xb = xdk(h * 60), xdk((h + 1) * 60)
        w = (xb - xa) * 0.68
        x = (xa + xb) / 2 - w / 2
        yy = CUBUK_Y0
        for j in range(len(KURBANLAR)):
            hh = (CUBUK_Y1 - CUBUK_Y0) * H["sayim"][i, j] / ust * e
            if hh > 0.3:
                kutular.append([(x, yy), (x + w, yy), (x + w, yy + hh), (x, yy + hh)])
                renkler.append(KURBAN_RENK[j])
            yy += hh
        top = int(H["sayim"][i].sum())
        if top > 0:
            metin(ax, x + w / 2, yy + 20, str(top), boyut=20, kalin=True, renk=R["yazi"],
                  alfa=a * ara(e, 0.8, 1.0), zorder=4)
    if kutular:  # tüm yığılmış çubuklar tek koleksiyonda
        ax.add_collection(PolyCollection(kutular, facecolors=renkler, edgecolors=R["arka"],
                                         linewidths=1, alpha=a, zorder=3))
    # renk açıklaması (sağ altta, küçük)
    la = belir(t, t0 + pay, 0.5)
    for j, ip in enumerate(KURBANLAR):
        lx = 1360 + j * 98
        ax.add_patch(Rectangle((lx, 173), 18, 18, fc=KURBAN_RENK[j], ec="none", alpha=la, zorder=3))
        metin(ax, lx + 24, 182, "." + ip.split(".")[-1], boyut=20, renk=R["soluk"], ha="left", alfa=la)


def serit(ax, t, c):
    """Resmî etiket şeridi (2. cümlenin 'ama' kısmı) ve düzeltilmiş şerit (4. cümle)."""
    t0, t1 = cumle_bas(c, 2), cumle_son(c, 2)
    tr = t0 + 0.6 * (t1 - t0)   # "ama resmî etiketler..." kısmı
    a = belir(t, tr, 0.5)
    if a <= 0.001:
        return
    xb, xs, xr = xdk(H["cc_bas"]), xdk(H["cc_son"]), xdk(H["resmi_son"])
    metin(ax, X0 - 24, RESMI_Y + SERIT_H / 2, "Resmî etiket", boyut=22, kalin=True, ha="right",
          alfa=a)
    # gri zemin (C&C trafiği yok)
    kutu(ax, X0, RESMI_Y, xb - X0 - 4, SERIT_H, renk=R["panel2"], alfa=a * 0.8, yaricap=8, z=3)
    # Bot kısmı soldan sağa dolar
    p1 = yumusak(ara(t, tr, tr + 0.8))
    if p1 > 0:
        kutu(ax, xb, RESMI_Y, (xr - xb) * p1, SERIT_H, renk=R["Bot"], alfa=a, yaricap=8, z=3)
        metin(ax, (xb + xr) / 2, RESMI_Y + SERIT_H / 2, "Bot", boyut=20, kalin=True,
              renk="white", alfa=a * ara(p1, 0.7, 1), zorder=4)
    # BENIGN kısmı sarı vurgulu
    tb = tr + 0.8
    p2 = yumusak(ara(t, tb, tb + 0.8))
    if p2 > 0:
        kutu(ax, xr + 4, RESMI_Y, (xs - xr - 4) * p2, SERIT_H, renk=R["panel2"], kenar=SARI, lw=3,
             alfa=a, yaricap=8, z=3)
        metin(ax, (xr + xs) / 2, RESMI_Y + SERIT_H / 2, "BENIGN, ama C&C trafiği sürüyor", boyut=20, kalin=True,
              renk=SARI, alfa=a * ara(p2, 0.7, 1), zorder=4)
        # 12:59 çizgisi ve öğleden sonraki Bot trafiğinin sarı gölgesi
        ax.plot([xr, xr], [CUBUK_Y0, RESMI_Y + SERIT_H + 6], color=SARI, lw=2.5, ls=(0, (6, 5)),
                alpha=a * p2, zorder=2.9)   # şeritlerin ve çubukların altında kalır
        kutu(ax, xr + 6, RESMI_Y + SERIT_H + 10, 108, 34, renk=SARI, alfa=a * p2, yaricap=8, z=5)
        metin(ax, xr + 60, RESMI_Y + SERIT_H + 27, saat_metni(H["resmi_son"] - 1), boyut=20, kalin=True,
              renk=R["arka"], alfa=a * p2, zorder=6)
        # öğleden sonraki Bot trafiği: çubukların üstünde sarı köşeli ayraç (yarı saydam dolgu
        # mor çubuklarla karışıp bulanık zeytin tonu veriyordu)
        g = 1 - 0.6 * belir(t, cumle_bas(c, 3) + 0.6, 0.8)
        ya = CUBUK_Y1 + 50
        xe = xr + (xs - xr) * p2
        cizgi(ax, [xr + 6, xr + 6, xe - 6, xe - 6], [ya - 12, ya, ya, ya - 12], renk=SARI, lw=2.5,
              alfa=0.9 * a * g, z=3)

    # Düzeltilmiş şerit
    td = cumle_bas(c, 3)
    d = belir(t, td + 0.2, 0.5)
    if d <= 0.001:
        return
    metin(ax, X0 - 24, DUZ_Y + SERIT_H / 2, "Düzeltilmiş", boyut=22, kalin=True, ha="right",
          renk=R["normal"], alfa=d)
    kutu(ax, X0, DUZ_Y, xb - X0 - 4, SERIT_H, renk=R["panel2"], alfa=d * 0.8, yaricap=8, z=3)
    p3 = yumusak(ara(t, td + 0.4, td + 1.6))
    if p3 > 0:
        kutu(ax, xb, DUZ_Y, (xs - xb) * p3, SERIT_H, renk=R["Bot"], kenar=R["normal"], lw=2.5,
             alfa=d, yaricap=8, z=3)
        metin(ax, (xb + xs) / 2, DUZ_Y + SERIT_H / 2,
              f"Bot  ({saat_metni(H['cc_bas'])} – {saat_metni(H['cc_son'] - 1)}, belgelere göre)",
              boyut=20, kalin=True, renk="white", alfa=d * ara(p3, 0.8, 1), zorder=4)


def rozetler(ax, t, c):
    td = cumle_bas(c, 3)
    a = belir(t, td + 1.4, 0.6)
    if a <= 0.001:
        return
    s = zipla_ol(ara(t, td + 1.4, td + 2.0))
    x, y = 1290, 860
    metin(ax, x + 280, y + 82, "İki etiket sürümü de raporlandı", boyut=20, renk=R["soluk"], alfa=a)
    for k, (yazi, renk, kenar) in enumerate([("Resmî", R["panel2"], SARI),
                                              ("Düzeltilmiş", R["panel2"], R["normal"])]):
        a_k = belir(t, td + 1.4 + 0.3 * k, 0.5)
        bx = x + k * 290
        g = 250
        kutu(ax, bx, y + 8 - 6 * (1 - s), g, 50, renk=renk, kenar=kenar, lw=3, alfa=a_k, yaricap=25, z=5)
        daire(ax, bx + 32, y + 33 - 6 * (1 - s), 9, kenar, kenar="none", alfa=a_k, z=6)
        metin(ax, bx + 52, y + 33 - 6 * (1 - s), yazi, boyut=24, kalin=True, ha="left", alfa=a_k,
              zorder=6)


def zipla_ol(x):
    from ortak import zipla
    return zipla(x)


def ciz(ax, t, T, cumleler, veri):
    c = cumleler
    baslik_agi(ax, t, c)
    eksen(ax, t, c)
    alarmlar(ax, t, c)
    sayac_cipi(ax, t, c)
    cubuklar(ax, t, c)
    serit(ax, t, c)
    rozetler(ax, t, c)
    metin(ax, 60, 170, "Kaynak: CICIDS2017 Cuma, Zeek conn.log", boyut=20, renk=R["soluk"],
          ha="left", alfa=0.7 * belir(t, 0.5, 0.6))
