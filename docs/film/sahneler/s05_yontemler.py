"""Normal davranışı öğrenme: Pazartesi eğitim/doğrulama bölünmesi ve üç yöntemin kartları.

c0: Pazartesi zaman çizgisi (ilk 5 saat eğitim, son 3 saat doğrulama) dolar.
c1: zaman çizgisi yukarı kayar, üç yöntem kartı sırayla belirir.
c2: Sabit eşik kartı: özellik çubukları + kesikli üst sınır (gerçek taban değerleri).
c3: Ortak IF kartı: bütün cihazların noktaları tek buluta akar, tek sınır.
c4: Cihaz bazlı IF kartı: her cihazın kendi küçük bulutu ve sınırı; yeni cihaz → ortak model.
"""
import csv
import math

import numpy as np
from matplotlib.collections import EllipseCollection, LineCollection, PatchCollection
from matplotlib.colors import to_rgba
from matplotlib.patches import Ellipse, FancyBboxPatch, Rectangle

from ortak import (KOK, R, YONTEM_AD, YONTEM_RENK, ara, belir, cihaz, cik, cizgi, cumle_bas,
                   metin, ok, yumusak, zipla)


# ---------------------------------------------------------------- hızlı çizim yardımcıları
# ax.add_patch her yamada veri sınırlarını (Bezier uç noktalarıyla) yeniden hesaplar; bu sahnede
# kare başına onlarca yama olduğundan bu maliyet belirgindi. Eksen sınırları sabit olduğu için
# yamalar add_artist ile eklenir; çok sayıda benzer öğe ise tek koleksiyonda çizilir.
def _ek(ax, p):
    ax.add_artist(p)
    return p


def _kutu_yama(x, y, g, y_, renk=None, kenar=None, alfa=1.0, yaricap=18, lw=2, z=1):
    return FancyBboxPatch((x, y), g, y_, boxstyle=f"round,pad=0,rounding_size={yaricap}",
                          fc=renk or R["panel"], ec=kenar or "none", lw=lw, alpha=alfa, zorder=z)


def kutu(ax, x, y, g, y_, renk=None, kenar=None, alfa=1.0, yaricap=18, lw=2, z=1):
    """ortak.kutu ile aynı görünüm; sınır güncellemesi yapmadan ekler."""
    if alfa <= 0.001:
        return None
    return _ek(ax, _kutu_yama(x, y, g, y_, renk, kenar, alfa, yaricap, lw, z))


def _rgba(renk, alfa):
    r, g, b, _ = to_rgba(renk)
    return (r, g, b, float(alfa))


def _bin(n):
    """Türkçe binlik ayırıcı: 5813 -> 5.813"""
    return f"{int(round(n)):,}".replace(",", ".")


# ---------------------------------------------------------------- sabit geometri
KART_X = [70, 680, 1290]
KART_G, KART_ALT, KART_UST = 560, 190, 790
YONTEMLER = ["sabit_esik", "ortak_if", "cihaz_bazli_if"]
ALT_YAZI = {"sabit_esik": "özellik başına üst sınır",
            "ortak_if": "bütün cihazlara tek model",
            "cihaz_bazli_if": "her cihaza ayrı model"}

# Sabit eşik kartında gösterilecek özellikler (veri.json meta.ozellikler indeksleri)
SABIT_OZ = [(0, "Bağlantı sayısı", "adet"), (1, "Farklı hedef IP", "adet"),
            (3, "Gönderilen bayt", "bayt"), (5, "Paket sayısı", "adet"),
            (6, "Ort. bağlantı süresi", "sn")]


def _sinir_yazisi(v, birim):
    if birim == "bayt":
        return f"{_bin(v / 1000)} kB"
    if birim == "sn":
        return f"{_bin(v)} sn"
    return _bin(v)


# Temsilî nokta bulutları (sabit tohum, modül yüklenirken bir kez)
_RNG = np.random.default_rng(42)
N_NOKTA = 14


