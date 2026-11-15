"""Sorun: cihazların farklı alışkanlıkları, tek eşiğin yanlış alarmı ve araştırma sorusu.

Üç cihaz (bir sunucu, iki istemci) satır satır dizilir. Solda her cihazın paket
akışı (yoğunluğu farklı), sağda dakikadaki bağlantı sayısını gösteren logaritmik
çubuk ve sayaç. Tek bir ortak eşik çizgisi gelince sunucu kırmızı yanar; ardından
her cihaza kendi normali (kendi eşiği) verilir ve sunucu yeşile döner. Son cümlede
araştırma sorusu ekrana yazılır. Değerler temsilîdir.
"""
import colorsys
import math

import numpy as np

from ortak import (R, ara, belir, cihaz, cik, cizgi, cumle_bas, cumle_son, daire, kutu, metin,
                   yumusak, zipla)

# ---------------------------------------------------------------- yerleşim
CIHAZ_X = 170
SERIT = (240, 670)              # paket şeridi
CUBUK = (720, 1470)             # log çubuk ekseni (1 … 1000 bağlantı/dk)
SAYAC_X = 1500
DURUM_X = 1748
SATIR_Y0 = [760, 590, 420]      # başlangıç satır yükseklikleri
KAYMA = 120                     # son cümlede yukarı kayma
CUBUK_H = 46

# temsilî değerler: (ad, tür, bağlantı/dk, kendi eşiği, paket sayısı, hız, faz)
CIHAZLAR = [
    ("Sunucu", "sunucu", 420, 760, 16, 0.55, 0.0),
    ("İstemci A", "istemci", 12, 32, 3, 0.32, 1.3),
    ("İstemci B", "istemci", 6, 18, 2, 0.24, 2.6),
]
ORTAK_ESIK = 100

# paket ofsetleri ve şerit içi dikey sapmaları: modül yüklenirken bir kez
_RNG = np.random.default_rng(42)
PAKETLER = [(np.sort(_RNG.random(n)), _RNG.uniform(-9, 9, n)) for _, _, _, _, n, _, _ in CIHAZLAR]


def lx(v):
    """Bağlantı/dk değerini log ölçekte x pikseline çevirir."""
    v = max(v, 1.0)
    return CUBUK[0] + (CUBUK[1] - CUBUK[0]) * math.log10(v) / 3.0


def karisim(c1, c2, k):
    a = np.array([int(c1[i:i + 2], 16) for i in (1, 3, 5)], float)
    b = np.array([int(c2[i:i + 2], 16) for i in (1, 3, 5)], float)
    m = a * (1 - k) + b * k
    return "#" + "".join(f"{int(round(x)):02x}" for x in m)


def karisim_hls(c1, c2, k):
    """Kırmızı↔yeşil geçişi için HLS uzayında karışım: ara tonlar kahverengi değil turuncu-sarı olur."""
    h1, l1, s1 = colorsys.rgb_to_hls(*_rgb(c1))
    h2, l2, s2 = colorsys.rgb_to_hls(*_rgb(c2))
    if abs(h2 - h1) > 0.5:
        h2 += -1.0 if h2 > h1 else 1.0
    h = (h1 + (h2 - h1) * k) % 1.0
    r_, g_, b_ = colorsys.hls_to_rgb(h, l1 + (l2 - l1) * k, s1 + (s2 - s1) * k)
    return "#" + "".join(f"{int(round(255 * x)):02x}" for x in (r_, g_, b_))


def cip(ax, x, y, s, renk, alfa, boyut=21, g=None):
    """Ortası (x, y) olan renkli durum çipi."""
    alfa = min(max(alfa, 0.0), 1.0)
    if alfa <= 0.001:
        return
    g = g or 26 + 13.5 * len(s)
    kutu(ax, x - g / 2, y - 21, g, 42, renk=renk, alfa=0.95 * alfa, yaricap=21, lw=0, z=6)
    metin(ax, x, y, s, boyut=boyut, kalin=True, renk="white", alfa=alfa, zorder=7)


