"""Film için ses efektleri ve fon müziği: tamamı numpy ile sentezlenir (dış dosya yok).

- Fon: yavaş akorlarla yumuşak bir pad (Am – F – C – G), düşük seviyede.
- Geçiş: her sahne başında hafif bir "whoosh".
- Belirme: her altyazı cümlesi başladığında yumuşak bir "tık".
- Olay sesleri: alarm, başarı, keşif ve veri işleme tıkırtıları; sahnelerdeki
  kilit anlara (cümle zamanlarından türetilen) bağlıdır.
"""
import numpy as np

SR = 44100


def _zarf(n, atak=0.005, bırak=None, sr=SR):
    t = np.arange(n) / sr
    z = np.minimum(t / max(atak, 1e-4), 1.0)
    if bırak:
        z *= np.exp(-t / bırak)
    return z


def _sinus(f, sure, faz=0.0):
    t = np.arange(int(sure * SR)) / SR
    if callable(f):
        return np.sin(2 * np.pi * np.cumsum(f(t)) / SR + faz)
    return np.sin(2 * np.pi * f * t + faz)


def _alcak_gecir(x, kesim):
    """Tek kutuplu alçak geçiren; kesim sabit ya da örnek başına dizi (Hz)."""
    kesim = np.broadcast_to(np.asarray(kesim, dtype=float), x.shape)
    a = np.exp(-2 * np.pi * kesim / SR)
    y = np.empty_like(x)
    onceki = 0.0
    for i in range(len(x)):
        onceki = (1 - a[i]) * x[i] + a[i] * onceki
        y[i] = onceki
    return y


# ---------------------------------------------------------------- efektler
def tik():
    n = int(0.09 * SR)
    t = np.arange(n) / SR
    x = np.sin(2 * np.pi * (1500 - 7000 * t) * t) * np.exp(-t / 0.018)
    return 0.16 * x


def pop():
    n = int(0.14 * SR)
    t = np.arange(n) / SR
    f = 620 * np.exp(-t / 0.05) + 320
    return 0.28 * np.sin(2 * np.pi * np.cumsum(f) / SR) * _zarf(n, 0.003, 0.045)


def whoosh(sure=0.9):
    n = int(sure * SR)
    rng = np.random.default_rng(7)
    gurultu = rng.standard_normal(n)
    t = np.arange(n) / SR
    kesim = 300 + 4200 * np.sin(np.pi * t / sure) ** 2
    x = _alcak_gecir(gurultu, kesim)
    zarf = np.sin(np.pi * np.clip(t / sure, 0, 1)) ** 2
    return 0.22 * x / (np.abs(x).max() + 1e-9) * zarf


def zil(frekanslar=(1318.5, 1975.5), sure=1.2, seviye=0.22):
    n = int(sure * SR)
    x = sum(_sinus(f, sure) * (0.6 ** i) for i, f in enumerate(frekanslar))
    x = x * _zarf(n, 0.004, sure / 4.5)
    return seviye * x / (np.abs(x).max() + 1e-9)


def alarm():
    """İki kısa uyarı tınısı (sert değil, yumuşak)."""
    bir = zil((987.8, 1480.0), 0.45, 0.24)
    bosluk = np.zeros(int(0.12 * SR))
    return np.concatenate([bir, bosluk, bir])


def basari():
    """Yükselen iki nota: düzelme / doğru sonuç."""
    a = zil((659.3, 1318.5), 0.5, 0.2)
    b = zil((987.8, 1975.5), 0.9, 0.22)
    x = np.zeros(int(0.15 * SR) + len(b))
    x[:len(a)] += a
    x[int(0.15 * SR):] += b
    return x


def kesif():
    """Merak uyandıran üç nota (keşif / bulgu)."""
    x = np.zeros(int(1.6 * SR))
    for i, f in enumerate((523.3, 659.3, 880.0)):
        z = zil((f, f * 2), 1.1, 0.17)
        bas = int(i * 0.16 * SR)
        x[bas:bas + len(z)] += z[: len(x) - bas]
    return x


