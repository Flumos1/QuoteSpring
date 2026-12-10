# Реестр открытых источников данных QuoteSpring

**Обновлено:** 2026-12-10
**Политика:** в продукт и CC0-датасет попадают только источники со статусом `VERIFIED` (public domain или открытая лицензия, разрешающая переиспользование). См. `docs/08-license-free-policy.md`.

Статусы:
- `VERIFIED` — лицензия проверена, переиспользование и распространение разрешены; источник проверен живым запросом.
- `RESEARCH_ONLY` — доступ бесплатный, но условия запрещают распространение или коммерческое использование; только внутреннее исследование.
- `REJECTED` — лицензионные/платные данные или сбор нарушает условия; не используем.
- `BLOCKED_HERE` — источник подходит, но сеть этой машины его не пропускает (в этой сессии таких не было).

## Сводная таблица

| Источник | Что даёт | Лицензия | Статус | Доступ (URL/API) |
|---|---|---|---|---|
| SEC EDGAR Form 4 | Инсайдерские сделки по акциям США с ценой исполнения | Public domain (работа правительства США, 17 U.S.C. §105) | VERIFIED | `https://data.sec.gov/submissions/CIK##########.json`, архивы `https://www.sec.gov/Archives/edgar/` (обязателен User-Agent) |
| SEC EDGAR XBRL companyfacts | Финансовая отчётность эмитентов США | Public domain | VERIFIED | `https://data.sec.gov/api/xbrl/companyfacts/CIK##########.json` |
| Federal Reserve H.10 | Дневные курсы 22 валют к USD (noon buying rates NY), еженедельный выпуск | Public domain; ссылка на Board of Governors of the Federal Reserve System | VERIFIED (живой запрос 2026-12-10, выпуск от 2026-12-07) | `https://www.federalreserve.gov/releases/h10/current` |
| US Treasury Daily Par Yield Curve | Доходности UST 1M–30Y, ежедневно с 1990 | Public domain | VERIFIED (живой запрос 2026-12-10, данные 2026 года) | `https://home.treasury.gov/resource-center/data-chart-center/interest-rates/pages/xml?data=daily_treasury_yield_curve&field_tdr_date_value=YYYY` |
| EIA Open Data | Спот-цены нефти и газа (WTI, Brent, Henry Hub), ежедневно | Public domain (правительство США) | VERIFIED по лицензии; нужен бесплатный ключ | `https://api.eia.gov/v2/` |
| World Bank Pink Sheet | Месячные цены металлов, энергии, агро | CC BY 4.0 (атрибуция) | VERIFIED | `https://www.worldbank.org/en/research/commodity-markets` (XLSX) |
| Публичный блокчейн Ethereum (свой узел / публичный RPC, Uniswap V3) | Цены свопов DEX, ончейн-события | Данные публичного блокчейна, правообладателя нет | VERIFIED | Свой узел или публичный RPC |
| Google BigQuery `crypto_ethereum`, `crypto_bitcoin` и др. | Полная история блокчейнов (блоки, транзакции, логи, токен-трансферы) | CC0 (карточка датасета) | VERIFIED по лицензии; запросы сверх 1 TiB/мес платные | `bigquery-public-data.crypto_ethereum.*`, `bigquery-public-data.crypto_bitcoin.*` |
| KRX Open API (Корея) | Дневные OHLCV KOSPI/KOSDAQ/KONEX, ETF, облигации, деривативы | Только некоммерческое использование, запрет передачи сырых данных третьим лицам | RESEARCH_ONLY | `openapi.krx.co.kr` (бесплатный ключ + одобрение каждой услуги) |
| data.go.kr — FSC stock price info (Корея) | Цены акций KRX через портал открытых данных | KOGL Type 4: атрибуция + некоммерческое + без производных; распространение запрещено | REJECTED для продукта | `https://www.data.go.kr/en/data/15094808/openapi.do` |
| JPX J-Quants (Япония) | Дневные OHLCV TSE, отчётность; бесплатный план с задержкой 12 недель | Только для частных лиц, без распространения | RESEARCH_ONLY | `jpx-jquants.com` (ключ x-api-key) |
| NSE / BSE (Индия) | Котировки, bhavcopy | Данные принадлежат биржам; распространение только по платной лицензии | REJECTED | — |
| Alpha Vantage | Цены акций США | Коммерческие условия провайдера | RESEARCH_ONLY (решение владельца: не для продукта, не в CC0) | — |
| Kraken | Крипто-котировки биржи | Условия биржи | RESEARCH_ONLY (решение владельца) | — |
| Tiingo | Цены акций | Коммерческая лицензия | RESEARCH_ONLY (решение владельца) | — |

## Выводы

1. **Акции США:** открытого государственного источника биржевых котировок нет. Безлицензионно доступны только цены сделок инсайдеров (SEC Form 4) и отчётность (XBRL). Это и есть наш путь для акций США.
2. **Другие биржи:** KRX, JPX, NSE/BSE при бесплатном доступе запрещают распространение — в продукт не идут. Единственная проверенная ранее биржа с открытой гослицензией — TWSE (вне рамок этой заявки).
3. **Крипто:** публичный блокчейн / свой узел и CC0-датасеты BigQuery.
4. **FX и облигации:** Fed H.10 и Treasury Yield Curve — public domain, добавлены в CC0-датасет (`fx.jsonl`, `bonds.jsonl`).

## Ловушки

- Сайты-агрегаторы (allratestoday, usaref, treasuryratewatch и т. п.) — перепечатка H.10 и Treasury; берём только первоисточник.
- Неофициальные «бесплатные API» NSE/BSE на GitHub — скрапинг Yahoo Finance или сайтов бирж; лицензии на данные у них нет.
- Доходности Treasury — par yields, не zero-coupon.
- H.10: строки со звёздочкой (EUR, GBP, AUD, NZD) котируются как USD за единицу валюты, остальные — единицы валюты за USD. В `fx.jsonl` это поле `quote_direction`.