def _bulut_uret(n_cihaz):
    merkezler, noktalar, kovaryanslar = [], [], []
    for d in range(n_cihaz):
        a = 2 * math.pi * d / n_cihaz + _RNG.normal(0, 0.25)
        r = 0.28 + 0.32 * _RNG.random()
        m = np.array([r * math.cos(a) * 1.25, r * math.sin(a) * 0.95])
        aci = _RNG.uniform(0, math.pi)
        sx, sy = _RNG.uniform(0.08, 0.15), _RNG.uniform(0.035, 0.08)
        rot = np.array([[math.cos(aci), -math.sin(aci)], [math.sin(aci), math.cos(aci)]])
        kov = rot @ np.diag([sx ** 2, sy ** 2]) @ rot.T
        p = _RNG.multivariate_normal(m, kov, N_NOKTA)
        merkezler.append(m)
        noktalar.append(p)
        kovaryanslar.append(kov)
    return np.array(merkezler), noktalar, kovaryanslar


def _elips(kov, k=2.6):
    w, v = np.linalg.eigh(kov)
    aci = math.degrees(math.atan2(v[1, 1], v[0, 1]))
    return 2 * k * math.sqrt(w[1]), 2 * k * math.sqrt(w[0]), aci


_HAZIR = {}
HUCRE_OLCEK = 160

# Ortak IF eğitim penceresinin tamamıyla eğitilir: Pazartesi ilk 5 saatte 95 kaynak IP
# (13'ü ≥200 pencereli 'geçmişli' cihaz, kalan 82 küçük kaynak). veri.json'da kaynak sayısı
# bulunmadığından, src/deney_cicids.py ile aynı bölünme (ilk pencere + 5 saat) Pazartesi özellik
# tablosundan hesaplanır; pencere sayısı veriyle tutmazsa doğrulanmış değer (95) kullanılır.
_EGITIM_KAYNAK_YEDEK = 95


def _egitim_kaynak(beklenen_pencere):
    try:
        with open(KOK / "data/processed/monday_ozellik.csv", newline="") as f:
            satir = [(r["cihaz"], float(r["pencere"])) for r in csv.DictReader(f)]
        sinir = min(p for _, p in satir) + 5 * 3600
        egitim = [c for c, p in satir if p < sinir]
        if len(egitim) == beklenen_pencere:
            return len(set(egitim))
    except Exception:
        pass
    return _EGITIM_KAYNAK_YEDEK


def _hazirla(veri):
    if _HAZIR:
        return _HAZIR
    u = veri["uygulama"]
    gecmisli = [c["ip"] for c in u["cihazlar"] if c["gecmis"]]
    n = len(gecmisli)
    merk, nok, kov = _bulut_uret(n)
    # Ortak bulut (kart 2) yerleşimi
    x2 = KART_X[1] + KART_G / 2
    cx, cy, sx, sy = x2, 505, 175, 150
    hedef = np.vstack([np.column_stack([cx + p[:, 0] * sx, cy + p[:, 1] * sy]) for p in nok])
    # cihaz simgeleri (kaynak noktaları)
    simge_x = np.linspace(KART_X[1] + 50, KART_X[1] + KART_G - 120, n)
    simge_y = 265
    kaynak = np.vstack([np.column_stack([np.full(N_NOKTA, simge_x[d]), np.full(N_NOKTA, simge_y)])
                        for d in range(n)])
    gecikme = np.concatenate([d * 0.07 + np.arange(N_NOKTA) * 0.03 for d in range(n)])
    tum = np.vstack(nok)
    ort_kov = np.cov((tum * [sx, sy]).T)
    ow, oh, oa = _elips(ort_kov, 2.5)
    _HAZIR.update(dict(gecmisli=gecmisli, n=n, merk=merk, nok=nok, kov=kov, hedef=hedef,
                       kaynak=kaynak, gecikme=gecikme, simge_x=simge_x, simge_y=simge_y,
                       ortak_elips=(tum.mean(0)[0] * sx + cx, tum.mean(0)[1] * sy + cy, ow, oh, oa)))
    # Sabit eşik: gerçek taban (eğitim) medyan ve 99. yüzdelik, log1p ölçeğinde oran
    tb = u["taban"]["_genel"]
    satirlar = []
    for i, ad, birim in SABIT_OZ:
        med, p99 = tb["medyan"][i], tb["p99"][i]
        oran = math.log1p(med) / math.log1p(p99) if p99 > 0 else 0
        satirlar.append((ad, oran, _sinir_yazisi(p99, birim)))
    _HAZIR["sabit"] = satirlar
    s = veri["sayilar"]
    _HAZIR["egitim_p"], _HAZIR["dogr_p"] = s["egitim_pencere"], s["dogrulama_pencere"]
    _HAZIR["kaynak_ip"] = _egitim_kaynak(s["egitim_pencere"])
    # cihaz hücrelerinin elips boyutları (sabit)
    _HAZIR["hucre_elips"] = [_elips(k * HUCRE_OLCEK ** 2) for k in kov]
    return _HAZIR


