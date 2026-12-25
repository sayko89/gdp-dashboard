<div align="center">

# Türkiye Elektrik Panosu

**Elektrik bugün hangi saatte ucuz, bir veri merkezinin enerjisi bu fiyatlarla kaça gelir?**

Saatlik elektrik fiyatını, tüketimi ve üretim kaynaklarını EPİAŞ Şeffaflık Platformu'ndan alan, üstüne veri merkezi maliyeti hesaplayan bir Streamlit uygulaması.

![Python](https://img.shields.io/badge/Python-3-2F7FC1)
![Streamlit](https://img.shields.io/badge/arayüz-Streamlit-c4302b)
[![Veri](https://img.shields.io/badge/veri-EPİAŞ%20Şeffaflık-E07B39)](https://seffaflik.epias.com.tr)
[![Testler](https://img.shields.io/badge/testler-8%20geçiyor-2e7d32)](tests/)
[![Lisans](https://img.shields.io/badge/lisans-Apache--2.0-6b8591)](LICENSE)

[Ne yapıyor?](#ne-yapıyor) · [Kurulum](#kurulum) · [Nasıl çalışır?](#nasıl-çalışır) · [Hesaplar](#hesaplar) · [Bilinen eksikler](#bilinen-eksikler) · [English](README.md)

<img src="docs/pano.png" alt="Pano: ortalama fiyat, tüketim ve yenilenebilir payı; altında IT yükü ve PUE ayarlı veri merkezi maliyet hesaplayıcısı ve saatlik maliyet grafiği" width="820">

<sub>Görüntü uygulamanın örnek verisiyle alındı, rakamlar gerçek değil.</sub>

</div>

## Ne yapıyor?

En fazla 31 günlük bir tarih aralığı seçiyorsun, pano o günler için şunları gösteriyor:

- **Piyasa:** saatlik piyasa takas fiyatı (PTF), tüketim ve kaynaklara göre üretim
- **Veri merkezi maliyeti:** IT yükünü (MW) ve PUE değerini girince dönemin enerji bedeli ve bunun ne kadarının soğutma gibi IT dışı işlere gittiği
- **Kaydırma tasarrufu:** yedekleme, toplu işleme gibi saati değiştirilebilen işler günün en ucuz 6 saatine alınsa kaç TL kazanılacağı
- **Ucuz saatler:** seçilen dönemde günün ortalamada en ucuz 6 saati

| Günün ucuz saatleri | Üretim kaynakları |
| --- | --- |
| ![Saatlere göre ortalama fiyat, en ucuz 6 saat yeşil](docs/ucuz-saatler.png) | ![Kaynaklara göre saatlik üretim](docs/uretim.png) |

## Kurulum

```bash
git clone https://github.com/sayko89/gdp-dashboard.git
cd gdp-dashboard
pip install -r requirements.txt
streamlit run streamlit_app.py
```

Hesap bilgisi girmeden de açılır. O durumda uydurma örnek veri kullanır ve bunu ekranın üstünde yazar.

### Gerçek veri

EPİAŞ API'si kullanıcı adı ve şifre istiyor.

1. [EPİAŞ kayıt sayfasından](https://kayit.epias.com.tr) hesap aç.
2. `.streamlit/secrets.toml.example` dosyasını `.streamlit/secrets.toml` adıyla kopyala.
3. E-postanı ve şifreni bu dosyaya yaz. Dosya `.gitignore` içinde, repoya girmez.

Streamlit Community Cloud'da aynı içerik uygulamanın **Secrets** ayarına yazılır.

## Nasıl çalışır?

```mermaid
flowchart LR
  S[secrets.toml] --> G[EPİAŞ girişi<br/>TGT, 90 dk saklanır]
  G --> F[PTF]
  G --> T[Gerçek zamanlı tüketim]
  G --> U[Gerçek zamanlı üretim]
  F & T & U --> D[Saatlik tablolar<br/>30 dk saklanır]
  O[Örnek veri] -. hesap yoksa .-> D
  D --> H[Maliyet ve tasarruf hesabı]
  D --> P[Streamlit panosu]
  H --> P
```

| Dosya | İçinde ne var? |
| --- | --- |
| `epias.py` | EPİAŞ girişi, veri çekme, temizleme ve bütün hesaplar. Streamlit'e bağlı değil. |
| `streamlit_app.py` | Arayüz ve grafikler |
| `tests/test_app.py` | Hesapların, veri çevirmenin ve sayfanın testleri |

## Hesaplar

```
saatlik maliyet = IT yükü (MW) × PUE × 1 saat × PTF (TL/MWh)
IT dışı kısım   = toplam maliyet × (1 − 1 / PUE)
günlük tasarruf = kaydırılan enerji (MWh) × (günün ortalama fiyatı − en ucuz 6 saatin ortalaması)
```

Yenilenebilir payı hidro, rüzgâr, güneş, jeotermal ve biyokütlenin yurt içi üretime oranı. İthalat ve ihracat bu orana girmiyor. Tasarruf hesabında fiyatı eksik günler atlanıyor.

## Bilinen eksikler

- EPİAŞ bağlantısı resmî dokümana göre yazıldı ve sahte yanıtlarla test edildi, gerçek bir hesapla henüz denenmedi.
- Maliyet yalnızca PTF üzerinden enerji bedeli. Dağıtım, YEKDEM, vergi ve tedarikçi payı yok, gerçek fatura daha yüksek çıkar.
- Veri merkezinin yükü gün boyu sabit kabul ediliyor.
- Tasarruf hesabı, kaydırılan işleri o 6 saatte çalıştıracak boş kapasite olduğunu varsayıyor.
- Tüketim verisi yaklaşık 2 saat gecikmeli geliyor.

## Testler

```bash
pip install pytest
python -m pytest
```

## Lisans

[Apache-2.0](LICENSE). Proje, Streamlit'in [GDP dashboard şablonundan](https://github.com/streamlit/gdp-dashboard-template) başladı.
