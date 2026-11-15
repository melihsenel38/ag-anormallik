"""Film için ses efektleri ve fon müziği: tamamı numpy ile sentezlenir (dış dosya yok).

Tasarım: yumuşak, sinematik ve sakin.
- Fon: sıcak bir pad (Am – F – C – G), alt oktav ve yavaşça kıpırdayan üst tınılar.
- Sahne geçişi: kabaran havadar yükseliş → derin, yumuşak bas darbesi → parıltılı çan.
- Altyazı: neredeyse fısıltı düzeyinde cam tınılı dokunuş.
- Olaylar: marimba benzeri yumuşak alarm, yükselen başarı notaları, keşif arpeji,
  veri işlenirken hafif parıltı. Bütün efektler geniş bir yankıdan (konvolüsyon) geçer.
"""
from functools import lru_cache

import numpy as np

SR = 44100
RNG = np.random.default_rng(11)


# ---------------------------------------------------------------- temel yapı taşları
def _t(sure):
    return np.arange(int(sure * SR)) / SR


def _alcak_gecir_fft(x, kesim):
    """Yumuşak (kosinüs geçişli) alçak geçiren filtre, FFT ile."""
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    h = np.clip((kesim * 1.6 - f) / (kesim * 0.6), 0, 1)
    return np.fft.irfft(X * h, len(x))


def _bant(x, alt, ust):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    h = np.clip((f - alt * 0.7) / (alt * 0.3 + 1e-9), 0, 1) * np.clip((ust * 1.4 - f) / (ust * 0.4), 0, 1)
    return np.fft.irfft(X * h, len(x))


@lru_cache(maxsize=1)
def _yanki_ir(sure=3.2):
    """Geniş oda yankısı: üstel sönen, giderek koyulaşan stereo gürültü."""
    t = _t(sure)
    kanallar = []
    for k in range(2):
        g = np.random.default_rng(100 + k).standard_normal(len(t)) * np.exp(-t / 0.75)
        # yüksek frekanslar daha hızlı sönsün: iki bandın karışımı
        parlak = _bant(g, 1500, 9000) * np.exp(-t / 0.35)
        koyu = _alcak_gecir_fft(g, 1600)
        ir = koyu + 0.5 * parlak
        ir[: int(0.012 * SR)] *= np.linspace(0, 1, int(0.012 * SR))   # ön gecikme yumuşatma
        son = int(1.4 * SR)                                              # kuyruk sıfıra yumuşakça insin
        ir[-son:] *= 0.5 * (1 + np.cos(np.linspace(0, np.pi, son)))
        kanallar.append(ir / np.sqrt((ir ** 2).sum()))
    return np.stack(kanallar, axis=1)


def yankili(x, islak=0.45):
    """Mono efekti stereo yankıyla zenginleştirir (FFT konvolüsyon)."""
    ir = _yanki_ir()
    n = len(x) + len(ir)
    N = 1 << (n - 1).bit_length()
    X = np.fft.rfft(x, N)
    cikis = np.zeros((n, 2))
    for k in range(2):
        cikis[:, k] = np.fft.irfft(X * np.fft.rfft(ir[:, k], N), N)[:n]
    kuru = np.zeros((n, 2))
    kuru[: len(x)] = x[:, None]
    return (1 - islak) * kuru + islak * cikis * 1.8


def _nota(f, sure, sonum, harmonikler=((1, 1.0),), atak=0.004):
    t = _t(sure)
    x = sum(a * np.sin(2 * np.pi * f * h * t) * np.exp(-t * h ** 0.5 / sonum) for h, a in harmonikler)
    return _sondur(x * np.minimum(t / atak, 1.0))


def _sondur(x, oran=0.25):
    """Sesin son %25'ini kosinüsle sıfıra indir: kesilme tıkı olmasın."""
    n = max(int(len(x) * oran), 1)
    x = x.copy()
    x[-n:] *= 0.5 * (1 + np.cos(np.linspace(0, np.pi, n)))
    return x


def _norm(x, seviye):
    return seviye * x / (np.abs(x).max() + 1e-12)


# ---------------------------------------------------------------- efektler (stereo döner)
def dokunus():
    """Altyazı belirmesi: çok hafif cam tınısı."""
    x = _nota(2093.0, 0.6, 0.12, ((1, 1.0), (2.76, 0.25)), atak=0.002)
    return yankili(_norm(x, 0.05), islak=0.6)


def pop():
    """Yumuşak belirme: alçak, yuvarlak bir 'bup'."""
    t = _t(0.35)
    f = 260 + 220 * np.exp(-t / 0.03)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.09) * np.minimum(t / 0.006, 1)
    return yankili(_norm(_sondur(x), 0.16), islak=0.45)


