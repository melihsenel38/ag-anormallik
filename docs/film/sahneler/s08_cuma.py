"""Cuma: son test — gerçek veriyle Cuma günü zaman çizelgesi.

Oynatma imleci 09:00'dan 17:00'ye ilerler; cihaz bazlı IF'in alarm pencereleri
(puan > 99) imleç geçtikçe cihaz satırlarında belirir. Saldırı olayları (gerçek
etiketler) üstteki şeritte bant olarak açılır. Son cümlede etiketlere
'modele verilmez' kilidi takılır ve alarmlar etiketle karşılaştırılarak boyanır.
"""
from functools import lru_cache

import numpy as np
from matplotlib.collections import LineCollection
from matplotlib.patches import Rectangle

from ortak import (R, ara, belir, cik, cizgi, cumle_bas, cumle_son, daire, kutu, metin, yukle_veri,
                   yumusak, zipla)

X0, X1 = 330, 1800                 # zaman ekseni
SERIT_Y = {"Bot": 768, "PortScan": 734, "DDoS": 700}   # etiket şeridi satırlarının alt kenarı
SERIT_H = 26
CIHAZ_Y0, CIHAZ_Y1 = 310, 652      # cihaz satırları
EKSEN_Y = 270
ESIK = 99.0
TURLER = ["Bot", "DDoS", "PortScan"]


@lru_cache(maxsize=1)
def _hazirla():
    v = yukle_veri()["uygulama"]
    m = v["meta"]
    p = v["pencereler"]
    fark = m["utc_fark_sn"]
    # yerel saatin gün içindeki saniyesi = (baslangic + t + fark) mod 86400
    gun0 = (m["baslangic"] + fark) % 86400            # baslangic'ın yerel gün saniyesi
    ta, tb = 9 * 3600 - gun0 - 60, 17 * 3600 + 5 * 60 - gun0   # eksen: 08:59 – 17:05
    tl = np.array(p["t"], dtype=float)
    cih = np.array(p["cihaz"])
    puan = np.array(p["puan"]["cihaz_bazli_if"], dtype=float)
    etk = np.array(p["etiket"])
    # cihaz sırası: dışarıdan gelenler / güvenlik duvarı üstte, sonra iç IP'ler sayısal
    ips = [c["ip"] for c in v["cihazlar"]]

    def anahtar(i):
        ip = ips[i]
        if ":" in ip:                                  # IPv6 adresleri en alta
            return (2, [0], ip)
        parca = [int(x) for x in ip.split(".")]
        return (0 if parca[0] == 172 else 1, parca, ip)
    sira = sorted(range(len(ips)), key=anahtar)
    satir = np.empty(len(ips), dtype=int)
    satir[sira] = np.arange(len(ips))
    n = len(ips)
    adim = (CIHAZ_Y1 - CIHAZ_Y0) / (n - 1)
    ys_hepsi = CIHAZ_Y1 - satir[cih] * adim
    xs_hepsi = X0 + (tl - ta) / (tb - ta) * (X1 - X0)

    al = puan > ESIK
    alarm = {"x": xs_hepsi[al], "y": ys_hepsi[al], "t": tl[al], "etiket": etk[al]}
    # her cihazın etkin olduğu aralıklar (ardışık pencereler birleştirilir) → yatay şerit parçaları
    pw = m["pencere_sn"]
    parcalar = []
    for c in np.unique(cih):
        tt = np.sort(tl[cih == c])
        kir = np.where(np.diff(tt) > pw * 1.5)[0]
        baslar = np.r_[tt[0], tt[kir + 1]]
        sonlar = np.r_[tt[kir], tt[-1]] + pw
        y = CIHAZ_Y1 - satir[c] * adim
        for a_, b_ in zip(baslar, sonlar):
            parcalar.append((a_, b_, y))
    parcalar = np.array(parcalar)
    arka = {"t0": parcalar[:, 0], "t1": parcalar[:, 1], "y": parcalar[:, 2]}
    olaylar = []
    for o in v["olaylar"]:
        olaylar.append((o["tur"], o["bas"], o["son"]))
    ilk = {tur: min(o[1] for o in olaylar if o[0] == tur) for tur in TURLER}
    # en uzun Bot olayı (anlatımdaki "sabahtan itibaren")
    return {"son": m["bitis"] - m["baslangic"], "ta": ta, "tb": tb, "gun0": gun0, "alarm": alarm, "arka": arka, "olaylar": olaylar,
            "ilk": ilk, "n": n, "gun": m["gun"], "adim": adim}


