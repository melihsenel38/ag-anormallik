"""Alarm eşiği: doğrulama verisinde puan histogramı, %1 bütçeye göre eşik, üç yöntem, Cuma kilidi."""
import numpy as np
from matplotlib.collections import PolyCollection
from matplotlib.patches import Arc, Rectangle

from ortak import (R, YONTEM_AD, YONTEM_RENK, ara, belir, cik, cizgi, cumle_bas, cumle_son, kutu,
                   metin, ok, yukle_veri, yumusak, zipla)

# ---------------------------------------------------------------- sabit (modül yüklenirken bir kez)
_rng = np.random.default_rng(42)


def _tr_sayi(n):
    """3024 -> '3.024'"""
    return f"{n:,}".replace(",", ".")


def _tr_yuzde(x, basamak=1):
    """0.0123 -> '%1,2'"""
    s = f"{x * 100:.{basamak}f}".replace(".", ",")
    return "%" + s


def _histogram(ornek, kutu_sayisi, ust_q=0.9995):
    ust = float(np.quantile(ornek, ust_q))
    kenar = np.linspace(0, ust, kutu_sayisi + 1)
    say, _ = np.histogram(np.clip(ornek, 0, ust), kenar)
    yuk = np.sqrt(say) / np.sqrt(say.max())          # kuyruk görünsün diye karekök ölçek
    return kenar, yuk, np.sort(ornek)


# Ana histogram: doğrulama pencere sayısı kadar temsilî, sağa çarpık puan
_DOG_PENCERE = yukle_veri()["sayilar"]["dogrulama_pencere"]
ANA_ORNEK = _rng.gamma(2.2, 1.0, _DOG_PENCERE)
ANA_KENAR, ANA_YUK, ANA_SIRALI = _histogram(ANA_ORNEK, 46)

# Üç yöntem için üç ayrı temsilî dağılım
KUCUK = {
    "sabit_esik": _histogram(_rng.gamma(1.5, 1.0, _DOG_PENCERE), 30),
    "ortak_if": _histogram(_rng.gamma(3.0, 1.0, _DOG_PENCERE), 30),
    "cihaz_bazli_if": _histogram(_rng.lognormal(0.6, 0.55, _DOG_PENCERE), 30),
}

# Yerleşim
HX, HY, HG, HH = 170, 290, 1060, 400        # ana histogram alanı
SAG_X = 1330                                # sağ bilgi paneli
ZC_Y = 860                                  # Pazartesi zaman çizgisi
ZC_X0, ZC_X1 = 170, 1750
ZC_ORAN = 5 / 8                             # ilk 5 saat eğitim, son 3 saat doğrulama


def _esik_q(veri):
    """Seçilen %1 bütçesine karşılık gelen eşik yüzdeliği (meta'dan)."""
    m = veri["uygulama"]["meta"]
    i = m["butceler"].index(0.01)
    return m["butceler"][i], m["esikler"]["cihaz_bazli_if"][i]


def _dikdortgen(ax, x, y, w, h, renk, alfa, z=3):
    """Çok sayıda dikdörtgeni tek PolyCollection olarak çizer (ax.bar'dan çok hızlı)."""
    x = np.asarray(x, float)
    h = np.broadcast_to(np.asarray(h, float), x.shape)
    w = np.broadcast_to(np.asarray(w, float), x.shape)
    y = np.broadcast_to(np.asarray(y, float), x.shape)
    v = np.stack([np.stack([x, y], 1), np.stack([x + w, y], 1), np.stack([x + w, y + h], 1),
                  np.stack([x, y + h], 1)], 1)
    ax.add_collection(PolyCollection(v, facecolors=renk, edgecolors="none", alpha=alfa, zorder=z),
                      autolim=False)


