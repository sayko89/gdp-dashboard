<div align="center">

# Türkiye Electricity Dashboard

**Which hours is electricity cheapest today, and what would a data center's energy cost at these prices?**

A Streamlit app that takes Türkiye's hourly electricity prices, consumption and generation by source from the EPİAŞ Transparency Platform, and uses them to estimate the energy cost of a data center.

![Python](https://img.shields.io/badge/Python-3-2F7FC1)
![Streamlit](https://img.shields.io/badge/UI-Streamlit-c4302b)
[![Data](https://img.shields.io/badge/data-EPİAŞ%20Transparency-E07B39)](https://seffaflik.epias.com.tr)
[![Tests](https://img.shields.io/badge/tests-8%20passing-2e7d32)](tests/)
[![License](https://img.shields.io/badge/license-Apache--2.0-6b8591)](LICENSE)

[What it does](#what-it-does) · [Setup](#setup) · [How it works](#how-it-works) · [Calculations](#calculations) · [Known limitations](#known-limitations) · [Türkçe](README.tr.md)

<img src="docs/pano.png" alt="The dashboard: average price, consumption and renewable share; below them a data center cost calculator with IT load and PUE controls, and an hourly cost chart" width="820">

<sub>Screenshots use the app's built-in sample data, so the numbers are not real. The interface is in Turkish.</sub>

</div>

## What it does

Pick a date range of up to 31 days and the dashboard shows:

- **Market:** the hourly market clearing price (PTF in Turkish), consumption, and generation by source
- **Data center cost:** enter the IT load (MW) and PUE to get the energy cost for the period, and how much of it goes to non-IT uses such as cooling
- **Savings from shifting load:** how much you would save by moving flexible jobs, such as backups and batch processing, to the 6 cheapest hours of each day
- **Cheap hours:** the 6 hours of the day that were cheapest on average in the selected period

| Cheapest hours of the day | Generation by source |
| --- | --- |
| ![Average price by hour, with the 6 cheapest hours in green](docs/ucuz-saatler.png) | ![Hourly generation by source](docs/uretim.png) |

## Setup

```bash
git clone https://github.com/sayko89/gdp-dashboard.git
cd gdp-dashboard
pip install -r requirements.txt
streamlit run streamlit_app.py
```

The app also opens without an account. In that case it uses made-up sample data and says so at the top of the page.

### Real data

The EPİAŞ API requires a username and password.

1. Create an account on the [EPİAŞ registration page](https://kayit.epias.com.tr).
2. Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml`.
3. Put your email and password in that file. It is listed in `.gitignore`, so it stays out of the repo.

On Streamlit Community Cloud, paste the same content into the app's **Secrets** setting.

## How it works

```mermaid
flowchart LR
  S[secrets.toml] --> G[EPİAŞ login<br/>TGT, cached 90 min]
  G --> F[Market clearing price]
  G --> T[Real-time consumption]
  G --> U[Real-time generation]
  F & T & U --> D[Hourly tables<br/>cached 30 min]
  O[Sample data] -. no account .-> D
  D --> H[Cost and savings]
  D --> P[Streamlit dashboard]
  H --> P
```

| File | What is in it |
| --- | --- |
| `epias.py` | EPİAŞ login, data fetching, cleaning and all calculations. Does not depend on Streamlit. |
| `streamlit_app.py` | Interface and charts |
| `tests/test_app.py` | Tests for the calculations, the data conversion and the page |

## Calculations

```
hourly cost   = IT load (MW) × PUE × 1 hour × price (TL/MWh)
non-IT part   = total cost × (1 − 1 / PUE)
daily savings = shifted energy (MWh) × (average price of the day − average of the 6 cheapest hours)
```

The renewable share is hydro, wind, solar, geothermal and biomass divided by domestic generation. Imports and exports are left out. Days with missing prices are skipped in the savings calculation.

## Known limitations

- The EPİAŞ connection was written from the official documentation and tested with mock responses. It has not been tried with a real account yet.
- The cost covers energy at the market clearing price only. Distribution, YEKDEM (the renewable support charge), taxes and the supplier's margin are not included, so a real bill would be higher.
- The data center's load is assumed to be constant all day.
- The savings figure assumes there is enough spare capacity to run the shifted jobs in those 6 hours.
- Consumption data arrives about 2 hours late.

## Tests

```bash
pip install pytest
python -m pytest
```

## License

[Apache-2.0](LICENSE). The project started from Streamlit's [GDP dashboard template](https://github.com/streamlit/gdp-dashboard-template).
