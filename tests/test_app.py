from datetime import date
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

import epias

APP = str(Path(__file__).parent.parent / "streamlit_app.py")


class FakeResponse:
    def __init__(self, status_code=200, text="", payload=None):
        self.status_code = status_code
        self.text = text
        self.payload = payload

    def json(self):
        return self.payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise epias.requests.HTTPError(response=self)


def day_prices(values, day="2026-12-01"):
    return pd.Series(values, index=pd.date_range(day, periods=len(values), freq="h"))


def fake_epias(url, **kwargs):
    if url == epias.TGT_URL:
        return FakeResponse(201, "TGT-test")
    assert kwargs["headers"] == {"TGT": "TGT-test"}
    day = kwargs["json"]["startDate"][:10]
    items = [
        {
            "date": f"{day}T{hour:02d}:00:00+03:00",
            "price": 1000 + hour,
            "consumption": 40000,
            "wind": 30,
            "naturalGas": 70,
            "importExport": -500,
        }
        for hour in range(24)
    ]
    return FakeResponse(payload={"items": items})


def test_hours_stay_in_turkish_time():
    frame = epias.to_hourly(
        [{"date": "2026-12-01T00:00:00+03:00", "price": 100}], ["price"]
    )
    assert frame.index[0] == pd.Timestamp("2026-12-01 00:00")


def test_empty_response():
    assert epias.to_hourly([], ["price"])["price"].empty


def test_load_all_and_renewable_share(monkeypatch):
    monkeypatch.setattr(epias.requests, "post", fake_epias)
    price, consumption, generation = epias.load_all(
        "TGT-test", date(2026, 12, 1), date(2026, 12, 1)
    )
    assert len(price) == len(consumption) == len(generation) == 24
    # importExport paya karışmamalı: 30 / (30 + 70)
    assert epias.renewable_share(generation) == pytest.approx(0.30)


def test_cost():
    # 2 MW x 1,5 PUE x 24 saat x 1000 TL/MWh = 72.000 TL
    assert epias.data_center_cost(day_prices([1000] * 24), 2, 1.5).sum() == 72000


def test_flexible_saving():
    # 6 saat 0 TL, 18 saat 1000 TL: ortalama 750. 1 MW'ın yarısı = 12 MWh/gün.
    prices = [0] * 6 + [1000] * 18
    assert epias.flexible_saving(day_prices(prices), 1, 1, 0.5) == 12 * 750
    assert epias.flexible_saving(day_prices(prices[:10]), 1, 1, 0.5) == 0


def test_wrong_password(monkeypatch):
    monkeypatch.setattr(epias.requests, "post", lambda *a, **k: FakeResponse(401))
    with pytest.raises(epias.EpiasError, match="401"):
        epias.get_tgt("a", "b")


def test_app_without_account_shows_sample_warning():
    app = AppTest.from_file(APP, default_timeout=30).run()
    assert not app.exception
    assert "gerçek değil" in app.warning[0].value


def test_app_with_account(monkeypatch):
    monkeypatch.setattr(epias.requests, "post", fake_epias)
    app = AppTest.from_file(APP, default_timeout=30)
    app.secrets["epias"] = {"username": "a", "password": "b"}
    app.run()
    assert not app.exception
    assert not app.warning
    assert app.metric[2].value == "%30,0"