def _barlar(ax, x0, y0, g, h, kenar, yuk, esik, alfa, buyume=1.0, renk=None, sol_buyume=None):
    """Histogram çubukları; eşiğin sağındaki kısım kırmızı."""
    ust = kenar[-1]
    n = len(yuk)
    sol = x0 + g * kenar[:-1] / ust
    gen = g * (kenar[1] - kenar[0]) / ust
    if sol_buyume is not None:  # soldan sağa sırayla yükselme
        k = np.clip(sol_buyume * (n + 8) - np.arange(n), 0, 8) / 8
        k = k * k * (3 - 2 * k)
    else:
        k = np.full(n, buyume)
    hs = yuk * h * k
    _dikdortgen(ax, sol, y0, gen * 0.88, hs, renk or R["vurgu"], 0.85 * alfa)
    if esik is not None:
        ex = x0 + g * min(esik, ust) / ust
        sag = sol + gen * 0.88
        m = sag > ex
        if m.any():
            bas = np.maximum(sol[m], ex)
            _dikdortgen(ax, bas, y0, sag[m] - bas, hs[m], R["alarm"], alfa, z=4)
        return ex
    return None


def _kilit(ax, x, y, s, renk, alfa):
    """Basit kilit simgesi: gövde + kemer."""
    if alfa <= 0.001:
        return
    ax.add_patch(Arc((x, y + s * 0.45), s * 1.1, s * 1.3, theta1=0, theta2=180, lw=s * 0.16,
                     color=renk, alpha=alfa, zorder=12))
    cizgi(ax, [x - s * 0.55, x - s * 0.55], [y + s * 0.1, y + s * 0.45], renk=renk, lw=s * 0.16,
          alfa=alfa, z=12)
    cizgi(ax, [x + s * 0.55, x + s * 0.55], [y + s * 0.1, y + s * 0.45], renk=renk, lw=s * 0.16,
          alfa=alfa, z=12)
    kutu(ax, x - s * 0.85, y - s * 0.75, s * 1.7, s * 1.0, renk=renk, alfa=alfa, yaricap=s * 0.15, z=13)
    ax.add_patch(Rectangle((x - s * 0.07, y - s * 0.5), s * 0.14, s * 0.35, fc=R["arka"], ec="none",
                           alpha=alfa, zorder=14))