def gecis():
    """Sahne geçişi; geçiş anı = dönen dizinin GECIS_ONCESI saniyesi."""
    once, sonra = GECIS_ONCESI, 3.6
    n = int((once + sonra) * SR)
    x = np.zeros(n)
    # 1) havadar yükseliş: koyu ve parlak gürültü katmanı arasında kesintisiz geçiş
    t = _t(once)
    g = RNG.standard_normal(len(t))
    koyu = _norm(_bant(g, 120, 600), 1.0)
    parlak = _norm(_bant(g, 600, 5000), 1.0)
    k = (t / once) ** 1.6
    yukselis = (koyu * (1 - k) + parlak * k) * (t / once) ** 2.4
    yukselis[-int(0.04 * SR):] *= np.linspace(1, 0.3, int(0.04 * SR))   # sınırda tık olmasın
    kabarma = np.zeros(n)
    kabarma[: len(t)] = _norm(yukselis, 0.16)
    i0 = len(t)
    # 2) parıltılı çan (geçişten hemen sonra, iki nota)
    for gecikme, f in ((0.04, 1567.98), (0.16, 2349.32)):
        c = _nota(f, 2.6, 0.9, ((1, 1.0), (2.0, 0.18), (3.01, 0.07)), atak=0.01)
        j = i0 + int(gecikme * SR)
        x[j:j + len(c)] += _norm(c, 0.08)[: n - j]
    cikis = yankili(x, islak=0.5)
    kuru_kabarma = yankili(kabarma, islak=0.18)
    cikis[: len(kuru_kabarma)] += kuru_kabarma[: len(cikis)]
    # 3) yumuşak derin darbe: yankısız, kuru; alçak frekans yankıda çamurlaşmasın
    tb = _t(1.6)
    darbe = np.sin(2 * np.pi * (46 + 26 * np.exp(-tb / 0.07)) * tb) * np.exp(-tb / 0.45)
    darbe *= np.minimum(tb / 0.015, 1)
    darbe = _norm(_sondur(darbe, 0.4), 0.22)
    cikis[i0:i0 + len(darbe)] += darbe[:, None]
    return cikis


GECIS_ONCESI = 1.3


def alarm():
    """Yumuşak marimba benzeri iki nota (dikkat çeker, rahatsız etmez)."""
    x = np.zeros(int(1.6 * SR))
    for gecikme, f in ((0.0, 880.0), (0.22, 1174.66)):
        n = _nota(f, 1.2, 0.22, ((1, 1.0), (3.9, 0.22), (9.2, 0.05)), atak=0.003)
        j = int(gecikme * SR)
        x[j:j + len(n)] += n
    return yankili(_norm(x, 0.2), islak=0.4)


def basari():
    """Yükselen yumuşak üçlü (çözülme hissi)."""
    x = np.zeros(int(2.4 * SR))
    for gecikme, f in ((0.0, 659.25), (0.12, 830.61), (0.24, 987.77)):
        n = _nota(f, 2.0, 0.6, ((1, 1.0), (2, 0.15), (3, 0.05)), atak=0.008)
        j = int(gecikme * SR)
        x[j:j + len(n)] += n
    return yankili(_norm(x, 0.17), islak=0.5)


def kesif():
    """Merak uyandıran, asılı kalan arpej."""
    x = np.zeros(int(3.0 * SR))
    for i, f in enumerate((523.25, 659.25, 783.99, 1046.5)):
        n = _nota(f, 2.4, 0.8, ((1, 1.0), (2, 0.2)), atak=0.01)
        j = int(i * 0.14 * SR)
        x[j:j + len(n)] += n[: len(x) - j]
    return yankili(_norm(x, 0.15), islak=0.55)


def parilti(sure=2.4):
    """Veri işleniyor: yumuşak, rastgele yüksek tınılı damlacıklar."""
    x = np.zeros(int((sure + 0.6) * SR))
    rng = np.random.default_rng(5)
    olcek = (1567.98, 1760.0, 2093.0, 2349.32, 2637.0, 3135.96)
    t = 0.0
    while t < sure:
        n = _nota(rng.choice(olcek), 0.4, 0.07, ((1, 1.0),), atak=0.002)
        j = int(t * SR)
        x[j:j + len(n)] += n * (0.4 + 0.6 * rng.random()) * np.sin(np.pi * t / sure)
        t += 0.06 + 0.08 * rng.random()
    return yankili(_norm(x, 0.08), islak=0.6)


def kapanis():
    """Kapanış: geniş, yavaş açılan akor + parıltı."""
    x = np.zeros(int(6.0 * SR))
    for i, f in enumerate((220.0, 329.63, 440.0, 554.37, 659.25, 880.0)):
        n = _nota(f, 5.0, 2.2, ((1, 1.0), (2, 0.12)), atak=0.35)
        j = int(i * 0.18 * SR)
        x[j:j + len(n)] += n[: len(x) - j]
    return yankili(_norm(x, 0.2), islak=0.55)


