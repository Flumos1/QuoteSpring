# Сырьё и металлы — открытые источники

## World Bank Pink Sheet (CC BY 4.0)

- Ежемесячные цены: золото, серебро, медь, алюминий, никель, цинк, олово, свинец, железная руда, платина
- Нефть (avg, Brent, WTI), уголь, природный газ, СПГ
- Агросырьё: зерно, масла, сахар, кофе, какао и др.
- Данные с 1960 г., обновляются ежемесячно
- Лицензия CC BY 4.0 — коммерческое использование разрешено с атрибуцией
- URL: https://www.worldbank.org/en/research/commodity-markets
- Attribution: World Bank, Commodity Markets Outlook

### Использование

```bash
# Последние цены металлов
python -m quotespring.cli metals

# История за 12 месяцев (JSON lines)
python -m quotespring.cli metals-history --n 12

# Последние цены энергоносителей
python -m quotespring.cli energy
```

### Python API

```python
from quotespring.commodities import wb_pink_sheet_metals, wb_pink_sheet_energy

metals  = wb_pink_sheet_metals("data/CMO-Historical-Data-Monthly.xlsx", latest_n=6)
energy  = wb_pink_sheet_energy("data/CMO-Historical-Data-Monthly.xlsx", latest_n=6)
```

Каждая запись: `{commodity, unit, date, price}`, дата в формате `1960M01`.

## EIA API (public domain)

- WTI, Brent — дневные цены
- Природный газ Henry Hub — дневные цены
- Электроэнергия, нефтепродукты
- Данные: правительство США, public domain (17 U.S.C. § 105)
- Бесплатный ключ: https://www.eia.gov/opendata/register.php

### Использование

```python
from quotespring.commodities import eia_series

# WTI дневная цена
data = eia_series(api_key="YOUR_KEY", series_id="PET.RWTC.D")

# Brent дневная цена
data = eia_series(api_key="YOUR_KEY", series_id="PET.RBRTE.D")

# Henry Hub природный газ
data = eia_series(api_key="YOUR_KEY", series_id="NG.RNGWHHD.D")
```

## Статус покрытия

| Класс активов       | Источник          | Лицензия      | Покрытие              |
|---------------------|-------------------|---------------|-----------------------|
| Металлы (10 видов)  | WB Pink Sheet     | CC BY 4.0     | 1960 — н.в., monthly  |
| Нефть, газ, уголь   | WB Pink Sheet     | CC BY 4.0     | 1960 — н.в., monthly  |
| Нефть WTI/Brent     | EIA API           | Public domain | ~1986 — н.в., daily   |
| Природный газ       | EIA API           | Public domain | ~1997 — н.в., daily   |

## Вывод

Металлы и сырьё полностью закрыты без лицензии:
World Bank Pink Sheet (CC BY 4.0) + EIA API (public domain).
Оба источника допускают коммерческое использование.
