# QuoteSpring

**[Запуск и ограничения текущих данных](START_HERE.md)**

**Открытый узел котировок** — источник рыночных цен из публичных данных, без лицензий и письменных разрешений.

> Родник котировок: цены криптовалют, акций, облигаций, металлов, нефти и других активов — из публичных блокчейнов и открытых государственных данных. Публикуется как **CC0** (общественное достояние).

## Принцип

Котировки — это факты о публичных сделках. Сами сделки на публичных блокчейнах и открытых биржах — публичная информация. Мы не перепродаём данные бирж и провайдеров: мы собираем публичные факты, нормализуем и отдаём нашу компиляцию миру.

```
публичные источники (без лицензии)
  ├─ свой узел Ethereum / Bitcoin → on-chain сделки DEX
  ├─ открытые государственные биржи (TWSE и др.)
  └─ public domain / CC0 датасеты
        ↓
свой сборщик (Python, open source)
  ├─ нормализация OHLCV
  ├─ PIT-метки (дата публикации)
  ├─ SHA-256 хеширование
  └─ журнал версий
        ↓
открытый датасет (CC0)
  ├─ CSV / Parquet
  ├─ документация методологии
  └─ простой API (позже)
        ↓
потребители
  ├─ DREAM (наш продукт)
  ├─ исследователи
  └─ любой проект в мире
```

## Статус

**RESEARCH_ONLY / PUBLIC FEED** — сборщик и публичный снимок работают, но модели и автодопуск отсутствуют. Публичная витрина: https://flumos1.github.io/QuoteSpring/
Актуальный исправленный снимок: `2026-12-17-r1` (1241 запись; 29 crypto, 20 SEC Form 4, 10 metals, 7 FX, 1175 bonds) — он же лежит в `QuoteSpring-Data/snapshots/2026-12-17-r1`. Корневой `data/` в `QuoteSpring-Data` — историческая версия; не использовать её как текущую.

### Классы активов

| Класс | Источник | Статус |
|---|---|---|
| Крипто | публичный блокчейн (DEX свопы) | LIVE, 29 записей в снимке 2026-12-17-r1 |
| Облигации | US Treasury (public domain) | LIVE, 1175 записей |
| FX | Fed H.10 (public domain) | LIVE, 7 пар |
| Сырьё и металлы | World Bank Pink Sheet (CC BY 4.0) | LIVE, 10 записей |
| Акции США | SEC EDGAR Form 4 (public domain) | RESEARCH_ONLY, 20 инсайдерских сделок; OHLCV без лицензии нет |
| Акции Тайваня | TWSE (открытая лицензия) | RESEARCH_ONLY до отдельного релиза |

## Лицензия

- **Код** — MIT (наше ПО, открытый сборщик).
- **Данные** — CC0 (наша компиляция публичных фактов — в общественное достояние).
- **Исходные данные** — уже public domain / открытые лицензии у их владельцев.

## Навигация

1. [Концепция](docs/01-concept.md) — зачем и как.
2. [Методология](docs/02-methodology.md) — как собираем, нормализуем, метим PIT.
3. [Источники](docs/03-sources.md) — реестр публичных источников.
4. [Политика безлицензионных источников](docs/08-license-free-policy.md) — только открытые/OSINT источники; Alpha Vantage, Kraken, Tiingo — только внутреннее исследование, не в продукте и не в CC0.
5. [Реестр открытых источников](registers/open-data-sources.md) — источник → что даёт → лицензия → статус → доступ.

## Структура

| Путь | Что это |
|---|---|
| `src/quotespring/` | сборщик котировок |
| `docs/` | концепция, методология, источники |
| `data/` | собранные датасеты (не в git) |
| `tests/` | тесты |
| `tools/` | утилиты |

## Open Quotes Feed (CC0) API

Машиночитаемый манифест открытого датасета котировок.

**Манифест:** `site/data/public/api/index.json` (схема `quotespring.feed.v1`)

```jsonc
{
  "schema": "quotespring.feed.v1",
  "updated_at": "2026-12-10T08:43:23Z",   // UTC ISO
  "license": "CC0-1.0",
  "files": [
    { "name": "crypto.jsonl",       "records": 34, "sha256": "...", "bytes": ... },
    { "name": "us_insiders.jsonl",  "records": 20, "sha256": "...", "bytes": ... },
    { "name": "metals.jsonl",       "records": 10, "sha256": "...", "bytes": ... },
    { "name": "fx.jsonl",           "records": 7,  "sha256": "...", "bytes": ... },   // Fed H.10, public domain
    { "name": "bonds.jsonl",        "records": 1175, "sha256": "...", "bytes": ... }  // US Treasury yield curve, public domain
  ],
  "note": "Open Quotes Feed — public-domain compilation..."
}
```

### Как использовать

**Git raw (после публикации репозитория):**
```
https://raw.githubusercontent.com/Flumos1/QuoteSpring/main/site/data/public/api/index.json
```

**Локально:**
```python
import json, pathlib
feed = json.loads(pathlib.Path("data/public/api/index.json").read_text())
for f in feed["files"]:
    print(f["name"], f["records"], "records")
```

### Лицензия

Данные публикуются под **CC0-1.0** (общественное достояние).  
Ограничение: бесплатные публичные RPC имеют лимиты запросов — для продакшена используйте свой узел.

### Пересборка

```powershell
$env:PYTHONPATH = 'H:\QuoteSpring\src'
python tools/build_public_dataset.py   # собрать JSONL
python tools/publish_feed.py           # обновить манифест
```

## Непрерывный сбор котировок

### Локально — Windows Task Scheduler

```powershell
# Однократный запуск (проверка):
$env:PYTHONPATH = 'H:\QuoteSpring\src'
python tools/scheduled_collect.py

# Регистрация задачи (каждые 60 минут):
.\scripts\install_task.ps1 -IntervalMinutes 60

# Удалить задачу:
Unregister-ScheduledTask -TaskName 'QuoteSpring-Collect' -Confirm:$false
```

Лог пишется в `data/collect.log` (в git не входит).

### CI — GitHub Actions

`.github/workflows/quotes-collect.yml` запускает сбор каждые 6 часов.
В CI данные не коммитятся (`data/` в `.gitignore`).
Для публикации в `QuoteSpring-Data` нужен секрет `QUOTESPRING_DATA_TOKEN`.

### Ограничение

Бесплатные публичные RPC имеют лимиты запросов. Для продакшена — свой узел (Geth/Erigon).