# ---------------------------------------------------------------- fon müziği
AKORLAR = [  # Am, F, C, G (kök, üçlü, beşli; Hz)
    (110.0, 130.81, 164.81), (87.31, 110.0, 130.81), (130.81, 164.81, 196.0), (98.0, 123.47, 146.83),
]


def fon(sure, akor_suresi=8.0, seviye=0.10):
    n = int(sure * SR)
    t = np.arange(n) / SR
    sol, sag = np.zeros(n), np.zeros(n)
    for k in range(int(np.ceil(sure / akor_suresi)) + 1):
        kok = AKORLAR[k % len(AKORLAR)]
        a = int(k * akor_suresi * SR)
        if a >= n:
            break
        b = min(n, int((k + 1) * akor_suresi * SR) + int(3.0 * SR))   # 3 sn örtüşme
        tt = t[a:b] - t[a]
        uz = (b - a) / SR
        zarf = np.sin(np.pi * np.clip(tt / uz, 0, 1)) ** 1.5             # yumuşak kabarma/sönme
        sesler = [(kok[0] / 2, 0.7)] + [(f, 1.0) for f in kok] + [(kok[1] * 2, 0.25)]
        for i, (f, g) in enumerate(sesler):
            kipir = 1 + 0.25 * np.sin(2 * np.pi * tt / (5 + i) + i)       # yavaş kıpırdama
            for detune, kanal in ((-0.7, sol), (0.7, sag)):
                kanal[a:b] += g * kipir * zarf * np.sin(2 * np.pi * (f + detune) * tt + i * 1.3)
    uc = np.minimum(t / 4.0, 1.0) * np.minimum((sure - t) / 5.0, 1.0)
    olcek = seviye / (max(np.abs(sol).max(), np.abs(sag).max()) + 1e-9)
    return np.stack([sol * uc * olcek, sag * uc * olcek], axis=1)


# ---------------------------------------------------------------- sahne ipuçları
def ipuclari(sahne_id, cumleler):
    """Sahne içi (zaman, efekt) listesi. cumleler: [(bas, son, metin), ...]"""
    b = [c[0] for c in cumleler]
    d = [c[1] - c[0] for c in cumleler]
    ip = []
    if sahne_id == "s01_acilis":
        ip += [(0.9, "pop"), (b[1], "alarm")]
    elif sahne_id == "s02_sorun":
        ip += [(b[2] + 0.50 * d[2], "alarm"),
               (max(b[3] + 0.30 * d[3] + 0.7, b[3] + 0.66 * d[3]), "basari")]
    elif sahne_id == "s03_veri":
        ip += [(b[2] + 0.3, "parilti"), (b[3] + 0.2, "parilti")]
    elif sahne_id == "s04_ozellikler":
        ip += [(b[1] + 0.2, "parilti")]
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
        ip += [(cumleler[-1][1] + 0.2, "kapanis")]
    return ip


EFEKTLER = {"dokunus": dokunus, "pop": pop, "gecis": gecis, "alarm": alarm, "basari": basari,
            "kesif": kesif, "parilti": parilti, "kapanis": kapanis}


def film_sesi(zamanlama):
    """Bütün filmin stereo (n, 2) ses izi, -1…1 aralığında."""
    toplam = sum(z["T"] for z in zamanlama) + 6.0
    iz = fon(toplam)
    onbellek = {}

    def ekle(t, ad, seviye=1.0, pan=0.0):
        if ad not in onbellek:
            onbellek[ad] = EFEKTLER[ad]()
        x = onbellek[ad] * seviye
        i = int(t * SR)
        if i >= len(iz):
            return
        if i < 0:
            x, i = x[-i:], 0
        x = x[: len(iz) - i]
        iz[i:i + len(x), 0] += x[:, 0] * (1 - max(pan, 0))
        iz[i:i + len(x), 1] += x[:, 1] * (1 + min(pan, 0))

    for k, z in enumerate(zamanlama):
        o = z["film_bas"]
        if k > 0:
            ekle(o - GECIS_ONCESI, "gecis")      # darbe tam sahne sınırında
        for j, (bas, *_r) in enumerate(z["cumleler"]):
            ekle(o + bas - 0.03, "dokunus", pan=(-0.3 if j % 2 else 0.3))
        for t, ad in ipuclari(z["id"], [(c[0], c[1], c[2]) for c in z["cumleler"]]):
            ekle(o + t, ad)
    iz = iz[: int(sum(z["T"] for z in zamanlama) * SR) + SR]
    # son 1 sn yumuşak kısılma
    iz[-SR:] *= np.linspace(1, 0, SR)[:, None]
    tepe = np.abs(iz).max()
    return iz * (0.85 / tepe) if tepe > 0 else iz   # tepe -1,4 dBFS
