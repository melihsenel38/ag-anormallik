"""Veri ve bağlantı kayıtları.

Cümle 0: CICIDS2017 rozeti ve iki gün kartı belirir.
Cümle 1: Pazartesi kartı (yalnızca normal, 10,8 GB) ve Cuma kartı (Bot, port taraması, DDoS;
         8,8 GB — ham dosyadan ondalık GB; gerçek saldırı aralıklarıyla gün şeridi) dolar.
Cümle 2: Pazartesi kartı bir pcap dosyasına küçülür; paketler 'Zeek' hunisinden geçip
         gerçek conn.log satırlarına dönüşür; kim/kime/port/bayt sütunları vurgulanır.
Cümle 3: Sayaçlar: 10,8 GB → 66 sn → 375.412 bağlantı.
"""
import datetime as dt
import math
from functools import lru_cache

import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.colors import to_rgba
from matplotlib.figure import Figure
from matplotlib.patches import Arc, Polygon, Rectangle

from ortak import (KOK, R, ara, belir, cik, cizgi, cumle_bas, cumle_son, kutu, metin, yumusak,
                   zipla)

# ---------------------------------------------------------------- sabit veri (bir kez)
rng = np.random.default_rng(42)
N_PAKET = 70
PAKET_FAZ = rng.random(N_PAKET)
PAKET_Y = rng.uniform(-95, 95, N_PAKET)
PAKET_HIZ = rng.uniform(0.75, 1.15, N_PAKET)
PAKET_RENK = rng.integers(0, 3, N_PAKET)
PAKET_RGBA = np.array([to_rgba(c) for c in np.array([R["vurgu"], R["ortak"], R["soluk"]])[PAKET_RENK]])

UTC_FARK = -10800  # CICIDS2017 yerel saati (UTC-3)


def _sayi(n):
    return f"{int(n):,}".replace(",", ".")


def _ondalik(x):
    return f"{x:.1f}".replace(".", ",")


def _ham_gb(dosya, varsayilan):
    """Ham pcap boyutu, ondalık GB (10^9 bayt). İki gün de aynı birimle gösterilsin diye
    dosyadan ölçülür; dosya yoksa ondalık GB cinsinden yedek değer kullanılır."""
    try:
        return (KOK / "data/raw/cicids2017" / dosya).stat().st_size / 1e9
    except OSError:
        return varsayilan


PZT_GB = _ham_gb("Monday-WorkingHours.pcap", 10.8)    # 10.822.507.416 bayt
CUMA_GB = _ham_gb("Friday-WorkingHours.pcap", 8.8)    # 8.839.309.056 bayt


def _conn_satirlari(adet=110):
    """Pazartesi conn.log'unun başından çeşitli, gerçek bağlantı satırları."""
    yol = KOK / "data/processed/zeek/monday/conn.log"
    satirlar, gorulen = [], {}
    try:
        with open(yol) as f:
            for i, s in enumerate(f):
                if i > 6000:
                    break
                if s.startswith("#"):
                    continue
                p = s.rstrip("\n").split("\t")
                if len(p) < 11 or ":" in p[2] or ":" in p[4] or p[9] == "-":
                    continue
                anahtar = (p[2], p[5])
                if gorulen.get(anahtar, 0) >= 2 or gorulen.get((p[2], p[4], p[5]), 0):
                    continue
                gorulen[anahtar] = gorulen.get(anahtar, 0) + 1
                gorulen[(p[2], p[4], p[5])] = 1
                ts = float(p[0])
                saat = dt.datetime.fromtimestamp(ts + UTC_FARK, dt.timezone.utc).strftime("%H:%M:%S")
                satirlar.append((ts, [saat, p[2], p[4], p[5], p[6].upper(), _sayi(int(p[9]))]))
    except OSError:
        pass
    satirlar.sort(key=lambda x: x[0])
    return [s for _, s in satirlar[:adet]]