# ---------------------------------------------------------------- parçalar
def _zaman_cizgisi(ax, t, c0, c1):
    H = _HAZIR
    k = yumusak(ara(t, c1 - 0.35, c1 + 0.55))  # 0 = büyük orta konum, 1 = üstte kompakt
    a = belir(t, c0 - 0.4, 0.6)
    x0 = 260 + (180 - 260) * k
    g = 1400 + (1560 - 1400) * k
    yc = 560 + (872 - 560) * k
    h = 84 + (46 - 84) * k
    fb = round((26 + (19 - 26) * k) * 2) / 2  # yarım punto adım: yazı tipi önbelleği
    ge = g * 5 / 8
    # başlık
    metin(ax, x0, yc + h / 2 + 50 - 18 * k, "Pazartesi  ·  yalnızca normal trafik", boyut=round((34 + (23 - 34) * k) * 2) / 2,
          kalin=True, ha="left", alfa=a)
    # iz
    kutu(ax, x0, yc - h / 2, g, h, renk=R["panel"], kenar=R["cizgi"], alfa=a, yaricap=min(h / 2, 16), z=2)
    # eğitim dolumu
    pe = cik(ara(t, c0 + 0.3, c0 + 2.0))
    if pe > 0.01:
        kutu(ax, x0, yc - h / 2, ge * pe, h, renk=R["normal"], alfa=a * 0.9,
             yaricap=min(h / 2, 16, ge * pe / 2), z=3)
    pd_ = cik(ara(t, c0 + 2.2, c0 + 3.4))
    if pd_ > 0.01:
        kutu(ax, x0 + ge + 4, yc - h / 2, (g - ge - 4) * pd_, h, renk=R["vurgu"], alfa=a * 0.55,
             yaricap=min(h / 2, 16, (g - ge) * pd_ / 2), z=3)
    ae = a * belir(t, c0 + 1.3, 0.5)
    metin(ax, x0 + ge / 2, yc, f"Eğitim  ·  ilk 5 saat  ·  {_bin(H['egitim_p'])} pencere", boyut=fb,
          kalin=True, renk="white", alfa=ae, zorder=5)
    ad = a * belir(t, c0 + 3.0, 0.5)
    # büyük konumda pencere sayısı alttaki açıklamada (çubuğa sığmaz); kompakt konumda etikette.
    # Kısa etiket önce söner, uzun etiket sonra belirir: iki yazı üst üste binmez.
    xd = x0 + ge + (g - ge) / 2
    metin(ax, xd, yc, "Doğrulama  ·  son 3 saat", boyut=fb, kalin=True, renk="white",
          alfa=ad * (1 - yumusak(ara(k, 0.0, 0.4))), zorder=5)
    metin(ax, xd, yc, f"Doğrulama  ·  son 3 saat  ·  {_bin(H['dogr_p'])} pencere", boyut=fb, kalin=True,
          renk="white", alfa=ad * yumusak(ara(k, 0.75, 1.0)), zorder=5)
    # büyük konumda: saat işaretleri ve açıklamalar
    ab = a * (1 - k)
    if ab > 0.01:
        for s in range(9):
            xs = x0 + g * s / 8
            cizgi(ax, [xs, xs], [yc - h / 2 - 8, yc - h / 2 - 18], renk=R["soluk"], lw=2, alfa=ab)
            metin(ax, xs, yc - h / 2 - 40, f"{s}. sa", boyut=20, renk=R["soluk"], alfa=ab)
        metin(ax, x0 + ge / 2, yc - h / 2 - 105, "modeller burada öğrenir", boyut=26,
              renk=R["normal"], alfa=ab * belir(t, c0 + 1.8, 0.6))
        metin(ax, x0 + ge + (g - ge) / 2, yc - h / 2 - 105, f"{_bin(H['dogr_p'])} pencere  ·  alarm eşiği burada seçilir",
              boyut=26, renk=R["vurgu"], alfa=ab * belir(t, c0 + 3.2, 0.6))


