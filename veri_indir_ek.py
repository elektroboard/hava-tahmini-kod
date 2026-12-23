"""Ek değişkenlerin (bulutluluk, rüzgâr, nem, çiy noktası) geçmiş tahmin arşivi.
Çıktı: veri/ek/<sehir>.csv -> her gün için <değişken>_<gece|gunduz>_t<0..7>, modellerin ortalaması.
Kullanım: python veri_indir_ek.py [ara_klasor]"""
import sys
import time
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import requests

from sehirler import SEHIRLER
from veri_indir import getir
import sistem

BAS = date(2024, 3, 1)
CIKTI = sistem.VERI / "ek"


def parca(p):
    for d in range(6):
        try:
            return getir("https://previous-runs-api.open-meteo.com/v1/forecast", p)
        except (requests.RequestException, ValueError) as e:
            print("  tekrar:", str(e)[:60], flush=True)
            time.sleep(20 * (d + 1))
    raise RuntimeError("indirilemedi")


def indir(b, model, ufuklar, son_gun):
    parcalar, bas = [], BAS
    while bas <= son_gun:
        son = min(bas + timedelta(days=180), son_gun)
        adlar = [v if n == 0 else f"{v}_previous_day{n}" for v in sistem.EK for n in ufuklar]
        j = parca({"latitude": b["lat"], "longitude": b["lon"], "start_date": bas.isoformat(), "end_date": son.isoformat(),
                   "hourly": ",".join(adlar), "models": model, "timezone": "Europe/Istanbul"})
        parcalar.append(pd.DataFrame(j["hourly"]))
        bas = son + timedelta(days=1)
        time.sleep(4)
    s = pd.concat(parcalar, ignore_index=True)
    t = pd.to_datetime(s.pop("time"))
    return pd.concat([sistem.ek_gunluk(s, t, lambda v: v if n == 0 else f"{v}_previous_day{n}", n) for n in ufuklar], axis=1)


if __name__ == "__main__":
    ara = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    CIKTI.mkdir(exist_ok=True)
    for s, b in SEHIRLER.items():
        if (CIKTI / f"{s}.csv").exists():
            continue
        son_gun = sistem.model_arsivi(s)["ecmwf_ifs025"].index.max().date()
        tablolar = []
        for m in sistem.MODELLER:
            onbellek = ara / "ek" / s / f"{m}.csv" if ara else None
            eski = pd.read_csv(onbellek, parse_dates=["time"]).set_index("time") if onbellek is not None and onbellek.exists() else None
            yeni = indir(b, m, [0, 2, 4, 6, 7] if eski is not None else list(range(8)), son_gun)
            tablolar.append(yeni if eski is None else yeni.join(eski))
            print(s, m, "tamam", flush=True)
        ort = pd.concat(tablolar).groupby(level=0).mean().round(2)
        ort.index.name = "time"
        ort.to_csv(CIKTI / f"{s}.csv")
        print(s, "yazıldı", len(ort), flush=True)
    print("Bitti", flush=True)
