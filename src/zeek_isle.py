"""PCAP dosyasını Zeek ile işleyip conn.log üretir.

Zeek varsayılan (tam) modda çalıştırılır. Daha hızlı olan "bare mode" (-b)
denendi ve reddedildi: protokol çözümleyicileri yüklenmeyince Zeek, kaydın
ortasından yakaladığı bağlantıların yönünü bilinen sunucu portlarına göre
düzeltemiyor. Cihazı bağlantıyı başlatan adres (id.orig_h) olarak
tanımladığımız için yön hatası doğrudan yanlış cihaza yazmak demektir.

Örnek:
    .venv/bin/python src/zeek_isle.py data/raw/cicids2017/Monday-WorkingHours.pcap \
        data/processed/zeek/monday
"""
import argparse
import shutil
import subprocess
import time
from pathlib import Path


def isle(pcap: Path, cikti_dizini: Path) -> Path:
    zeek = shutil.which("zeek") or "/opt/homebrew/bin/zeek"
    cikti_dizini.mkdir(parents=True, exist_ok=True)
    komut = [
        zeek, "-C",                       # -C: sağlama toplamı hatalarını yok say
        "-r", str(pcap.resolve()),
        "LogAscii::use_json=F",
    ]
    t0 = time.time()
    subprocess.run(komut, cwd=cikti_dizini, check=True)
    conn = cikti_dizini / "conn.log"
    print(f"{pcap.name}: {time.time() - t0:.0f} sn, "
          f"{conn.stat().st_size / 1e6:.1f} MB conn.log -> {conn}")
    return conn


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("pcap", type=Path)
    p.add_argument("cikti_dizini", type=Path)
    a = p.parse_args()
    isle(a.pcap, a.cikti_dizini)