def _kart(ax, i, t, c1, aktif_bas, aktif_son):
    y = YONTEMLER[i]
    a = belir(t, c1 + 0.35 + 0.35 * i, 0.6)
    if a <= 0.001:
        return 0.0
    dy = 30 * (1 - cik(ara(t, c1 + 0.35 + 0.35 * i, c1 + 1.0 + 0.35 * i)))
    x = KART_X[i]
    renk = YONTEM_RENK[y]
    vurgu = belir(t, aktif_bas, 0.5) * (1 - 0.55 * belir(t, aktif_son, 0.5))
    kenar_a = 0.35 + 0.65 * vurgu
    kutu(ax, x, KART_ALT - dy, KART_G, KART_UST - KART_ALT, renk=R["panel"],
         kenar=renk if vurgu > 0.02 else R["cizgi"], lw=2 + 2 * vurgu, alfa=a * 0.92, z=1)
    if vurgu > 0.02:
        kutu(ax, x, KART_ALT - dy, KART_G, KART_UST - KART_ALT, renk="none", kenar=renk,
             lw=2 + 2 * vurgu, alfa=a * kenar_a, z=1.5)
    # üst renk şeridi
    _ek(ax, Rectangle((x + 24, KART_UST - dy - 14), KART_G - 48, 6, fc=renk, ec="none",
                      alpha=a, zorder=2))
    metin(ax, x + 30, KART_UST - dy - 56, YONTEM_AD[y], boyut=32, kalin=True, ha="left", renk=renk, alfa=a,
          zorder=3)
    metin(ax, x + 30, KART_UST - dy - 98, ALT_YAZI[y], boyut=21, ha="left", renk=R["soluk"], alfa=a,
          zorder=3)
    return a


def _sabit_govde(ax, t, c2):
    H = _HAZIR
    x = KART_X[0]
    bx, lim_w = x + 32, 380
    yamalar, cizgiler, cizgi_renk = [], [], []
    for k, (ad, oran, sinir) in enumerate(H["sabit"]):
        t0 = c2 + 0.3 + 0.3 * k
        a = belir(t, t0, 0.5)
        if a <= 0.001:
            continue
        yr = 608 - 78 * k
        metin(ax, bx, yr + 20, ad, boyut=20, ha="left", alfa=a, zorder=3)
        metin(ax, bx + lim_w + 14, yr + 20, sinir, boyut=19, ha="right", renk=R["soluk"], alfa=a, zorder=3)
        # iz ve çubuk (tek koleksiyonda)
        yamalar.append(Rectangle((bx, yr - 16), lim_w + 60, 16, fc=_rgba(R["panel2"], a), ec="none"))
        p = cik(ara(t, t0 + 0.1, t0 + 0.9))
        if p > 0.002:
            yamalar.append(Rectangle((bx, yr - 16), lim_w * oran * p, 16, fc=_rgba(R["sabit"], a), ec="none"))
        # kesikli üst sınır
        ap = a * belir(t, t0 + 0.5, 0.4)
        if ap > 0.001:
            cizgiler.append([(bx + lim_w, yr - 26), (bx + lim_w, yr + 4)])
            cizgi_renk.append(_rgba(R["dikkat"], ap))
    # açıklama (iki satır): çubuk = medyan (log ölçek), kesikli çizgi = üst sınır
    al = belir(t, c2 + 2.0, 0.6)
    if al > 0.001:
        yamalar.append(Rectangle((bx, 243), 34, 14, fc=_rgba(R["sabit"], al), ec="none"))
        metin(ax, bx + 50, 250, "tipik değer (medyan)  ·  log ölçek", boyut=20, ha="left",
              renk=R["soluk"], alfa=al)
        cizgiler.append([(bx + 17, 202), (bx + 17, 228)])
        cizgi_renk.append(_rgba(R["dikkat"], al))
        metin(ax, bx + 50, 215, "üst sınır (99. yüzdelik)", boyut=20, ha="left", renk=R["soluk"], alfa=al)
    if yamalar:
        ax.add_collection(PatchCollection(yamalar, match_original=True, zorder=3), autolim=False)
    if cizgiler:
        ax.add_collection(LineCollection(cizgiler, colors=cizgi_renk, linewidths=3,
                                         linestyles=[(0, (3, 2))], capstyle="round", zorder=4),
                          autolim=False)


