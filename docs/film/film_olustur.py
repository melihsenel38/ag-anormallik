"""Proje tanıtım filmini üretir: docs/film/proje_filmi.mp4

    .venv/bin/python docs/film/film_olustur.py                  # bütün film
    .venv/bin/python docs/film/film_olustur.py --ses            # yalnızca seslendirme + zamanlama
    .venv/bin/python docs/film/film_olustur.py --onizleme s04 0 3.5 7   # tek kareler (PNG)
    .venv/bin/python docs/film/film_olustur.py --onizleme s04 --kesir 0.1 0.5 0.9
    .venv/bin/python docs/film/film_olustur.py --sahne s04      # tek sahnenin videosu

Seslendirme macOS'un Türkçe sesi (Yelda) ile `say` komutundan üretilir ve
önbelleğe alınır. Sahne süreleri cümle sürelerinden hesaplanır.
"""
import argparse
import hashlib
import importlib.util
import json
import subprocess
import sys
import wave
from multiprocessing import Pool
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ortak  # noqa: E402
from senaryo import SAHNELER  # noqa: E402

FILM = Path(__file__).resolve().parent
YAPI = FILM / "build"
SES = YAPI / "ses"
CIKTI = FILM / "proje_filmi.mp4"
ORNEK_HIZI = 22050
KONUSMA_HIZI = 172          # kelime/dk (say -r)
ON_BOSLUK, ARA_BOSLUK, SON_BOSLUK = 0.8, 0.45, 1.1


def ffmpeg():
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


# ---------------------------------------------------------------- ses
def ses_dosyasi(metin: str) -> Path:
    anahtar = hashlib.sha1(f"{KONUSMA_HIZI}|{metin}".encode()).hexdigest()[:16]
    yol = SES / f"{anahtar}.wav"
    if not yol.exists():
        SES.mkdir(parents=True, exist_ok=True)
        subprocess.run(["say", "-v", "Yelda", "-r", str(KONUSMA_HIZI), "--file-format=WAVE",
                        f"--data-format=LEI16@{ORNEK_HIZI}", "-o", str(yol), metin], check=True)
    return yol


def ses_suresi(yol: Path) -> float:
    with wave.open(str(yol)) as w:
        return w.getnframes() / w.getframerate()


def zamanlama():
    """Her sahne için: T, cümleler [(bas, son, altyazi, ses_yolu)] ve filmdeki başlangıç."""
    sonuc, film_t = [], 0.0
    for sahne in SAHNELER:
        t = ON_BOSLUK + (0.6 if sahne["id"] == "s01_acilis" else 0.0)
        cumleler = []
        for alt, ses in sahne["cumleler"]:
            yol = ses_dosyasi(ses or alt)
            d = ses_suresi(yol)
            cumleler.append((round(t, 3), round(t + d, 3), alt, str(yol)))
            t += d + ARA_BOSLUK
        T = t - ARA_BOSLUK + SON_BOSLUK + (1.0 if sahne["id"] == "s12_kapanis" else 0.0)
        sonuc.append({"id": sahne["id"], "baslik": sahne["baslik"], "T": round(T, 3),
                      "cumleler": cumleler, "film_bas": round(film_t, 3)})
        film_t += T
    YAPI.mkdir(exist_ok=True)
    (YAPI / "zamanlama.json").write_text(json.dumps(sonuc, ensure_ascii=False, indent=1))
    return sonuc


