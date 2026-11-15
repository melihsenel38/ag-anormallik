"""Açılış: küçük bir ağ canlanır, proje başlığı ve alt başlık belirir."""
import math

from ortak import (R, belir, cihaz, cik, cizgi, cumle_bas, metin, paket, yumusak, ara, daire)

# Sahnenin sağında küçük bir ağ: merkezde sunucu, çevresinde istemciler
MERKEZ = (1530, 600)
UYDULAR = [(1530 + 200 * math.cos(a), 600 + 175 * math.sin(a))
           for a in [math.radians(d) for d in (90, 150, 210, 270, 330, 30)]]


def ciz(ax, t, T, cumleler, veri):
    # 1) Ağ çizimi soldan sağa canlanır
    for i, (x, y) in enumerate(UYDULAR):
        a = belir(t, 0.4 + 0.15 * i, 0.5)
        cizgi(ax, [MERKEZ[0], x], [MERKEZ[1], y], renk=R["cizgi"], lw=3, alfa=a)
    for i, (x, y) in enumerate(UYDULAR):
        a = belir(t, 0.4 + 0.15 * i, 0.5)
        alarm = i == 1 and t > cumle_bas(cumleler, 1)
        renk = R["alarm"] if alarm else R["normal"]
        cihaz(ax, x, y, r=30 + 4 * a, renk=renk, alfa=a)
        if alarm:  # alarm halkası atar
            faz = ((t - cumle_bas(cumleler, 1)) % 1.2) / 1.2
            daire(ax, x, y, 34 + 40 * faz, "none", kenar=R["alarm"], alfa=0.8 * (1 - faz), lw=3, z=3)
    cihaz(ax, *MERKEZ, r=46, renk=R["ortak"], tur="sunucu", alfa=belir(t, 0.2, 0.6))

    # Bağlantılarda akan paketler
    for i, (x, y) in enumerate(UYDULAR):
        if t > 1.4:
            ilerleme = ((t * 0.55 + i * 0.37) % 1.0)
            ters = i % 2 == 0
            paket(ax, *(MERKEZ if ters else (x, y)), *((x, y) if ters else MERKEZ), ilerleme,
                  renk=R["alarm"] if (i == 1 and t > cumle_bas(cumleler, 1)) else R["vurgu"], boyut=8,
                  alfa=belir(t, 1.4, 0.5))

    # 2) Başlık
    a = cik(ara(t, 0.6, 1.6))
    metin(ax, 140, 640 + 20 * (1 - a), "Cihaz Davranışına Dayalı", boyut=52, kalin=True, ha="left", alfa=a)
    metin(ax, 140, 560 + 20 * (1 - a), "Ağ Trafiği Anormallik Tespiti", boyut=52, kalin=True, ha="left",
          renk=R["vurgu"], alfa=a)
    a2 = belir(t, cumle_bas(cumleler, 1) - 0.2, 0.6)
    cizgi(ax, [140, 140 + 520 * yumusak(a2)], [490, 490], renk=R["alarm"], lw=5, alfa=a2)
    metin(ax, 140, 430, "Proje nasıl çalışır?", boyut=36, ha="left", renk=R["soluk"], alfa=a2)