def ciz(ax, t, T, cumleler, veri):
    sayilar = veri["sayilar"]
    meta = veri["uygulama"]["meta"]
    butce, esik_yuzdelik = _esik_q(veri)
    c0, c1, c2 = (cumle_bas(cumleler, i) for i in range(3))
    s1 = cumle_son(cumleler, 1)
    s2 = cumle_son(cumleler, 2)

    # Bölüm 3'te ilk iki bölümün öğeleri çekilir
    cekil = yumusak(ara(t, c2 - 0.15, c2 + 0.45))
    a_ilk = 1 - cekil

    # ------------------------------------------------ 1) Pazartesi zaman çizgisi
    a_zc = belir(t, max(c0 - 0.6, 0.2), 0.6) * a_ilk
    if a_zc > 0.001:
        xb = ZC_X0 + (ZC_X1 - ZC_X0) * ZC_ORAN
        kutu(ax, ZC_X0, ZC_Y - 26, xb - ZC_X0 - 6, 52, renk=R["panel2"], alfa=a_zc, yaricap=12)
        vurgu = belir(t, c0 + 0.6, 0.6)
        kutu(ax, xb, ZC_Y - 26, ZC_X1 - xb, 52, renk=R["panel2"], kenar=R["dikkat"], lw=2 + vurgu,
             alfa=a_zc, yaricap=12, z=2)
        if vurgu > 0:
            kutu(ax, xb, ZC_Y - 26, ZC_X1 - xb, 52, renk=R["dikkat"], alfa=0.28 * vurgu * a_zc, yaricap=12, z=2)
        metin(ax, ZC_X0 - 0, ZC_Y + 52, "Pazartesi (yalnızca normal trafik)", boyut=22, renk=R["soluk"],
              ha="left", alfa=a_zc)
        metin(ax, (ZC_X0 + xb) / 2, ZC_Y, f"Eğitim · ilk 5 saat · {_tr_sayi(sayilar['egitim_pencere'])} pencere",
              boyut=21, renk=R["soluk"], alfa=a_zc)
        metin(ax, (xb + ZC_X1) / 2, ZC_Y,
              f"Doğrulama · son 3 saat · {_tr_sayi(sayilar['dogrulama_pencere'])} pencere",
              boyut=21, kalin=True, renk=R["yazi"], alfa=a_zc)

    # ------------------------------------------------ 2) histogram
    a_h = belir(t, c0 + 0.9, 0.6) * a_ilk
    buyu = ara(t, c0 + 0.9, c0 + 2.8)
    if a_h > 0.001:
        # akış oku: doğrulama bölmesinden histograma
        xb = ZC_X0 + (ZC_X1 - ZC_X0) * ZC_ORAN
        ok_a = belir(t, c0 + 0.7, 0.5) * a_ilk
        ok(ax, (xb + ZC_X1) / 2 - 120, ZC_Y - 34, HX + HG * 0.62, HY + HH + 30, renk=R["dikkat"],
           alfa=0.75 * ok_a, lw=2.5, egri=-0.12)

        # eksen
        cizgi(ax, [HX - 10, HX + HG + 10], [HY, HY], renk=R["cizgi"], lw=2.5, alfa=a_h)
        metin(ax, HX + HG, HY - 32, "anormallik puanı →", boyut=20, renk=R["soluk"], ha="right", alfa=a_h)
        metin(ax, HX, HY - 32, "düşük", boyut=18, renk=R["soluk"], ha="left", alfa=a_h)
        metin(ax, HX - 30, HY + HH * 0.5, "pencere sayısı", boyut=19, renk=R["soluk"], rotation=90, alfa=a_h)
        metin(ax, HX, HY + HH + 30, "temsilî görsel", boyut=15, renk=R["soluk"], ha="left",
              alfa=0.8 * a_h, style="italic")

        # eşik: 2. cümlede sağdan sola kayar
        q = esik_yuzdelik / 100.0
        esik_hedef = float(np.quantile(ANA_ORNEK, q))
        ust = ANA_KENAR[-1]
        kay = yumusak(ara(t, c1 + 0.3, c1 + 0.3 + 0.55 * (s1 - c1)))
        a_e = belir(t, c1, 0.4)
        esik = None
        if a_e > 0.001:
            esik = ust * 1.0 + (esik_hedef - ust * 1.0) * kay
        ex = _barlar(ax, HX, HY, HG, HH, ANA_KENAR, ANA_YUK, esik, a_h, sol_buyume=buyu)
        if ex is not None:
            ea = a_e * a_ilk
            cizgi(ax, [ex, ex], [HY - 8, HY + HH + 10], renk=R["alarm"], lw=4, alfa=ea, z=6)
            # eşiğin sağındaki pay (veriden, anlık)
            pay = 1 - np.searchsorted(ANA_SIRALI, esik, side="right") / len(ANA_SIRALI)
            if kay >= 0.999:
                pay = 1 - q   # durduğu yer tam bütçe
            metin(ax, ex - 16, HY + HH - 10, "eşik", boyut=22, kalin=True, renk=R["alarm"], ha="right",
                  alfa=ea)
            metin(ax, ex - 16, HY + HH - 48, f"sağında: {_tr_yuzde(pay)}", boyut=22, renk=R["yazi"],
                  ha="right", alfa=ea, zorder=7)
            # durunca bütçe etiketi
            a_b = zipla(ara(t, c1 + 0.3 + 0.55 * (s1 - c1), c1 + 0.9 + 0.55 * (s1 - c1)))
            if a_b > 0.001:
                ya = HY + HH * 0.64
                kutu(ax, ex + 20, ya - 34, 388 * a_b, 68, renk=R["panel"], kenar=R["alarm"],
                     alfa=0.95 * ea * min(a_b, 1), yaricap=14, z=7)
                metin(ax, ex + 36, ya, f"{_tr_yuzde(butce, 0)} yanlış alarm bütçesi", boyut=22, kalin=True,
                      renk=R["alarm"], ha="left", alfa=ea * ara(a_b, 0.6, 1.0), zorder=8)
                a_k2 = ea * ara(a_b, 0.6, 1.0)
                yk = HY - 66
                cizgi(ax, [HX, ex - 8], [yk, yk], renk=R["normal"], lw=4, alfa=a_k2)
                cizgi(ax, [ex + 8, HX + HG], [yk, yk], renk=R["alarm"], lw=4, alfa=a_k2)
                for xx, rr in ((HX, R["normal"]), (ex - 8, R["normal"]), (ex + 8, R["alarm"]),
                               (HX + HG, R["alarm"])):
                    cizgi(ax, [xx, xx], [yk - 10, yk + 10], renk=rr, lw=4, alfa=a_k2)
                metin(ax, (HX + ex) / 2, yk - 32,
                      f"normal pencerelerin {_tr_yuzde(1 - butce, 0)}'u: alarm yok",
                      boyut=22, renk=R["normal"], alfa=a_k2)
                metin(ax, (ex + HX + HG) / 2, yk - 32, f"{_tr_yuzde(butce, 0)}: yanlış alarm", boyut=22,
                      renk=R["alarm"], alfa=a_k2)

    # ------------------------------------------------ sağ panel: 1. cümle bilgi / 2. cümle bütçe tablosu
    a_p1 = belir(t, c0 + 1.4, 0.6) * (1 - belir(t, c1 - 0.2, 0.5))
    if a_p1 > 0.001:
        kutu(ax, SAG_X, HY, 420, HH, renk=R["panel"], alfa=0.9 * a_p1)
        metin(ax, SAG_X + 210, HY + HH - 60, "Doğrulama verisi", boyut=26, kalin=True, alfa=a_p1)
        metin(ax, SAG_X + 210, HY + HH - 170, _tr_sayi(sayilar["dogrulama_pencere"]), boyut=56, kalin=True,
              renk=R["dikkat"], alfa=a_p1)
        metin(ax, SAG_X + 210, HY + HH - 235, "normal pencere", boyut=22, renk=R["soluk"], alfa=a_p1)
        metin(ax, SAG_X + 210, HY + 70, "eğitimde kullanılmadı", boyut=21, renk=R["soluk"], alfa=a_p1)

    a_p2 = belir(t, c1 + 0.1, 0.6) * a_ilk
    if a_p2 > 0.001:
        kutu(ax, SAG_X, HY, 420, HH, renk=R["panel"], alfa=0.9 * a_p2)
        metin(ax, SAG_X + 210, HY + HH - 50, "Bütçe → eşik", boyut=26, kalin=True, alfa=a_p2)
        metin(ax, SAG_X + 40, HY + HH - 105, "yanlış alarm", boyut=18, renk=R["soluk"], ha="left", alfa=a_p2)
        metin(ax, SAG_X + 380, HY + HH - 105, "yüzdelik", boyut=18, renk=R["soluk"], ha="right", alfa=a_p2)
        for i, (b, e) in enumerate(zip(meta["butceler"], meta["esikler"]["cihaz_bazli_if"])):
            a_s = belir(t, c1 + 0.3 + 0.25 * i, 0.5) * a_p2
            y = HY + HH - 170 - i * 72
            sec = abs(b - butce) < 1e-9
            if sec:
                kutu(ax, SAG_X + 20, y - 30, 380, 60, renk=R["panel2"], kenar=R["alarm"], lw=2.5,
                     alfa=a_s, yaricap=12, z=2)
            e_s = (f"{e:.1f}".replace(".", ",")).rstrip("0").rstrip(",")
            metin(ax, SAG_X + 45, y, _tr_yuzde(b, 1 if b * 100 % 1 else 0), boyut=26, kalin=sec,
                  renk=R["alarm"] if sec else R["yazi"], ha="left", alfa=a_s, zorder=3)
            metin(ax, SAG_X + 210, y, "→", boyut=24, renk=R["soluk"], alfa=a_s, zorder=3)
            metin(ax, SAG_X + 375, y, f"{e_s}.", boyut=26, kalin=sec,
                  renk=R["alarm"] if sec else R["yazi"], ha="right", alfa=a_s, zorder=3)

    # ------------------------------------------------ 3) üç yöntem, hepsi %1
    a_k = belir(t, c2 + 0.45, 0.6)
    if a_k > 0.001:
        q = esik_yuzdelik / 100.0
        bas_y = 470
        metin(ax, 960, 905, f"Üç yöntem, aynı yanlış alarm bütçesi: {_tr_yuzde(butce, 0)}", boyut=32,
              kalin=True, alfa=a_k)
        pg, ph, bos = 540, 330, 60
        x0 = (1920 - 3 * pg - 2 * bos) / 2
        for i, y_ad in enumerate(meta["yontemler"]):
            a_i = cik(ara(t, c2 + 0.5 + 0.3 * i, c2 + 1.4 + 0.3 * i))
            if a_i <= 0.001:
                continue
            px = x0 + i * (pg + bos)
            py = bas_y + 30 * (1 - a_i)
            renk = YONTEM_RENK[y_ad]
            kutu(ax, px, py, pg, ph, renk=R["panel"], kenar=renk, lw=2.5, alfa=0.95 * a_i)
            metin(ax, px + pg / 2, py + ph - 38, YONTEM_AD[y_ad], boyut=26, kalin=True, renk=renk, alfa=a_i)
            kenar, yuk, sirali = KUCUK[y_ad]
            hedef = float(np.quantile(sirali, q))
            kay = yumusak(ara(t, c2 + 1.0 + 0.3 * i, c2 + 2.2 + 0.3 * i))
            esik = kenar[-1] + (hedef - kenar[-1]) * kay
            bx, by, bg, bh = px + 30, py + 40, pg - 60, ph - 120
            cizgi(ax, [bx, bx + bg], [by, by], renk=R["cizgi"], lw=2, alfa=a_i)
            ex = _barlar(ax, bx, by, bg, bh, kenar, yuk, esik, a_i, buyume=cik(ara(t, c2 + 0.6 + 0.3 * i,
                                                                                c2 + 1.4 + 0.3 * i)),
                         renk=R["soluk"])
            cizgi(ax, [ex, ex], [by - 4, by + bh + 6], renk=renk, lw=3.5, alfa=a_i, z=6)
            a_y = belir(t, c2 + 2.2 + 0.3 * i, 0.4) * a_i
            metin(ax, ex + 10, by + bh * 0.62, _tr_yuzde(butce, 0), boyut=24, kalin=True, renk=R["alarm"],
                  ha="left", alfa=a_y, zorder=7)
        metin(ax, 1920 - x0, bas_y - 26, "temsilî görsel", boyut=15, renk=R["soluk"], ha="right",
              alfa=0.8 * a_k, style="italic")

    # ------------------------------------------------ 4) Cuma kilidi
    kilit_t = c2 + 0.5 * (s2 - c2)
    a_c = belir(t, kilit_t, 0.6)
    if a_c > 0.001:
        cx, cy, cg, ch = 470, 195, 980, 200
        kutu(ax, cx, cy, cg, ch, renk=R["panel"], kenar=R["cizgi"], lw=2, alfa=0.95 * a_c)
        # Cuma verisini simgeleyen soluk sütunlar
        xs = np.linspace(cx + 40, cx + 330, 14)
        hs = 30 + 70 * np.abs(np.sin(np.arange(14) * 1.7))
        _dikdortgen(ax, xs - 7, cy + 40, 14, hs, R["cizgi"], a_c)
        metin(ax, cx + 185, cy + ch - 26, "Cuma (test)", boyut=20, renk=R["soluk"], alfa=a_c)
        k = zipla(ara(t, kilit_t + 0.2, kilit_t + 0.8))
        _kilit(ax, cx + 185, cy + 95 + 20 * (1 - k), 52 * max(k, 0.01), R["dikkat"], a_c * min(1, k * 1.5))
        metin(ax, cx + 400, cy + ch / 2 + 22, "Cuma'ya bakılarak ayar yok", boyut=28, kalin=True,
              ha="left", alfa=a_c)
        metin(ax, cx + 400, cy + ch / 2 - 24, "eşikler Pazartesi'de sabitlendi", boyut=21, renk=R["soluk"],
              ha="left", alfa=a_c)