def _x(d, ts):
    return X0 + (ts - d["ta"]) / (d["tb"] - d["ta"]) * (X1 - X0)


def _saat(d, ts):
    s = int(d["gun0"] + ts) % 86400
    return f"{s // 3600:02d}:{(s // 60) % 60:02d}"


def _hermite(u, p0, p1, v0, v1, h):
    u2, u3 = u * u, u * u * u
    return ((2 * u3 - 3 * u2 + 1) * p0 + (u3 - 2 * u2 + u) * h * v0
            + (-2 * u3 + 3 * u2) * p1 + (u3 - u2) * h * v1)


def _imlec(d, t, cumleler):
    """İmlecin zamanı (sn, baslangic'tan). 1. cümlede Bot başlangıcına kadar,
    2. cümlede günün sonuna kadar; hız sürekli (Hermite)."""
    ta_, tb_ = d["ta"], min(d["tb"], d["son"])   # imleç kaydın gerçek bitişinde (17:02) durur
    pb = d["ilk"]["Bot"] - 25 * 60 if d["ilk"]["Bot"] - 25 * 60 > ta_ else ta_ + 0.12 * (tb_ - ta_)
    # Bot'tan biraz önce: ikinci cümle başlarken imleç Bot'a yaklaşmış olur
    z0 = cumle_bas(cumleler, 0) + 0.4
    z1 = cumle_bas(cumleler, 1)
    z2 = cumle_son(cumleler, 1) - 0.2
    if z1 <= z0:
        z1 = z0 + 0.5
    if z2 <= z1:
        z2 = z1 + 0.5
    e1 = (pb - ta_) / (z1 - z0)
    e2 = (tb_ - pb) / (z2 - z1)
    vb = min(e2, 2.5 * e1, 2.5 * e2)
    if t <= z0:
        return ta_
    if t <= z1:
        return _hermite((t - z0) / (z1 - z0), ta_, pb, 0.0, vb, z1 - z0)
    if t <= z2:
        return _hermite((t - z1) / (z2 - z1), pb, tb_, vb, 0.0, z2 - z1)
    return tb_


def _kilit(ax, x, y, alfa, olcek=1.0):
    """Basit asma kilit simgesi."""
    if alfa <= 0.001:
        return
    g, h = 26 * olcek, 20 * olcek
    ax.add_patch(Rectangle((x - g / 2, y - h / 2), g, h, fc=R["dikkat"], ec="none", alpha=alfa, zorder=12))
    th = np.linspace(0, np.pi, 24)
    r = 8.5 * olcek
    ax.plot(x + r * np.cos(th), y + h / 2 + r * 0.25 + r * np.sin(th) * 1.05, color=R["dikkat"],
            lw=3.2 * olcek, alpha=alfa, zorder=12, solid_capstyle="round")
    ax.plot([x - r, x - r], [y + h / 2, y + h / 2 + r * 0.25], color=R["dikkat"], lw=3.2 * olcek,
            alpha=alfa, zorder=12)
    ax.plot([x + r, x + r], [y + h / 2, y + h / 2 + r * 0.25], color=R["dikkat"], lw=3.2 * olcek,
            alpha=alfa, zorder=12)
    daire(ax, x, y - 1 * olcek, 3.2 * olcek, R["panel"], kenar="none", alfa=alfa, lw=0, z=13)


