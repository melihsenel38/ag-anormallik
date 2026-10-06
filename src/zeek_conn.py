"""Zeek conn.log (TSV) dosyasını pandas tablosuna okur.

Zeek'in TSV biçiminde başlıkta '#fields' satırı sütun adlarını,
'#types' satırı tiplerini verir. '-' boş değer, '(empty)' boş küme demektir.
Alan açıklamaları: https://docs.zeek.org/en/master/reference/logs/conn.html
"""
from pathlib import Path

import pandas as pd

SAYISAL = [
    "ts", "duration", "orig_bytes", "resp_bytes", "missed_bytes",
    "orig_pkts", "orig_ip_bytes", "resp_pkts", "resp_ip_bytes",
    "id.orig_p", "id.resp_p",
]


def oku(yol: str | Path) -> pd.DataFrame:
    yol = Path(yol)
    alanlar = None
    with yol.open() as f:
        for satir in f:
            if satir.startswith("#fields"):
                alanlar = satir.rstrip("\n").split("\t")[1:]
                break
    if alanlar is None:
        raise ValueError(f"{yol}: '#fields' başlığı yok; TSV conn.log değil mi?")

    df = pd.read_csv(
        yol, sep="\t", comment="#", names=alanlar, header=None,
        na_values=["-", "(empty)"], keep_default_na=False, low_memory=False,
    )
    for s in SAYISAL:
        if s in df.columns:
            df[s] = pd.to_numeric(df[s], errors="coerce")
    return df.sort_values("ts").reset_index(drop=True)