def _ortak_govde(ax, t, c3):
    H = _HAZIR
    a0 = belir(t, c3, 0.5)
    if a0 <= 0.001:
        return
    renk = R["ortak"]
    # cihaz simgeleri (tek scatter)
    sx_ = H["simge_x"]
    ad = np.array([belir(t, c3 + 0.04 * d, 0.4) for d in range(len(sx_))])
    fc = np.tile(to_rgba(R["panel2"]), (len(sx_), 1))
    ec = np.tile(to_rgba(R["soluk"]), (len(sx_), 1))
    fc[:, 3] = ad
    ec[:, 3] = ad
    ax.scatter(sx_, np.full(len(sx_), H["simge_y"]), s=(22 * 0.72) ** 2, c=fc, edgecolors=ec,
               linewidths=2, zorder=4)
    ae = belir(t, c3 + 0.04 * len(sx_), 0.4)
    metin(ax, sx_[-1] + 26, H["simge_y"], f"+{H['kaynak_ip'] - H['n']}", boyut=20, kalin=True,
          ha="left", renk=R["soluk"], alfa=ae, zorder=4)
    metin(ax, KART_X[1] + KART_G / 2, 222,
          f"bütün cihazlar  ·  {H['kaynak_ip']} IP  ·  {_bin(H['egitim_p'])} pencere", boyut=20,
          renk=R["soluk"], alfa=a0)
    # akan noktalar
    p = np.clip((t - (c3 + 0.4) - H["gecikme"]) / 1.0, 0, 1)
    p = 1 - (1 - p) ** 3
    gor = p > 0
    if gor.any():
        xy = H["kaynak"] + (H["hedef"] - H["kaynak"]) * p[:, None]
        alf = np.minimum(1, p * 4)[gor] * 0.9
        rgba = np.zeros((gor.sum(), 4))
        rgba[:, :3] = (0.86, 0.9, 0.95)
        rgba[:, 3] = alf
        ax.scatter(xy[gor, 0], xy[gor, 1], s=34, c=rgba, edgecolors="none", zorder=5)
    # tek sınır
    son = c3 + 0.4 + H["gecikme"].max() + 1.0
    ae = belir(t, son - 0.2, 0.6)
    if ae > 0.001:
        ex, ey, ew, eh, ea = H["ortak_elips"]
        s = zipla(ara(t, son - 0.2, son + 0.5))
        _ek(ax, Ellipse((ex, ey), ew * s, eh * s, angle=ea, fc=renk, ec=renk, lw=3,
                        alpha=0.13 * ae, zorder=3))
        _ek(ax, Ellipse((ex, ey), ew * s, eh * s, angle=ea, fc="none", ec=renk, lw=3,
                        ls=(0, (6, 4)), alpha=ae, zorder=4))
        al = belir(t, son + 0.3, 0.5)
        kutu(ax, KART_X[1] + KART_G / 2 - 160, 312, 320, 46, renk=renk, alfa=al * 0.95, yaricap=22, z=6)
        metin(ax, KART_X[1] + KART_G / 2, 334, "tek Isolation Forest", boyut=21, kalin=True, renk="white",
              alfa=al, zorder=7)


