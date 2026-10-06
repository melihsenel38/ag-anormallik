"""Komut satırı: conn.log -> özellik tablosu (CSV).

Örnek:
    .venv/bin/python src/ozellik_cikar.py data/processed/zeek_ornek/conn.log \
        -o data/processed/ornek_ozellikler.csv --pencere 30
"""
import argparse
from pathlib import Path

from features import pencere_ozellikleri
from zeek_conn import oku


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("conn_log")
    p.add_argument("-o", "--cikti", required=True)
    p.add_argument("--pencere", type=int, default=30, help="saniye")
    p.add_argument("--bos-doldur", action="store_true")
    a = p.parse_args()

    conn = oku(a.conn_log)
    tablo = pencere_ozellikleri(conn, a.pencere, a.bos_doldur)
    Path(a.cikti).parent.mkdir(parents=True, exist_ok=True)
    tablo.to_csv(a.cikti, index=False)
    print(f"{len(conn)} bağlantı -> {len(tablo)} satır "
          f"({tablo['cihaz'].nunique()} cihaz), kaydedildi: {a.cikti}")


if __name__ == "__main__":
    main()
