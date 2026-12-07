# QuoteSpring — сбор котировок из публичного блокчейна

Первый рабочий результат: читаем реальные цены ETH напрямую из Uniswap V3
на блокчейне Ethereum, без единой лицензии.

## Как это работает

```
публичный RPC (ethereum.publicnode.com)
  → читаем события Swap из пула USDC/WETH (Uniswap V3)
    → декодируем sqrtPriceX96
      → цена = 10^(decimals1 - decimals0) / (sqrtPriceX96 / 2^96)^2
        → OHLCV свечи
```

## Запуск

```powershell
cd H:\QuoteSpring
$env:PYTHONPATH = "H:\QuoteSpring\src"
python -m quotespring.cli price
python -m quotespring.cli candles --blocks 500 --period 300
```

## Реальный результат (07.12.2026)

```
asset: WETH/USDC
price_usd: 1454.15
block: 26578695
source: ethereum_uniswap_v3
```

Цена читается прямо из блокчейна — это публичный факт о сделках,
а не чьи-то лицензированные данные.

## Тесты

```powershell
python -m pytest tests/ -v
```

6 тестов: декодирование цены, round-trip, OHLCV-агрегация.

## Что дальше

- Сбор вперёд (накопление OHLCV с момента запуска)
- Несколько пулов и пар (BTC/ETH, ETH/DAI и др.)
- PIT-метки и SHA-256
- Открытая публикация датасета (CC0)