def ses_izi(zam) -> Path:
    toplam = sum(z["T"] for z in zam)
    iz = np.zeros(int(toplam * ORNEK_HIZI) + ORNEK_HIZI, dtype=np.float32)
    for z in zam:
        for bas, _, _, yol in z["cumleler"]:
            with wave.open(yol) as w:
                x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32)
            i = int((z["film_bas"] + bas) * ORNEK_HIZI)
            iz[i:i + len(x)] += x
    iz = np.clip(iz * 0.95, -32768, 32767).astype(np.int16)
    yol = YAPI / "anlatim.wav"
    with wave.open(str(yol), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(ORNEK_HIZI)
        w.writeframes(iz.tobytes())
    return yol


# ---------------------------------------------------------------- kareler
def sahne_modulu(sahne_id: str):
    yol = FILM / "sahneler" / f"{sahne_id}.py"
    spec = importlib.util.spec_from_file_location(sahne_id, yol)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def kare_ciz(ax, modul, z, no, toplam, t, veri):
    ortak.kareyi_hazirla(ax)
    cumleler = [(b, s, a) for b, s, a, _ in z["cumleler"]]
    modul.ciz(ax, t, z["T"], cumleler, veri)
    ortak.sahne_basligi(ax, no, toplam, z["baslik"], alfa=ortak.belir(t, 0.1, 0.6))
    for b, s, a in cumleler:
        if b - 0.15 <= t <= s + 0.35:
            alfa = min(ortak.ara(t, b - 0.15, b + 0.1), 1 - ortak.ara(t, s + 0.15, s + 0.35))
            ortak.altyazi(ax, a, alfa)
    gecis = 0.35
    ortak.kararma(ax, max(1 - ortak.ara(t, 0, gecis), ortak.ara(t, z["T"] - gecis, z["T"])))


def sahne_videosu(arg):
    sahne_id, zam_tum = arg
    no = next(i for i, z in enumerate(zam_tum) if z["id"] == sahne_id) + 1
    z = zam_tum[no - 1]
    modul = sahne_modulu(sahne_id)
    veri = ortak.yukle_veri()
    fig, ax = ortak.yeni_kare()
    yol = YAPI / "parcalar" / f"{sahne_id}.mp4"
    yol.parent.mkdir(parents=True, exist_ok=True)
    kare_sayisi = int(round(z["T"] * ortak.FPS))
    p = subprocess.Popen([ffmpeg(), "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                          "-s", f"{ortak.G}x{ortak.Y}", "-r", str(ortak.FPS), "-i", "-",
                          "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p",
                          str(yol)], stdin=subprocess.PIPE)
    for k in range(kare_sayisi):
        kare_ciz(ax, modul, z, no, len(zam_tum), k / ortak.FPS, veri)
        p.stdin.write(np.ascontiguousarray(ortak.fig_rgb(fig)).tobytes())
    p.stdin.close()
    p.wait()
    print(f"  {sahne_id}: {kare_sayisi} kare ({z['T']:.1f} sn)", flush=True)
    return str(yol)


def onizleme(sahne_id, zamanlar, kesirler, zam_tum):
    from matplotlib import pyplot as plt  # noqa: F401
    no = next(i for i, z in enumerate(zam_tum) if z["id"] == sahne_id) + 1
    z = zam_tum[no - 1]
    modul = sahne_modulu(sahne_id)
    veri = ortak.yukle_veri()
    fig, ax = ortak.yeni_kare()
    hedef = YAPI / "onizleme"
    hedef.mkdir(parents=True, exist_ok=True)
    ts = list(zamanlar) + [k * z["T"] for k in kesirler]
    print(f"{sahne_id}: T = {z['T']:.2f} sn; cümleler:")
    for b, s, a, _ in z["cumleler"]:
        print(f"  {b:6.2f}–{s:6.2f}  {a}")
    for t in ts:
        kare_ciz(ax, modul, z, no, len(zam_tum), t, veri)
        yol = hedef / f"{sahne_id}_t{t:06.2f}.png"
        fig.savefig(yol, dpi=100)
        print(yol)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--ses", action="store_true")
    a.add_argument("--onizleme")
    a.add_argument("zamanlar", nargs="*", type=float)
    a.add_argument("--kesir", nargs="*", type=float, default=[])
    a.add_argument("--sahne")
    a.add_argument("--surec", type=int, default=8)
    x = a.parse_args()

    zam = zamanlama()
    if x.ses:
        for z in zam:
            print(f"{z['id']:16s} {z['T']:6.1f} sn  ({len(z['cumleler'])} cümle)")
        print(f"Toplam: {sum(z['T'] for z in zam):.1f} sn")
        return
    if x.onizleme:
        onizleme(x.onizleme, x.zamanlar, x.kesir, zam)
        return
    if x.sahne:
        print(sahne_videosu((x.sahne, zam)))
        return

    print("Sahneler çiziliyor…")
    with Pool(x.surec) as havuz:
        parcalar = havuz.map(sahne_videosu, [(z["id"], zam) for z in zam])
    liste = YAPI / "parcalar.txt"
    liste.write_text("".join(f"file '{p}'\n" for p in parcalar))
    sessiz = YAPI / "sessiz.mp4"
    subprocess.run([ffmpeg(), "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(liste),
                    "-c", "copy", str(sessiz)], check=True)
    anlatim = ses_izi(zam)
    subprocess.run([ffmpeg(), "-y", "-loglevel", "error", "-i", str(sessiz), "-i", str(anlatim),
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-shortest",
                    "-metadata", "title=Cihaz Davranışına Dayalı Ağ Trafiği Anormallik Tespiti",
                    "-movflags", "+faststart", str(CIKTI)], check=True)
    print(f"Hazır: {CIKTI} ({CIKTI.stat().st_size / 1e6:.1f} MB, {sum(z['T'] for z in zam):.0f} sn)")


if __name__ == "__main__":
    main()