def ciz(ax, t, T, cumleler, veri):
    b0, b1, b2, b3 = (cumle_bas(cumleler, i) for i in range(4))
    s2, s3 = cumle_son(cumleler, 2), cumle_son(cumleler, 3)
    d2, d3 = max(s2 - b2, 1.0), max(s3 - b3, 1.0)

    # zaman vuruşları (cümlelere bağlı)
    t_cubuk = b1                        # çubuklar ve sayaçlar
    t_cizgi = b2 + 0.10 * d2            # ortak eşik çizgisi iner
    t_alarm = b2 + 0.50 * d2            # "olağan yoğunluk bile alarm"
    t_kay = b3                          # diyagram yukarı kayar, soru belirir
    t_kendi = b3 + 0.30 * d3            # "her cihaz için ayrı bir normal": kendi eşiği
    t_satir2 = b3 + 0.58 * d3           # "yanlış alarmları azaltır mı?"
    t_yesil = max(t_kendi + 0.7, b3 + 0.66 * d3)   # sunucu yeşile döner

    kay = yumusak(ara(t, t_kay, t_kay + 0.9))
    satir_y = [y + KAYMA * kay for y in SATIR_Y0]
    a_cubuk = belir(t, t_cubuk - 0.2, 0.6)
    buyu = cik(ara(t, t_cubuk, t_cubuk + 1.4))
    a_cizgi = belir(t, t_cizgi, 0.5) * (1 - belir(t, t_kendi, 0.6))
    in_cizgi = cik(ara(t, t_cizgi, t_cizgi + 0.7))
    a_kendi = belir(t, t_kendi, 0.6)
    alarm = belir(t, t_alarm, 0.4) * (1 - belir(t, t_yesil, 0.6))

    paket_xy, paket_renk, paket_alfa = [], [], []

    for i, (ad, tur, deger, kendi, n, hiz, faz) in enumerate(CIHAZLAR):
        y = satir_y[i]
        a = belir(t, b0 + 0.05 + 0.35 * i, 0.6)
        if a <= 0.001:
            continue
        sunucu = i == 0
        alarm_i = alarm if sunucu else 0.0
        renk = karisim_hls(R["normal"], R["alarm"], alarm_i)

        # cihaz simgesi ve adı
        cihaz(ax, CIHAZ_X, y, r=40 + 4 * zipla(ara(t, b0 + 0.35 * i, b0 + 0.35 * i + 0.6)) - 4,
              renk=renk, alfa=a, tur=tur)
        if alarm_i > 0.01:
            faz_h = ((t - t_alarm) % 1.2) / 1.2
            daire(ax, CIHAZ_X, y, 44 + 38 * faz_h, "none", kenar=R["alarm"],
                  alfa=0.8 * (1 - faz_h) * alarm_i, lw=3, z=3)
        metin(ax, SERIT[0] + 10, y + 34, ad, boyut=24, kalin=True, ha="left", alfa=a)

        # paket şeridi: yoğunluk cihaza göre farklı
        cizgi(ax, [SERIT[0], SERIT[1]], [y, y], renk=R["cizgi"], lw=3, alfa=a)
        ofs, dy = PAKETLER[i]
        a_p = belir(t, b0 + 0.4 + 0.35 * i, 0.6)
        prenk = renk if sunucu else R["vurgu"]
        for o, sapma in zip(ofs, dy):
            u = (t * hiz + o) % 1.0
            kenar = min(u / 0.08, (1 - u) / 0.08, 1.0)   # şerit uçlarında yumuşak sönme
            paket_xy.append((SERIT[0] + (SERIT[1] - SERIT[0]) * u, y + sapma))
            paket_renk.append(prenk)
            paket_alfa.append(a * a_p * kenar)

        # log çubuk: zemin + dolgu + sayaç
        if a_cubuk > 0.001:
            kutu(ax, CUBUK[0], y - CUBUK_H / 2, CUBUK[1] - CUBUK[0], CUBUK_H, renk=R["panel"],
                 kenar=R["cizgi"], alfa=a_cubuk, yaricap=10, lw=1.5, z=2)
            # kendi normal aralığı (yeşil gölge)
            if a_kendi > 0.001:
                g_k = (lx(kendi) - CUBUK[0]) * cik(ara(t, t_kendi, t_kendi + 0.8))
                kutu(ax, CUBUK[0], y - CUBUK_H / 2 - 8, g_k, CUBUK_H + 16, renk=R["normal"],
                     alfa=0.16 * a_kendi, yaricap=10, lw=0, z=2)
            dalga = 1 + 0.03 * math.sin(2 * math.pi * 0.25 * t + faz)
            v = deger * dalga
            uz = (lx(v) - CUBUK[0]) * buyu
            if sunucu and t >= t_yesil:
                dolgu = karisim_hls(R["alarm"], R["normal"], belir(t, t_yesil, 0.6))
            elif sunucu:
                dolgu = karisim(R["ortak"], R["alarm"], alarm_i)
            else:
                dolgu = karisim(R["ortak"], R["normal"], a_kendi)
            if uz > 1:
                kutu(ax, CUBUK[0] + 4, y - CUBUK_H / 2 + 6, max(uz - 4, 8), CUBUK_H - 12, renk=dolgu,
                     alfa=a_cubuk, yaricap=8, lw=0, z=3)
            # sayaç sabit (titreşim yok); yalnızca çubuk hafifçe nefes alır
            sayi = int(round(1 + (deger - 1) * buyu))
            metin(ax, SAYAC_X, y, f"{sayi}", boyut=30, kalin=True, ha="left", alfa=a_cubuk,
                  renk=karisim(R["yazi"], R["alarm"], alarm_i))
            metin(ax, SAYAC_X + 22 * len(str(sayi)) + 12, y - 2, "/ dk", boyut=20, ha="left",
                  renk=R["soluk"], alfa=a_cubuk)

            # kendi eşiği işareti
            if a_kendi > 0.001:
                xk = lx(kendi)
                cizgi(ax, [xk, xk], [y - CUBUK_H / 2 - 14, y + CUBUK_H / 2 + 14], renk=R["yazi"],
                      lw=4, alfa=a_kendi, z=5)

        # durum çipi
        if sunucu:
            # önce eski çip tamamen söner, sonra yenisi belirir (üst üste binme yok)
            a_yanlis = (belir(t, t_alarm, 0.4) * zipla(ara(t, t_alarm, t_alarm + 0.5)) ** 0.5
                        * (1 - belir(t, t_yesil, 0.3)))
            cip(ax, DURUM_X, y, "Yanlış alarm", R["alarm"], a_yanlis)
            a_ok = belir(t, t_yesil + 0.3, 0.35)
            cip(ax, DURUM_X, y + 10 * (1 - cik(ara(t, t_yesil + 0.3, t_yesil + 0.7))), "Normal",
                R["normal"], a_ok, g=200)
        else:
            a_ok = belir(t, t_alarm, 0.5)
            cip(ax, DURUM_X, y, "Normal", R["normal"], a_ok, g=200)

    # paketler tek scatter ile
    if paket_xy:
        xy = np.array(paket_xy)
        renkler = [(*_rgb(c), al) for c, al in zip(paket_renk, paket_alfa)]
        ax.scatter(xy[:, 0], xy[:, 1], s=150, c=renkler, edgecolors="none", zorder=4)

    # eksen etiketleri (en alt satırın altında)
    if a_cubuk > 0.001:
        ya = satir_y[-1] - CUBUK_H / 2 - 42
        for v, s in ((1, "1"), (10, "10"), (100, "100"), (1000, "1000")):
            x = lx(v)
            cizgi(ax, [x, x], [ya + 24, ya + 33], renk=R["soluk"], lw=2, alfa=a_cubuk)
            metin(ax, x, ya, s, boyut=20, renk=R["soluk"], alfa=a_cubuk)
        metin(ax, (CUBUK[0] + CUBUK[1]) / 2, ya - 36, "bağlantı / dakika (logaritmik ölçek)", boyut=20,
              renk=R["soluk"], alfa=a_cubuk * (1 - belir(t, t_kay, 0.3)))

    # tek ortak eşik çizgisi (yukarıdan iner)
    if a_cizgi > 0.001:
        xe = lx(ORTAK_ESIK)
        ust = satir_y[0] + CUBUK_H / 2 + 50 - 55 * kay
        alt = satir_y[-1] - CUBUK_H / 2 - 12
        cizgi(ax, [xe, xe], [ust, ust - (ust - alt) * in_cizgi], renk=R["dikkat"], lw=4, alfa=a_cizgi,
              z=6, linestyle=(0, (6, 4)))
        metin(ax, xe, ust + 26, f"Tek ortak eşik: {ORTAK_ESIK} / dk", boyut=22, kalin=True,
              renk=R["dikkat"], alfa=a_cizgi)

    # kendi eşiği açıklaması
    if a_kendi > 0.001:
        xk = lx(CIHAZLAR[0][3])
        metin(ax, xk, satir_y[0] + CUBUK_H / 2 + 40, "her cihazın kendi eşiği", boyut=22, kalin=True,
              renk=R["yazi"], alfa=a_kendi, ha="right")

    # araştırma sorusu
    a_s = belir(t, t_kay + 0.3, 0.7)
    if a_s > 0.001:
        yk = 190 - 20 * (1 - cik(ara(t, t_kay + 0.3, t_kay + 1.1)))
        kutu(ax, 160, yk, 1600, 200, renk=R["panel2"], kenar=R["vurgu"], alfa=0.97 * a_s, yaricap=22,
             lw=2.5, z=8)
        metin(ax, 210, yk + 158, "PROJENİN SORUSU", boyut=20, kalin=True, ha="left", renk=R["vurgu"],
              alfa=a_s, zorder=9)
        metin(ax, 960, yk + 96, "Her cihaz için ayrı bir normal davranış öğrenmek,", boyut=34,
              alfa=a_s * belir(t, t_kay + 0.6, 0.6), zorder=9)
        metin(ax, 960, yk + 42, "yanlış alarmları azaltır mı?", boyut=36, kalin=True, renk=R["alarm"],
              alfa=a_s * belir(t, t_satir2, 0.6), zorder=9)

    # temsilî not
    metin(ax, 1860, 960 - 4, "temsilî değerler", boyut=17, renk=R["soluk"], ha="right", va="top",
          alfa=0.85 * belir(t, b0, 0.6))


def _rgb(c):
    return tuple(int(c[i:i + 2], 16) / 255 for i in (1, 3, 5))