SATIRLAR = _conn_satirlari()
SUTUNLAR = ["zaman", "kaynak", "hedef", "port", "protokol", "bayt"]
SUTUN_G = [135, 205, 232, 103, 130, 140]
TABLO_X0 = 905
SUTUN_X = [TABLO_X0 + sum(SUTUN_G[:i]) for i in range(len(SUTUN_G))]
TABLO_G = sum(SUTUN_G) + 30
TABLO_UST = 800        # başlık satırının merkezi
SATIR_H = 46
GORUNUR = 9
SORULAR = {1: "kim?", 2: "kime?", 3: "hangi port?", 5: "ne kadar veri?"}

# Yerleşim (cümle 2-3)
DOSYA = (110, 470, 250, 300)            # x, y, g, h
HUNI_X0, HUNI_X1, HUNI_Y = 560, 760, 620
HUNI_AGIZ, HUNI_UC = 125, 34

# Kart yerleşimi (cümle 0-1)
KART_PZT = (150, 225, 770, 500)
KART_CUM = (1000, 225, 770, 500)


def _lerp(a, b, k):
    return tuple(x + (y - x) * k for x, y in zip(a, b))


def _kelime_kesri(cumle, kelime, varsayilan):
    i = cumle.find(kelime)
    return varsayilan if i < 0 else i / max(len(cumle), 1)


# ---------------------------------------------------------------- parçalar
def _gun_karti(ax, rect, alfa, ic_alfa, pazartesi, t, cumleler, veri):
    x, y, g, h = rect
    kutu(ax, x, y, g, h, renk=R["panel"], kenar=R["cizgi"], alfa=alfa, yaricap=24, z=2)
    if ic_alfa <= 0.001:
        return
    m = veri["uygulama"]["meta"]
    a = ic_alfa
    if pazartesi:
        ad, tarih, gb, renk = "Pazartesi", "3 Temmuz 2017", PZT_GB, R["normal"]
    else:
        ad, tarih, gb, renk = "Cuma", "7 Temmuz 2017", CUMA_GB, R["alarm"]
    # üst renk şeridi
    kutu(ax, x + 30, y + h - 40, 70, 8, renk=renk, alfa=a, yaricap=4, z=3)
    metin(ax, x + 30, y + h - 85, ad, boyut=40, kalin=True, ha="left", alfa=a, zorder=4)
    metin(ax, x + 30, y + h - 135, tarih, boyut=22, renk=R["soluk"], ha="left", alfa=a, zorder=4)

    # içerik vuruşu: Pazartesi cümle 1 başında, Cuma "Cuma" kelimesinde
    c1b, c1s = cumle_bas(cumleler, 1), cumle_son(cumleler, 1)
    cuma_k = _kelime_kesri(cumleler[1][2] if len(cumleler) > 1 else "", "Cuma", 0.4)
    t0 = c1b if pazartesi else c1b + (c1s - c1b) * cuma_k - 0.2
    a_ic = a * belir(t, t0, 0.6)

    # sağ üst: boyut
    metin(ax, x + g - 30, y + h - 95, f"{_ondalik(gb)} GB", boyut=46, kalin=True, ha="right",
          renk=R["yazi"], alfa=a_ic, zorder=4)
    metin(ax, x + g - 30, y + h - 142, "ham paket kaydı (pcap)", boyut=20, ha="right",
          renk=R["soluk"], alfa=a_ic, zorder=4)

    # trafik çipleri
    cy = y + 205
    if pazartesi:
        k = zipla(ara(t, t0 + 0.15, t0 + 0.65))
        if k > 0.001:
            kutu(ax, x + 30, cy - 26, 330 * k + 1, 52, renk=R["normal"], alfa=a * 0.9 * min(k, 1),
                 yaricap=26, z=3)
            metin(ax, x + 30 + 165 * k, cy, "Yalnızca normal trafik", boyut=21, kalin=True,
                  alfa=a * ara(k, 0.6, 1.0), zorder=4)
    else:
        ciptxt = [("Bot", R["Bot"], 110, "Bot"), ("Port taraması", R["PortScan"], 220, "PortScan"),
                  ("DDoS", R["DDoS"], 120, "DDoS")]
        cumle = cumleler[1][2] if len(cumleler) > 1 else ""
        cx = x + 30
        for j, (yazi, rk, gw, anahtar) in enumerate(ciptxt):
            kes = _kelime_kesri(cumle, {"Bot": "Bot", "PortScan": "port", "DDoS": "DDoS"}[anahtar],
                                0.55 + 0.12 * j)
            tj = c1b + (c1s - c1b) * kes - 0.15
            k = zipla(ara(t, tj, tj + 0.5))
            if k > 0.001:
                kutu(ax, cx + gw / 2 * (1 - k), cy - 26, gw * k + 1, 52, renk=rk,
                     alfa=a * 0.92 * min(k, 1), yaricap=26, z=3)
                metin(ax, cx + gw / 2, cy, yazi, boyut=21, kalin=True, alfa=a * ara(k, 0.6, 1.0),
                      zorder=4)
            cx += gw + 14

    # gün şeridi: 09:00–17:00 (Cuma'da gerçek saldırı aralıkları)
    sx0, sx1, sy = x + 50, x + g - 50, y + 95
    a_s = a * belir(t, t0 + 0.3, 0.7)
    if a_s <= 0.001:
        return
    kutu(ax, sx0, sy - 14, sx1 - sx0, 28, renk=R["normal"], alfa=a_s * 0.55, yaricap=8, z=3)
    bas, bit = m["baslangic"], m["bitis"]
    sure = bit - bas
    if not pazartesi:
        for o in veri["uygulama"]["olaylar"]:
            ox0 = sx0 + (sx1 - sx0) * o["bas"] / sure
            ox1 = sx0 + (sx1 - sx0) * o["son"] / sure
            zz = 4 if o["tur"] != "Bot" else 3.5
            dy = 14 if o["tur"] != "Bot" else 7
            ax.add_patch(Rectangle((ox0, sy - dy), max(ox1 - ox0, 4), 2 * dy, fc=R[o["tur"]],
                                   ec="none", alpha=a_s, zorder=zz))
    for saat in (9, 11, 13, 15, 17):
        sn = (saat - 9) * 3600 + 60  # şerit 08:59'da başlar → 09:00 = +60 sn
        xx = sx0 + (sx1 - sx0) * min(max(sn / sure, 0), 1)
        metin(ax, xx, sy - 38, f"{saat:02d}:00", boyut=20, renk=R["soluk"], alfa=a_s, zorder=4)
    not_ = "gün boyu normal" if pazartesi else "renkli: etiketli saldırı aralıkları"
    metin(ax, sx0, sy + 34, not_, boyut=20, renk=R["soluk"], ha="left", alfa=a_s, zorder=4)


