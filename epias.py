"""EPİAŞ Şeffaflık Platformu istemcisi ve panonun hesapları.

Bu dosyada Streamlit kodu yok; böylece hesaplar tek başına test edilebilir.
API dokümanı:
https://seffaflik.epias.com.tr/electricity-service/technical/en/index.html
"""

from datetime import date

import numpy as np
import pandas as pd
import requests

TGT_URL = "https://giris.epias.com.tr/cas/v1/tickets"
BASE_URL = "https://seffaflik.epias.com.tr/electricity-service/v1"
TIMEZONE = "Europe/Istanbul"

PRICE_PATH = "/markets/dam/data/mcp"
CONSUMPTION_PATH = "/consumption/data/realtime-consumption"
GENERATION_PATH = "/generation/data/realtime-generation"

# API'deki kaynak alanları -> grafikteki gruplar.
# importExport üretim olmadığı için bilerek dışarıda.
SOURCE_GROUPS = {
    "Doğal gaz": ["naturalGas", "lng"],
    "Kömür": ["importCoal", "lignite", "blackCoal", "asphaltiteCoal"],
    "Hidro": ["dammedHydro", "river"],
    "Rüzgâr": ["wind"],
    "Güneş": ["sun"],
    "Jeotermal ve biyokütle": ["geothermal", "biomass"],
    "Diğer": ["fueloil", "naphta", "wasteheat"],
}
RENEWABLE_GROUPS = ["Hidro", "Rüzgâr", "Güneş", "Jeotermal ve biyokütle"]


class EpiasError(RuntimeError):
    """Kullanıcıya gösterilebilecek EPİAŞ hatası."""


def get_tgt(username: str, password: str) -> str:
    """Giriş yapar ve TGT döndürür. TGT 2 saat geçerlidir."""
    try:
        response = requests.post(
            TGT_URL,
            data={"username": username, "password": password},
            headers={"Accept": "text/plain"},
            timeout=30,
        )
    except requests.RequestException as error:
        raise EpiasError("EPİAŞ giriş sunucusuna ulaşılamadı.") from error

    if response.status_code != 201 or not response.text.startswith("TGT-"):
        raise EpiasError(
            f"EPİAŞ girişi başarısız (HTTP {response.status_code}). "
            "Kullanıcı adını ve şifreyi kontrol et."
        )
    return response.text.strip()


def fetch_items(tgt: str, path: str, start: date, end: date) -> list[dict]:
    """Bir servisten iki tarih arasındaki (ikisi de dahil) kayıtları çeker."""
    body = {
        "startDate": f"{start.isoformat()}T00:00:00+03:00",
        "endDate": f"{end.isoformat()}T23:00:00+03:00",
    }
    try:
        response = requests.post(
            BASE_URL + path, json=body, headers={"TGT": tgt}, timeout=60
        )
        response.raise_for_status()
        return response.json().get("items") or []
    except requests.HTTPError as error:
        raise EpiasError(
            f"EPİAŞ isteği reddetti (HTTP {error.response.status_code}): {path}"
        ) from error
    except (requests.RequestException, ValueError) as error:
        raise EpiasError(f"EPİAŞ'tan veri alınamadı: {path}") from error


def to_hourly(items: list[dict], columns: list[str]) -> pd.DataFrame:
    """Kayıtları, Türkiye saatiyle indekslenmiş saatlik tabloya çevirir."""
    if not items:
        return pd.DataFrame(
            columns=columns, index=pd.DatetimeIndex([], name="saat"), dtype=float
        )
    frame = pd.DataFrame(items)
    index = pd.to_datetime(frame["date"], utc=True).dt.tz_convert(TIMEZONE)
    frame.index = pd.DatetimeIndex(index.dt.tz_localize(None), name="saat")
    frame = frame.reindex(columns=columns).apply(pd.to_numeric, errors="coerce")
    return frame[~frame.index.duplicated()].sort_index()


def group_generation(raw: pd.DataFrame) -> pd.DataFrame:
    """Kaynakları gruplar. Bütün alanları boş olan saat 0 değil, boş kalır."""
    return pd.DataFrame(
        {
            group: raw.reindex(columns=fields).sum(axis=1, min_count=1)
            for group, fields in SOURCE_GROUPS.items()
        }
    )


def load_all(tgt: str, start: date, end: date):
    """Fiyat, tüketim ve gruplanmış üretim tablolarını döndürür."""
    price = to_hourly(fetch_items(tgt, PRICE_PATH, start, end), ["price"])
    consumption = to_hourly(
        fetch_items(tgt, CONSUMPTION_PATH, start, end), ["consumption"]
    )
    fields = [field for group in SOURCE_GROUPS.values() for field in group]
    generation = to_hourly(fetch_items(tgt, GENERATION_PATH, start, end), fields)
    return price["price"], consumption["consumption"], group_generation(generation)


def renewable_share(generation: pd.DataFrame) -> float:
    """Yenilenebilir kaynakların yurt içi üretimdeki payı (0-1)."""
    total = generation.sum().sum()
    if not total:
        return float("nan")
    return generation[RENEWABLE_GROUPS].sum().sum() / total


def data_center_cost(price: pd.Series, it_load_mw: float, pue: float) -> pd.Series:
    """Saatlik enerji maliyeti (TL) = IT yükü (MW) x PUE x 1 saat x PTF (TL/MWh)."""
    return price.dropna() * it_load_mw * pue


def flexible_saving(
    price: pd.Series, it_load_mw: float, pue: float, flexible: float, hours: int = 6
) -> float:
    """Esnek yük, her günün en ucuz saatlerine toplansaydı oluşacak tasarruf (TL).

    Esnek işlerin gün boyu eşit dağıldığı durumla karşılaştırır. Yalnızca 24
    saati tam olan günler sayılır.
    """
    clean = price.dropna()
    saving = 0.0
    for _, day in clean.groupby(clean.index.normalize()):
        if len(day) == 24:
            daily_mwh = it_load_mw * pue * flexible * 24
            saving += daily_mwh * (day.mean() - day.nsmallest(hours).mean())
    return saving


def sample_data(start: date, end: date):
    """UYDURMA örnek veri. Yalnızca arayüzü hesap açmadan denemek içindir."""
    index = pd.date_range(
        start, pd.Timestamp(end) + pd.Timedelta(hours=23), freq="h", name="saat"
    )
    hour = index.hour.to_numpy()
    rng = np.random.default_rng(42)

    daylight = np.clip(np.sin((hour - 6) / 12 * np.pi), 0, None)
    evening = np.exp(-((hour - 19) ** 2) / 8)
    consumption = 33000 + 6000 * daylight + 5000 * evening
    consumption = consumption + rng.normal(0, 600, len(index))
    price = 2300 - 900 * daylight + 900 * evening + rng.normal(0, 120, len(index))

    generation = pd.DataFrame(index=index)
    generation["Hidro"] = 7000 + 2500 * evening
    generation["Rüzgâr"] = 4500 + 1500 * np.sin(np.arange(len(index)) / 17)
    generation["Güneş"] = 9000 * daylight
    generation["Jeotermal ve biyokütle"] = 2200.0
    generation["Kömür"] = 12000.0
    generation["Diğer"] = 300.0
    generation["Doğal gaz"] = (consumption - generation.sum(axis=1)).clip(lower=0)
    return (
        pd.Series(price, index=index, name="price"),
        pd.Series(consumption, index=index, name="consumption"),
        generation[list(SOURCE_GROUPS)],
    )