def ciz(ax, t, T, cumleler, veri):
    d = _hazirla()
    b0, b1, b2 = (cumle_bas(cumleler, i) for i in range(3))
    a_giris = belir(t, 0.15, 0.7)
    tc = _imlec(d, t, cumleler)
    xc = _x(d, tc)

    # ---------------------------------------------------------- üst bilgi satırı
    a = cik(ara(t, 0.2, 1.0))
    metin(ax, 60, 918 + 12 * (1 - a), "Test günü: " + d["gun"].split(" (")[0], boyut=30, kalin=True,
          ha="left", alfa=a)
    metin(ax, 60, 874, "Saatler yerel saat (UTC−3) · gerçek veri", boyut=19, renk=R["soluk"], ha="left",
          alfa=a)
    # "Pazartesi: eğitim  →  Cuma: hiç görülmemiş test" çipi
    ac = zipla(ara(t, b0 + 0.3, b0 + 0.9))
    if ac > 0.001:
        kx, ky = 1000, 868
        kutu(ax, kx, ky, 820, 64, renk=R["panel"], kenar=R["cizgi"], alfa=0.95 * min(ac, 1), yaricap=16, z=5)
        metin(ax, kx + 28, ky + 32, "Eğitim: Pazartesi", boyut=21, renk=R["soluk"], ha="left",
              alfa=min(ac, 1), zorder=6)
        metin(ax, kx + 292, ky + 32, "→", boyut=24, renk=R["soluk"], alfa=min(ac, 1), zorder=6)
        metin(ax, kx + 330, ky + 32, "Test: Cuma (model hiç görmedi)", boyut=21, renk=R["yazi"],
              kalin=True, ha="left", alfa=min(ac, 1), zorder=6)

    # ---------------------------------------------------------- eksen ve ızgara
    kutu(ax, X0 - 20, CIHAZ_Y0 - 22, X1 - X0 + 40, CIHAZ_Y1 - CIHAZ_Y0 + 44, renk=R["panel"],
         alfa=0.55 * a_giris, yaricap=14, z=0)
    for s in range(9, 18):
        ts = s * 3600 - d["gun0"]
        x = _x(d, ts)
        cizgi(ax, [x, x], [EKSEN_Y + 10, SERIT_Y["Bot"] + SERIT_H], renk=R["cizgi"], lw=1, alfa=0.5 * a_giris,
              z=0)
        metin(ax, x, EKSEN_Y - 14, f"{s:02d}:00", boyut=20, renk=R["soluk"], alfa=a_giris)
    cizgi(ax, [X0, X1], [EKSEN_Y + 10, EKSEN_Y + 10], renk=R["soluk"], lw=2, alfa=a_giris)

    # sol etiketler
    metin(ax, 60, (CIHAZ_Y0 + CIHAZ_Y1) / 2 + 40, f"{d['n']} cihaz", boyut=26, kalin=True, ha="left",
          alfa=a_giris)
    metin(ax, 60, (CIHAZ_Y0 + CIHAZ_Y1) / 2 + 4, "her satır bir cihaz", boyut=19, renk=R["soluk"],
          ha="left", alfa=a_giris)
    # alarm göstergesi (lejant)
    ax.scatter([72], [(CIHAZ_Y0 + CIHAZ_Y1) / 2 - 42], s=110, c=R["cihaz"], alpha=a_giris, zorder=6,
               edgecolors="none")
    metin(ax, 90, (CIHAZ_Y0 + CIHAZ_Y1) / 2 - 42, "Cihaz bazlı IF", boyut=19, renk=R["cihaz"], ha="left",
          kalin=True, alfa=a_giris)
    metin(ax, 90, (CIHAZ_Y0 + CIHAZ_Y1) / 2 - 72, "alarmı (puan > 99)", boyut=19, renk=R["soluk"],
          ha="left", alfa=a_giris)

    # ---------------------------------------------------------- cihaz satırlarındaki pencereler
    ar = d["arka"]
    gor = ar["t0"] <= tc
    if gor.any():
        x0 = _x(d, ar["t0"][gor])
        x1 = np.maximum(_x(d, np.minimum(ar["t1"][gor], tc)), x0 + 1.5)
        y = ar["y"][gor]
        seg = np.stack([np.c_[x0, y], np.c_[x1, y]], axis=1)
        ax.add_collection(LineCollection(seg, colors=R["soluk"], linewidths=2.0, alpha=0.22 * a_giris,
                                         zorder=2, capstyle="butt"))

    al = d["alarm"]
    gor = al["t"] <= tc
    n_al = int(gor.sum())
    if n_al:
        gecen = (tc - al["t"][gor])                    # imleç geçeli kaç sn oldu
        pop = np.exp(-gecen / 1500.0)                  # yeni geçenler kısa süre büyük
        pop = pop * (1 - yumusak(ara(t, cumle_son(cumleler, 1), cumle_son(cumleler, 1) + 1.0)))
        boyut = 26 + 70 * pop
        # son cümlede renk: etiketle karşılaştırma
        k = yumusak(ara(t, b2 + 0.9, b2 + 1.9))
        renkler = np.tile(np.array([0.894, 0.341, 0.337, 0.9]), (n_al, 1))   # alarm kırmızısı
        if k > 0:
            et = al["etiket"][gor]
            hedef = np.tile(np.array([0.85, 0.89, 0.93, 0.55]), (n_al, 1))     # yanlış alarm: soluk açık
            for i, tur in enumerate(TURLER):
                h = R[tur].lstrip("#")
                rgb = [int(h[j:j + 2], 16) / 255 for j in (0, 2, 4)]
                hedef[et == i] = rgb + [0.95]
            renkler = renkler * (1 - k) + hedef * k
        ax.scatter(al["x"][gor], al["y"][gor], s=boyut, c=renkler, zorder=4, edgecolors="none")

    # ---------------------------------------------------------- etiket şeridi (gerçek etiketler)
    a_s = belir(t, b1 - 0.3, 0.6)
    a_etk = a_s
    metin(ax, 60, SERIT_Y["Bot"] + SERIT_H + 36, "Gerçek etiketler", boyut=21, kalin=True, ha="left",
          alfa=a_giris)
    for tur, y in SERIT_Y.items():
        kutu(ax, X0, y, X1 - X0, SERIT_H, renk=R["panel"], alfa=0.7 * a_giris, yaricap=6, z=1)
        # tür adı: imleç ilk olayına ulaşınca vurgulanır
        ulasti = tc >= d["ilk"][tur]
        vurgu = 0.0
        if ulasti and t >= b1:
            # ulaştığı an (yaklaşık) – imleç zamanını geri çözmek yerine mesafeye göre
            vurgu = 1.0
        metin(ax, X0 - 30, y + SERIT_H / 2, tur, boyut=21, kalin=True, ha="right",
              renk=R[tur] if vurgu else R["soluk"], alfa=a_giris)
    for tur, bas, son in d["olaylar"]:
        if bas > tc:
            continue
        xa = _x(d, bas)
        xb = max(_x(d, min(son, tc)), xa + 4)
        y = SERIT_Y[tur]
        ax.add_patch(Rectangle((xa, y + 3), xb - xa, SERIT_H - 6, fc=R[tur], ec="none",
                               alpha=0.95 * a_etk if a_etk > 0 else 0.5 * a_giris, zorder=3))
        # cihaz alanında soluk dikey vurgu
        if a_etk > 0 and t < b2 + 0.3:
            ax.add_patch(Rectangle((xa, CIHAZ_Y0 - 20), xb - xa, CIHAZ_Y1 - CIHAZ_Y0 + 40, fc=R[tur],
                                   ec="none", alpha=0.07 * a_etk * (1 - ara(t, b2 - 0.2, b2 + 0.3)),
                                   zorder=1))

    # 2. cümle: saldırı adları zaman çizelgesinin üstünde rozet olarak
    if t >= b1 - 0.3:
        for tur, metn in (("Bot", "Bot: sabahtan itibaren"), ("PortScan", "Port taraması"),
                          ("DDoS", "DDoS")):
            if tc < d["ilk"][tur]:
                continue
            x = _x(d, d["ilk"][tur])
            # rozet belirmesi imlecin olaya ulaşmasından sonraki ~20 dakikalık ilerlemeye bağlı
            ilerl = ara(tc - d["ilk"][tur], 0, 1800)
            ar_ = yumusak(ilerl) * (1 - ara(t, b2 - 0.2, b2 + 0.4))
            if ar_ <= 0.001:
                continue
            y = SERIT_Y[tur] + SERIT_H / 2
            gx = 22 + 12.5 * len(metn)
            xk = min(x + 12, X1 - gx) if tur == "Bot" else x - 12 - gx
            kutu(ax, xk, y - 19, gx, 38, renk=R[tur], alfa=0.95 * ar_, yaricap=10, z=8)
            metin(ax, xk + gx / 2, y, metn, boyut=19, kalin=True, renk="white", alfa=ar_, zorder=9)

    # ---------------------------------------------------------- imleç
    a_im = belir(t, b0 + 0.1, 0.4) * (1 - ara(t, b2 + 0.2, b2 + 0.8))
    if a_im > 0.001:
        cizgi(ax, [xc, xc], [EKSEN_Y + 10, SERIT_Y["Bot"] + SERIT_H + 8], renk="white", lw=2.5,
              alfa=0.9 * a_im, z=7)
        ax.scatter([xc], [EKSEN_Y + 10], s=120, c="white", alpha=a_im, zorder=7, edgecolors="none",
                   marker="v")
        kutu(ax, xc - 46, EKSEN_Y - 72, 92, 36, renk="white", alfa=0.95 * a_im, yaricap=10, z=8)
        metin(ax, xc, EKSEN_Y - 54, _saat(d, tc), boyut=20, kalin=True, renk=R["arka"], alfa=a_im,
              zorder=9)

    # alarm sayacı (sol sütun, lejantın altında)
    a_say = belir(t, b0 + 0.5, 0.5)
    metin(ax, 60, CIHAZ_Y0 + 44, f"{n_al}", boyut=34, kalin=True, ha="left", renk=R["cihaz"], alfa=a_say)
    metin(ax, 60, CIHAZ_Y0 + 6, "alarm penceresi", boyut=19, ha="left", renk=R["soluk"], alfa=a_say)

    # ---------------------------------------------------------- 3. cümle: modele verilmez
    a3 = zipla(ara(t, b2 + 0.1, b2 + 0.7))
    if a3 > 0.001:
        aa = min(a3, 1.0)
        # etiket şeridini çevreleyen kesik çerçeve
        ax.add_patch(Rectangle((X0 - 210, SERIT_Y["DDoS"] - 10), X1 - X0 + 230,
                               SERIT_Y["Bot"] + SERIT_H - SERIT_Y["DDoS"] + 20, fc="none", ec=R["dikkat"],
                               lw=2.5, ls=(0, (6, 5)), alpha=aa, zorder=10))
        # rozet
        rx, ry, rg = 1480, SERIT_Y["Bot"] + SERIT_H + 10 - 23, 290
        kutu(ax, rx, ry, rg, 46, renk=R["panel2"], kenar=R["dikkat"], alfa=aa, yaricap=12, z=11, lw=2)
        _kilit(ax, rx + 30, ry + 21, aa, olcek=0.85 + 0.15 * a3)
        metin(ax, rx + 56, ry + 23, "Modele verilmez", boyut=21, kalin=True, renk=R["dikkat"], ha="left",
              alfa=aa, zorder=12)
    # alarmların ölçümü: lejant
    a4 = belir(t, b2 + 1.0, 0.7)
    if a4 > 0.001:
        lx, ly = 900, EKSEN_Y - 54
        metin(ax, lx - 20, ly, "Yalnızca ölçüm için:", boyut=20, renk=R["soluk"], ha="right", alfa=a4)
        ax.scatter([lx + 10], [ly], s=110, c=R["Bot"], alpha=a4, zorder=6, edgecolors="none")
        ax.scatter([lx + 30], [ly], s=110, c=R["PortScan"], alpha=a4, zorder=6, edgecolors="none")
        metin(ax, lx + 48, ly, "saldırı penceresinde (doğru alarm)", boyut=20, ha="left", alfa=a4)
        ax.scatter([lx + 505], [ly], s=110, c="#d9e3ed", alpha=0.55 * a4, zorder=6, edgecolors="none")
        metin(ax, lx + 525, ly, "normal pencerede (yanlış)", boyut=20, ha="left", alfa=a4)