def _dosya(ax, alfa, veri):
    if alfa <= 0.001:
        return
    x, y, g, h = DOSYA
    kat = 46
    ax.add_patch(Polygon([(x, y), (x + g, y), (x + g, y + h - kat), (x + g - kat, y + h), (x, y + h)],
                         closed=True, fc=R["panel2"], ec=R["cizgi"], lw=2.5, alpha=alfa, zorder=3))
    ax.add_patch(Polygon([(x + g - kat, y + h), (x + g - kat, y + h - kat), (x + g, y + h - kat)],
                         closed=True, fc=R["cizgi"], ec="none", alpha=alfa, zorder=4))
    kutu(ax, x + 22, y + h - 70, 70, 8, renk=R["normal"], alfa=alfa, yaricap=4, z=4)
    metin(ax, x + 22, y + h - 105, "Pazartesi", boyut=26, kalin=True, ha="left", alfa=alfa, zorder=5)
    metin(ax, x + 22, y + h - 140, "monday.pcap", boyut=20, renk=R["soluk"], ha="left", alfa=alfa,
          zorder=5)
    for k in range(4):
        cizgi(ax, [x + 22, x + g - 22 - 30 * (k % 2)], [y + 110 - 22 * k] * 2, renk=R["cizgi"], lw=5,
              alfa=alfa, z=4)
    metin(ax, x + g / 2, y - 40, f"{_ondalik(PZT_GB)} GB", boyut=30,
          kalin=True, alfa=alfa, zorder=5)


