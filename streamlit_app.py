"""Türkiye elektrik panosu ve veri merkezi maliyet hesaplayıcısı."""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import altair as alt
import streamlit as st

import epias

MAX_DAYS = 31
CHEAP_HOURS = 6
COLORS = {
    "Doğal gaz": "#E07B39",
    "Kömür": "#6B6B76",
    "Hidro": "#2F7FC1",
    "Rüzgâr": "#3FB6A8",
    "Güneş": "#F2C230",
    "Jeotermal ve biyokütle": "#6FA84F",
    "Diğer": "#B58BC4",
}

st.set_page_config(page_title="Türkiye Elektrik Panosu", page_icon="⚡", layout="wide")


def tr(value: float, digits: int = 0) -> str:
    """Sayıyı Türkçe biçimde yazar: 1234.5 -> 1.234,5"""
    if value != value:  # NaN
        return "–"
    return f"{value:,.{digits}f}".translate(str.maketrans(",.", ".,"))


def get_credentials():
    """EPİAŞ bilgilerini secrets.toml'dan okur; yoksa None döner."""
    try:
        return st.secrets["epias"]["username"], st.secrets["epias"]["password"]
    except (KeyError, FileNotFoundError):
        return None


# TGT 2 saat geçerli; süresi dolmadan yenilensin diye 90 dakika saklıyoruz.
@st.cache_data(ttl="90m", show_spinner=False)
def cached_tgt(username, _password):
    return epias.get_tgt(username, _password)


@st.cache_data(ttl="30m", show_spinner="EPİAŞ'tan veri alınıyor…")
def cached_data(start, end, username, _password):
    return epias.load_all(cached_tgt(username, _password), start, end)


def time_axis():
    return alt.X("saat:T", title=None, axis=alt.Axis(format="%d.%m %H:%M", tickCount=6))


def line(series, title, color):
    frame = series.rename("deger").reset_index()
    return (
        alt.Chart(frame)
        .mark_line(color=color)
        .encode(
            x=time_axis(),
            y=alt.Y("deger:Q", title=title),
            tooltip=[
                alt.Tooltip("saat:T", title="Saat", format="%d.%m.%Y %H:%M"),
                alt.Tooltip("deger:Q", title=title, format=",.0f"),
            ],
        )
        .properties(height=280)
    )


st.title("⚡ Türkiye Elektrik Panosu")
st.write(
    "Saatlik elektrik fiyatı, tüketim ve üretim kaynakları; "
    "üstüne bir veri merkezinin enerji maliyeti."
)

today = datetime.now(ZoneInfo(epias.TIMEZONE)).date()
dates = st.date_input(
    f"Tarih aralığı (en fazla {MAX_DAYS} gün)",
    value=(today - timedelta(days=7), today - timedelta(days=1)),
    max_value=today,
    format="DD.MM.YYYY",
)
if len(dates) != 2:
    st.info("Bitiş tarihini de seç.")
    st.stop()
start, end = dates
if (end - start).days >= MAX_DAYS:
    st.warning(f"En fazla {MAX_DAYS} günlük bir aralık seçebilirsin.")
    st.stop()

credentials = get_credentials()
if credentials:
    try:
        price, consumption, generation = cached_data(start, end, *credentials)
    except epias.EpiasError as error:
        st.error(str(error))
        st.stop()
else:
    price, consumption, generation = epias.sample_data(start, end)
    st.warning(
        "**Örnek veri gösteriliyor, rakamlar gerçek değil.** Gerçek veri için EPİAŞ "
        "hesabını README'de anlatıldığı gibi `secrets.toml` dosyasına ekle."
    )

if price.dropna().empty:
    st.info("Bu tarihler için fiyat verisi yok.")
    st.stop()

# --- Özet -------------------------------------------------------------------
left, middle, right = st.columns(3)
left.metric("Ortalama fiyat (PTF)", f"{tr(price.mean())} TL/MWh")
middle.metric("Ortalama tüketim", f"{tr(consumption.mean())} MWh/saat")
right.metric("Yenilenebilir payı", f"%{tr(epias.renewable_share(generation) * 100, 1)}")