def _cihaz_govde(ax, t, c4, T):
    H = _HAZIR
    x = KART_X[2]
    renk = R["cihaz"]
    hucre_g, hucre_y = 168, 118
    gx0, gy0 = x + 28, 530
    olcek = HUCRE_OLCEK
    n_goster = 6
    hucreler, nx, ny, nrgba = [], [], [], []
    e_xy, e_w, e_h, e_a, e_alfa = [], [], [], [], []
    for k in range(n_goster):
        sat, sut = divmod(k, 3)
        hx = gx0 + sut * (hucre_g + 8)
        hy = gy0 - sat * (hucre_y + 12)
        t0 = c4 + 0.3 + 0.28 * k
        a = belir(t, t0, 0.5)
        if a <= 0.001:
            continue
        hucreler.append(_kutu_yama(hx, hy, hucre_g, hucre_y, renk=_rgba(R["panel2"], a * 0.9), yaricap=12))
        cx, cy = hx + hucre_g / 2, hy + hucre_y / 2 + 10
        p = H["nok"][k] - H["merk"][k]
        s = cik(ara(t, t0 + 0.1, t0 + 0.7))
        nx.append(cx + p[:, 0] * olcek * s)
        ny.append(cy + p[:, 1] * olcek * s)
        nrgba.append(np.tile((0.86, 0.9, 0.95, 0.9 * a), (len(p), 1)))
        ae = belir(t, t0 + 0.45, 0.4)
        if ae > 0.001:
            ew, eh, ea = H["hucre_elips"][k]
            z = zipla(ara(t, t0 + 0.45, t0 + 0.95))
            e_xy.append((cx, cy))
            e_w.append(ew * z)
            e_h.append(eh * z)
            e_a.append(ea)
            e_alfa.append(ae)
        ip = H["gecmisli"][k]
        metin(ax, hx + 10, hy + 17, "." + ip.split(".")[-1], boyut=20, ha="left", renk=R["soluk"], alfa=a,
              zorder=4)
    if hucreler:
        ax.add_collection(PatchCollection(hucreler, match_original=True, zorder=2), autolim=False)
        ax.scatter(np.concatenate(nx), np.concatenate(ny), s=20, c=np.vstack(nrgba), edgecolors="none",
                   zorder=4)
    if e_xy:
        ortak_kw = dict(units="xy", offsets=e_xy, offset_transform=ax.transData, zorder=3)
        dolgu = [_rgba(renk, 0.14 * v) for v in e_alfa]
        kenar = [_rgba(renk, v) for v in e_alfa]
        ax.add_collection(EllipseCollection(e_w, e_h, e_a, facecolors=dolgu, edgecolors="none", **ortak_kw),
                          autolim=False)
        ax.add_collection(EllipseCollection(e_w, e_h, e_a, facecolors="none", edgecolors=kenar,
                                            linewidths=2.5, linestyles=[(0, (5, 3))], **ortak_kw),
                          autolim=False)
    # kalan cihazlar
    ak = belir(t, c4 + 0.3 + 0.28 * n_goster, 0.5)
    metin(ax, x + KART_G / 2, gy0 - hucre_y - 12 - 32,
          f"+ {H['n'] - n_goster} cihaz daha  ·  toplam {H['n']} ayrı model",
          boyut=20, renk=R["yazi"], alfa=ak)
    # yeni cihaz notu
    son = max(c4 + 0.3 + 0.28 * n_goster + 0.6, min(c4 + 2.6, T - 3.0))
    an = belir(t, son, 0.6)
    if an > 0.001:
        yy = 260
        kutu(ax, x + 22, yy - 40, KART_G - 44, 80, renk="#16212f", kenar=R["cizgi"], alfa=an, yaricap=14, z=2)
        cihaz(ax, x + 66, yy, r=24, renk=R["soluk"], alfa=an, z=4)
        metin(ax, x + 102, yy, "yeni cihaz:\ngeçmiş yok", boyut=19, ha="left", alfa=an, linespacing=1.15,
              zorder=4)
        ok(ax, x + 238, yy, x + 318 * 1 + (1 - cik(ara(t, son, son + 0.6))) * -60, yy, renk=R["soluk"],
           alfa=an, lw=3, z=4)
        kutu(ax, x + 330, yy - 22, 196, 44, renk=R["ortak"], alfa=an, yaricap=22, z=4)
        metin(ax, x + 428, yy, "ortak model", boyut=20, kalin=True, renk="white", alfa=an, zorder=5)


# ---------------------------------------------------------------- sahne
def ciz(ax, t, T, cumleler, veri):
    _hazirla(veri)
    c = [cumle_bas(cumleler, i) for i in range(5)]
    _zaman_cizgisi(ax, t, c[0], c[1])
    for i in range(3):
        aktif_son = c[3 + i] if i < 2 else T + 10
        _kart(ax, i, t, c[1], c[2 + i], aktif_son)
    _sabit_govde(ax, t, c[2])
    _ortak_govde(ax, t, c[3])
    _cihaz_govde(ax, t, c[4], T)
    an = belir(t, c[3], 0.6)
    metin(ax, 1850, 166, "nokta bulutları: temsilî görsel", boyut=15, ha="right", renk=R["soluk"],
          alfa=0.8 * an)