def _huni(ax, alfa, t, akis_a):
    if alfa <= 0.001:
        return
    x0, x1, y = HUNI_X0, HUNI_X1, HUNI_Y
    ax.add_patch(Polygon([(x0, y + HUNI_AGIZ), (x1, y + HUNI_UC), (x1, y - HUNI_UC), (x0, y - HUNI_AGIZ)],
                         closed=True, fc=R["ortak"], ec=R["vurgu"], lw=2.5, alpha=alfa * 0.95, zorder=5))
    metin(ax, (x0 + x1) / 2 - 12, y + 6, "Zeek", boyut=34, kalin=True, alfa=alfa, zorder=6)
    metin(ax, (x0 + x1) / 2, y - HUNI_AGIZ - 34, "ağ trafiği çözümleyici", boyut=20,
          renk=R["soluk"], alfa=alfa, zorder=6)
    # çıkış oku
    cizgi(ax, [x1, TABLO_X0 - 50], [y, y], renk=R["vurgu"], lw=4, alfa=alfa * 0.8, z=4)
    ax.add_patch(Polygon([(TABLO_X0 - 50, y + 12), (TABLO_X0 - 28, y), (TABLO_X0 - 50, y - 12)],
                         closed=True, fc=R["vurgu"], ec="none", alpha=alfa * 0.8, zorder=4))
    # çıkışta akan küçük satır işaretleri
    if akis_a > 0.001:
        xs = []
        for k in range(4):
            f = (t * 0.9 + k / 4) % 1.0
            xs.append(x1 + 15 + (TABLO_X0 - 80 - x1) * f)
        ax.scatter(xs, [y] * 4, s=110, marker="s", c=R["yazi"], alpha=akis_a * 0.85,
                   edgecolors="none", zorder=6)


def _paketler(ax, t, alfa):
    if alfa <= 0.001:
        return
    x0 = DOSYA[0] + DOSYA[2] + 15
    x1 = HUNI_X0 + 40
    f = (t * 0.45 * PAKET_HIZ + PAKET_FAZ) % 1.0
    xs = x0 + (x1 - x0) * f
    # huniye yaklaştıkça dikeyde toplanır
    daralma = 1 - 0.55 * np.clip((f - 0.55) / 0.45, 0, 1)
    ys = HUNI_Y + PAKET_Y * daralma
    # uçlarda yumuşak giriş/çıkış
    kenar = np.clip(f / 0.08, 0, 1) * np.clip((1 - f) / 0.12, 0, 1)
    rgba = PAKET_RGBA.copy()
    rgba[:, 3] = alfa * kenar
    ax.scatter(xs, ys, s=70, c=rgba, edgecolors="none", zorder=4)