def tikirti(sure=2.5, aralik=0.09):
    """Veri işleniyor hissi: hızlı, sessiz tıkırtılar."""
    x = np.zeros(int(sure * SR) + SR // 10)
    rng = np.random.default_rng(3)
    t = 0.0
    while t < sure:
        k = tik() * (0.35 + 0.25 * rng.random())
        i = int(t * SR)
        x[i:i + len(k)] += k
        t += aralik * (0.7 + 0.6 * rng.random())
    return x


def kapanis():
    x = np.zeros(int(3.2 * SR))
    for i, f in enumerate((440.0, 554.4, 659.3, 880.0)):
        z = zil((f, f * 2, f * 3), 2.4, 0.15)
        bas = int(i * 0.22 * SR)
        x[bas:bas + len(z)] += z[: len(x) - bas]
    return x


# ---------------------------------------------------------------- fon müziği
AKORLAR = [  # (kök, üçlü, beşli) Hz — Am, F, C, G
    (110.0, 130.8, 164.8), (87.3, 110.0, 130.8), (130.8, 164.8, 196.0), (98.0, 123.5, 146.8),
]


def fon(sure, akor_suresi=8.0, seviye=0.07):
    n = int(sure * SR)
    t = np.arange(n) / SR
    sol = np.zeros(n)
    sag = np.zeros(n)
    for k in range(int(np.ceil(sure / akor_suresi)) + 1):
        kok = AKORLAR[k % len(AKORLAR)]
        a = int(k * akor_suresi * SR)
        b = min(n, int((k + 1) * akor_suresi * SR) + int(2.0 * SR))   # 2 sn örtüşme
        if a >= n:
            break
        tt = t[a:b] - t[a]
        uz = (b - a) / SR
        zarf = np.minimum(tt / 2.0, 1.0) * np.minimum((uz - tt) / 2.0, 1.0)
        for i, f in enumerate(kok + (kok[0] * 2,)):
            for detune, kanal in ((-0.6, sol), (0.6, sag)):
                kanal[a:b] += np.sin(2 * np.pi * (f + detune) * tt + i) * zarf * (0.5 if i == 3 else 1.0)
    # yavaş nefes alan genlik ve yumuşak başlangıç/bitiş
    nefes = 0.85 + 0.15 * np.sin(2 * np.pi * t / 11.0)
    uc = np.minimum(t / 3.0, 1.0) * np.minimum((sure - t) / 4.0, 1.0)
    olcek = seviye / (np.abs(sol).max() + 1e-9)
    return np.stack([sol * nefes * uc * olcek, sag * nefes * uc * olcek], axis=1)


# ---------------------------------------------------------------- sahne ipuçları
def ipuclari(sahne_id, cumleler):
    """Sahne içi (zaman, efekt) listesi. cumleler: [(bas, son, metin), ...]"""
    b = [c[0] for c in cumleler]
    d = [c[1] - c[0] for c in cumleler]
    ip = []
    if sahne_id == "s01_acilis":
        ip += [(0.9, "pop"), (b[1], "alarm")]
    elif sahne_id == "s02_sorun":
        t_alarm = b[2] + 0.50 * d[2]
        t_yesil = max(b[3] + 0.30 * d[3] + 0.7, b[3] + 0.66 * d[3])
        ip += [(t_alarm, "alarm"), (t_yesil, "basari")]
    elif sahne_id == "s03_veri":
        ip += [(b[2] + 0.3, "tikirti"), (b[3] + 0.2, "tikirti")]
    elif sahne_id == "s04_ozellikler":
        ip += [(b[1] + 0.2, "tikirti")]
    elif sahne_id == "s06_isolation":
        ip += [(b[1] + 0.35 * d[1], "pop")]
    elif sahne_id == "s07_esik":
        ip += [(b[2] + 0.3, "basari")]
    elif sahne_id == "s08_cuma":
        ip += [(b[1] + 0.2, "alarm")]
    elif sahne_id == "s09_etiket":
        ip += [(b[0] + 0.2, "kesif"), (b[3] + 0.4, "basari")]
    elif sahne_id == "s10_sonuclar":
        ip += [(b[1] + 0.4, "pop"), (b[2] + 0.4, "pop"), (b[4] + 0.2, "kesif")]
    elif sahne_id == "s12_kapanis":
        ip += [(cumleler[-1][1] + 0.3, "kapanis")]
    return ip


EFEKTLER = {"tik": tik, "pop": pop, "whoosh": whoosh, "alarm": alarm, "basari": basari,
            "kesif": kesif, "tikirti": tikirti, "kapanis": kapanis}


def film_sesi(zamanlama):
    """Bütün filmin stereo (n, 2) ses izi, -1…1 aralığında."""
    toplam = sum(z["T"] for z in zamanlama) + 1.0
    iz = fon(toplam)
    onbellek = {}

    def ekle(t, ad, seviye=1.0, pan=0.0):
        if ad not in onbellek:
            onbellek[ad] = EFEKTLER[ad]()
        x = onbellek[ad] * seviye
        i = int(t * SR)
        if i < 0 or i >= len(iz):
            return
        x = x[: len(iz) - i]
        iz[i:i + len(x), 0] += x * (1 - max(pan, 0))
        iz[i:i + len(x), 1] += x * (1 + min(pan, 0))

    for k, z in enumerate(zamanlama):
        o = z["film_bas"]
        if k > 0:
            ekle(o - 0.45, "whoosh", 0.9)
        for j, (bas, _, *_r) in enumerate(z["cumleler"]):
            ekle(o + bas - 0.05, "tik", 0.8, pan=(-0.25 if j % 2 else 0.25))
        for t, ad in ipuclari(z["id"], [(c[0], c[1], c[2]) for c in z["cumleler"]]):
            ekle(o + t, ad)
    tepe = np.abs(iz).max()
    return iz * (0.85 / tepe) if tepe > 0 else iz   # tepe -1,4 dBFS