# --- Veri merkezi hesaplayıcısı -----------------------------------------------
st.header("Veri merkezi enerji maliyeti", divider="gray")
left, middle, right = st.columns(3)
it_load = left.number_input("IT yükü (MW)", 0.1, 500.0, 1.0, 0.1)
pue = middle.slider(
    "PUE",
    1.0,
    2.5,
    1.5,
    0.05,
    help="Tesisin toplam enerjisi / IT ekipmanının enerjisi. 1,0 kusursuz demektir.",
)
flexible = right.slider(
    "Zamanı kaydırılabilen yük (%)",
    0,
    50,
    20,
    5,
    help="Yedekleme, toplu işleme, model eğitimi gibi saati değiştirilebilen işler.",
)

cost = epias.data_center_cost(price, it_load, pue)
saving = epias.flexible_saving(price, it_load, pue, flexible / 100, CHEAP_HOURS)
total = cost.sum()
overhead = total * (1 - 1 / pue)

left, middle, right = st.columns(3)
left.metric("Dönem toplamı", f"{tr(total)} TL")
middle.metric("Bunun IT dışı kısmı (soğutma vb.)", f"{tr(overhead)} TL")
right.metric(
    f"En ucuz {CHEAP_HOURS} saate kaydırma tasarrufu",
    f"{tr(saving)} TL",
    f"%{tr(saving / total * 100 if total else float('nan'), 1)}",
    delta_color="off",
    delta_arrow="off",
)
st.altair_chart(line(cost, "Saatlik maliyet (TL)", "#2F7FC1"))
st.caption(
    "Yalnızca PTF üzerinden enerji bedelidir; dağıtım, YEKDEM, vergi ve tedarikçi "
    "payı dahil değildir, gerçek fatura daha yüksek olur. Yük sabit kabul edilir."
)

# --- Piyasa grafikleri ----------------------------------------------------------
st.header("Fiyat ve tüketim", divider="gray")
left, right = st.columns(2)
left.altair_chart(line(price, "PTF (TL/MWh)", "#E07B39"))
right.altair_chart(line(consumption, "Tüketim (MWh)", "#3FB6A8"))

hourly = price.groupby(price.index.hour).mean().rename_axis("saat").rename("fiyat")
cheapest = hourly.nsmallest(CHEAP_HOURS).index
hourly = hourly.reset_index()
hourly["ucuz"] = hourly["saat"].isin(cheapest)
st.subheader("Günün hangi saati ucuz?")
st.altair_chart(
    alt.Chart(hourly)
    .mark_bar()
    .encode(
        x=alt.X("saat:O", title="Saat", axis=alt.Axis(labelAngle=0, labelOverlap=True)),
        y=alt.Y("fiyat:Q", title="Ortalama PTF (TL/MWh)"),
        color=alt.condition("datum.ucuz", alt.value("#3FB6A8"), alt.value("#9AA3AE")),
        tooltip=[
            alt.Tooltip("saat:O", title="Saat"),
            alt.Tooltip("fiyat:Q", title="TL/MWh", format=",.0f"),
        ],
    )
    .properties(height=260)
)
st.caption(f"Yeşil çubuklar ortalamada en ucuz {CHEAP_HOURS} saat.")

st.header("Üretim kaynakları", divider="gray")
mix = generation.reset_index().melt("saat", var_name="kaynak", value_name="uretim")
st.altair_chart(
    alt.Chart(mix)
    .mark_area()
    .encode(
        x=time_axis(),
        y=alt.Y("uretim:Q", title="Üretim (MWh)", stack=True),
        color=alt.Color(
            "kaynak:N",
            title=None,
            scale=alt.Scale(domain=list(COLORS), range=list(COLORS.values())),
            legend=alt.Legend(orient="bottom", columns=2),
        ),
        tooltip=[
            alt.Tooltip("saat:T", title="Saat", format="%d.%m.%Y %H:%M"),
            alt.Tooltip("kaynak:N", title="Kaynak"),
            alt.Tooltip("uretim:Q", title="MWh", format=",.0f"),
        ],
    )
    .properties(height=380)
)

if credentials:
    st.caption("Kaynak: EPİAŞ Şeffaflık Platformu. Tüketim yaklaşık 2 saat gecikmelidir.")