def _tablo(ax, t, alfa, n_satir, vurgu):
    """n_satir: kaç satırın (kesirli) yazıldığı; vurgu: {sütun: 0-1}."""
    if alfa <= 0.001:
        return
    x = TABLO_X0 - 25
    ust = TABLO_UST + 40
    alt = TABLO_UST - SATIR_H * (GORUNUR + 0.6) - 10
    kutu(ax, x, alt, TABLO_G, ust - alt, renk=R["panel"], kenar=R["cizgi"], alfa=alfa, yaricap=18, z=2)
    metin(ax, x, ust + 82, "conn.log", boyut=28, kalin=True, ha="left", alfa=alfa, zorder=4)
    metin(ax, x + TABLO_G, ust + 82, "gerçek satırlar · Pazartesi", boyut=20, ha="right",
          renk=R["soluk"], alfa=alfa, zorder=4)
    # başlık satırı
    for j, (ad, sx) in enumerate(zip(SUTUNLAR, SUTUN_X)):
        v = vurgu.get(j, 0.0)
        if v > 0.001:
            kutu(ax, sx - 10, alt + 8, SUTUN_G[j] - 6, ust - alt - 16, renk=R["vurgu"],
                 alfa=alfa * 0.16 * v, yaricap=10, z=2.5)
        hx, hha = (sx + SUTUN_G[j] - 20, "right") if j == 5 else (sx, "left")
        metin(ax, hx, TABLO_UST, ad, boyut=21, kalin=True, ha=hha,
              renk=R["yazi"] if v > 0.5 else R["soluk"], alfa=alfa, zorder=4)
    cizgi(ax, [x + 15, x + TABLO_G - 15], [TABLO_UST - 26] * 2, renk=R["cizgi"], lw=2, alfa=alfa, z=3)

    if SATIRLAR:
        _satirlar(ax, alfa, n_satir, vurgu)
    # soru etiketleri sütun başlarının hemen üstünde
    for j, soru in SORULAR.items():
        v = vurgu.get(j, 0.0)
        if v <= 0.001:
            continue
        sx = SUTUN_X[j] + (SUTUN_G[j] - 20) / 2
        gw = 40 + 12.5 * len(soru)
        sx = min(sx, x + TABLO_G - gw / 2)
        k = zipla(v)
        kutu(ax, sx - gw / 2, ust + 4 - 10 * (1 - k), gw, 40, renk=R["vurgu"], alfa=alfa * min(v, 1),
             yaricap=20, z=5)
        metin(ax, sx, ust + 24 - 10 * (1 - k), soru, boyut=20, kalin=True, alfa=alfa * min(v, 1),
              zorder=6)


# ---------------------------------------------------------------- tablo gövdesi (önceden çizilmiş)
TABLO_SOL = TABLO_X0 - 25
GOVDE_UST = TABLO_UST - 30                      # başlık ayırıcı çizginin (UST-26) altı
GOVDE_ALT = int(TABLO_UST - SATIR_H * (GORUNUR + 0.6) - 10) + 8
GOVDE_H = GOVDE_UST - GOVDE_ALT
PAD = 60
YAZI_RGB = np.array(to_rgba(R["yazi"])[:3], dtype=np.float32)


@lru_cache(maxsize=1)
def _govde_maskesi():
    """Bütün satırları bir kez saydam bir tuvale çizer, yalnızca alfa kanalını döndürür.

    Satır k'nin merkezi görüntünün tepesinden PAD + SATIR_H*(k+0.5) pikseldir. Sarma için
    Sona GORUNUR+2 boş satır payı bırakılır (sarma yok; satırlar başa dönmez). Her karede
    yazı yerine bu maske kaydırılır.
    """
    n = len(SATIRLAR) + GORUNUR + 2
    g, h = TABLO_G, 2 * PAD + n * SATIR_H
    fig = Figure(figsize=(g / 100, h / 100), dpi=100)
    FigureCanvasAgg(fig)
    fig.patch.set_alpha(0)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, g)
    ax.set_ylim(0, h)
    ax.axis("off")
    ax.patch.set_alpha(0)
    for k in range(len(SATIRLAR)):
        satir = SATIRLAR[k]
        y = h - PAD - SATIR_H * (k + 0.5)
        for j, (deger, sx) in enumerate(zip(satir, SUTUN_X)):
            ha, xx = ("right", sx + SUTUN_G[j] - 20) if j == 5 else ("left", sx)
            ax.text(xx - TABLO_SOL, y, deger, fontsize=19, color=R["yazi"], ha=ha, va="center")
    fig.canvas.draw()
    return np.asarray(fig.canvas.buffer_rgba())[:, :, 3].astype(np.float32) / 255.0


def _sutun_alfa(vurgu):
    c = np.empty(TABLO_G, dtype=np.float32)
    for j, sx in enumerate(SUTUN_X):
        i0 = 0 if j == 0 else sx - TABLO_SOL - 10
        i1 = TABLO_G if j == len(SUTUN_X) - 1 else SUTUN_X[j + 1] - TABLO_SOL - 10
        c[i0:i1] = 0.74 + 0.26 * yumusak(ara(vurgu.get(j, 0.0), 0.3, 0.7))
    return c


def _satirlar(ax, alfa, n_satir, vurgu):
    maske = _govde_maskesi()
    n_satir = min(n_satir, float(len(SATIRLAR)))                  # liste bitince kaydırma durur
    kaydir = max(0.0, n_satir - GORUNUR)
    o = PAD + SATIR_H * (kaydir - 0.5) + TABLO_UST - GOVDE_UST     # görünüm tepesine düşen maske satırı
    i0 = int(math.floor(o))
    f = o - i0
    dilim = maske[i0:i0 + GOVDE_H + 1]
    a = dilim[:-1] * (1 - f) + dilim[1:] * f                       # alt piksel kaydırma
    # satır alfaları: yazılma (giriş), üstten çıkış ve alttan giriş sönümleri
    r = o + np.arange(GOVDE_H, dtype=np.float32) + 0.5
    k = np.floor((r - PAD) / SATIR_H)
    konum = k - kaydir
    def ss(x):
        x = np.clip(x, 0.0, 1.0)
        return x * x * (3 - 2 * x)
    # üstten çıkan satır, yazısı ayırıcı çizgiye değmeden (konum -0,12) tamamen söner
    satir_a = ss(n_satir - k) * ss((konum + 0.12) / 0.12) * ss((8.4 - konum) / 0.4)
    satir_a = satir_a * ss(np.arange(GOVDE_H, dtype=np.float32) / 8.0)   # üst kenarda yumuşak geçiş
    a = a * satir_a[:, None] * _sutun_alfa(vurgu)[None, :] * alfa
    rgba = np.empty(a.shape + (4,), dtype=np.float32)
    rgba[..., :3] = YAZI_RGB
    rgba[..., 3] = a
    ax.imshow(rgba, extent=(TABLO_SOL, TABLO_SOL + TABLO_G, GOVDE_ALT, GOVDE_UST), zorder=4,
              interpolation="nearest", aspect="auto")



def _sayaclar(ax, t, t0, t_sure, t_bag, veri):
    """t_sure: kronometrenin dolduğu an ("66 saniyede"), t_bag: bağlantı sayacının dolduğu an."""
    a = belir(t, t0, 0.6)
    if a <= 0.001:
        return
    s = veri["sayilar"]
    k = cik(ara(t, t0 + 0.4, max(t_sure, t0 + 1.0)))
    kb = cik(ara(t, t0 + 0.4, max(t_bag, t0 + 1.2)))
    y = 245
    # süre: kronometre halkası
    cx, cy, r = (HUNI_X0 + HUNI_X1) / 2, y + 30, 66
    ax.add_patch(Arc((cx, cy), 2 * r, 2 * r, theta1=0, theta2=360, color=R["cizgi"], lw=8, alpha=a,
                     zorder=4))
    if k > 0.002:
        ax.add_patch(Arc((cx, cy), 2 * r, 2 * r, theta1=90 - 360 * k, theta2=90, color=R["dikkat"],
                         lw=8, alpha=a, zorder=5))
    metin(ax, cx, cy, f"{int(round(s['pazartesi_zeek_sn'] * k))} sn", boyut=25, kalin=True, alfa=a,
          zorder=6)
    metin(ax, cx, cy - r - 28, "Zeek işleme süresi", boyut=20, renk=R["soluk"], alfa=a, zorder=6)
    # bağlantı sayacı
    n = int(round(s["pazartesi_baglanti"] * kb))
    bx = TABLO_X0 - 25 + TABLO_G / 2
    metin(ax, bx, y + 34, _sayi(n), boyut=58, kalin=True, renk=R["yazi"], alfa=a, zorder=6)
    metin(ax, bx, y - 26, "bağlantı kaydı (conn.log satırı)", boyut=21, renk=R["soluk"], alfa=a,
          zorder=6)


# ---------------------------------------------------------------- ana çizim
def ciz(ax, t, T, cumleler, veri):
    c0 = cumle_bas(cumleler, 0)
    c2 = cumle_bas(cumleler, 2)
    c3 = cumle_bas(cumleler, 3)
    c3s = cumle_son(cumleler, 3)

    # ---- Faz 1: veri seti rozeti + gün kartları
    don = yumusak(ara(t, c2 - 0.35, c2 + 0.75))          # kart → dosya dönüşümü
    a_rozet = belir(t, c0 - 0.5, 0.6) * (1 - yumusak(ara(t, c2 - 0.35, c2 + 0.2)))
    if a_rozet > 0.001:
        k = cik(ara(t, c0 - 0.5, c0 + 0.4))
        metin(ax, 960, 860 + 14 * (1 - k), "CICIDS2017", boyut=40, kalin=True, renk=R["vurgu"],
              alfa=a_rozet)
        metin(ax, 960, 805 + 14 * (1 - k), "etiketli ağ trafiği veri seti  ·  iki gün", boyut=22,
              renk=R["soluk"], alfa=a_rozet)

    for i, pzt in enumerate((True, False)):
        k = cik(ara(t, c0 + 0.1 + 0.25 * i, c0 + 0.9 + 0.25 * i))
        if k <= 0.001:
            continue
        rect = KART_PZT if pzt else KART_CUM
        rect = (rect[0], rect[1] - 40 * (1 - k), rect[2], rect[3])
        if pzt:
            rect = _lerp(rect, DOSYA, don)
            alfa = k * (1 - ara(don, 0.3, 0.75))
            ic = k * (1 - ara(don, 0.0, 0.35))
        else:
            rect = (rect[0] + 120 * don, rect[1], rect[2], rect[3])
            alfa = k * (1 - ara(don, 0.0, 0.6))
            ic = alfa
        if alfa > 0.001:
            _gun_karti(ax, rect, alfa, ic, pzt, t, cumleler, veri)

    # ---- Faz 2: Zeek dönüşümü
    a_dosya = yumusak(ara(don, 0.4, 0.95))
    _dosya(ax, a_dosya, veri)
    a_huni = belir(t, c2 + 0.4, 0.6)
    a_paket = belir(t, c2 + 0.7, 0.6)
    a_tablo = belir(t, c2 + 0.9, 0.6)
    _paketler(ax, t, a_paket)
    _huni(ax, a_huni, t, belir(t, c2 + 1.3, 0.5))
    if a_paket > 0.001:
        metin(ax, (DOSYA[0] + DOSYA[2] + HUNI_X0) / 2 + 10, HUNI_Y + HUNI_AGIZ + 30,
              "paketler (temsilî)", boyut=20, renk=R["soluk"], alfa=a_paket)

    # satır yazım hızı: cümle 2'de ~1.4 satır/sn, cümle 3'te hızlanır (en fazla ~5 satır/sn)
    ts = c2 + 1.4
    n = 1.4 * max(0.0, min(t, c3) - ts)
    if t > c3:
        d = t - c3
        n += 1.4 * d + 1.8 * d * d / (1 + 0.5 * d)
    c2_cumle = cumleler[2][2] if len(cumleler) > 2 else ""
    vurgu = {}
    for j, kel in ((1, "kim,"), (2, "kime"), (3, "port"), (5, "veri")):
        kes = _kelime_kesri(c2_cumle, kel, 0.6)
        tj = c2 + (cumle_son(cumleler, 2) - c2) * kes - 0.15
        vurgu[j] = ara(t, tj, tj + 0.45)
    _tablo(ax, t, a_tablo, n, vurgu)

    # ---- Faz 3: sayaçlar
    c3_cumle = cumleler[3][2] if len(cumleler) > 3 else ""
    def kelime_sonu(kel, vars_):
        i = c3_cumle.find(kel)
        kes = vars_ if i < 0 else (i + len(kel)) / max(len(c3_cumle), 1)
        return c3 + (c3s - c3) * kes
    _sayaclar(ax, t, c3 - 0.1, kelime_sonu("saniyede", 0.5), kelime_sonu("bağlantıya", 0.85), veri)
