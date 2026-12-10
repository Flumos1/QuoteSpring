# 09 — Свой Ethereum-узел для стабильного сбора крипто-котировок

Бесплатные публичные RPC (Infura free tier, Alchemy free tier, Ankr public)
имеют лимиты: 100 000–300 000 запросов в сутки и жёсткий rate-limit по IP.
При непрерывном сборе DEX-свопов эти лимиты заканчиваются за часы.
Собственный полный узел снимает ограничения полностью.

---

## 1. Выбор клиента

| Клиент | Режим | Диск (полный) | RAM | Плюсы |
|--------|-------|---------------|-----|-------|
| **Geth** (go-ethereum) | full / snap | ~1.1 ТБ (snap-sync) | 16 ГБ | официальный клиент, богатая документация |
| **Erigon** | full | ~2.5 ТБ | 32 ГБ | быстрее парсит историю, компактнее хранит состояние в долгосрочной перспективе |
| **Nethermind** | full / archive | ~1.1 ТБ | 16 ГБ | .NET, хорошая поддержка Windows |

Для QuoteSpring достаточно **snap-sync Geth** или **Nethermind** — архивный
режим не нужен, котировки читаются из последних блоков.

---

## 2. Требования к железу

| Компонент | Минимум | Рекомендация |
|-----------|---------|--------------|
| CPU | 4 ядра | 8+ ядер |
| RAM | 16 ГБ | 32 ГБ |
| Диск | 1.2 ТБ SSD | 2 ТБ NVMe |
| Сеть | 25 Мбит/с | 100 Мбит/с, без лимита трафика |

> Диск **обязательно SSD/NVMe** — HDD не успевает за скоростью записи
> во время первоначальной синхронизации.

---

## 3. Установка Geth (snap-sync)

### Linux / WSL2

```bash
# Ubuntu/Debian
sudo add-apt-repository -y ppa:ethereum/ethereum
sudo apt update && sudo apt install -y geth

# Запуск (mainnet, snap-sync, HTTP-RPC на localhost)
geth \
  --syncmode snap \
  --http --http.addr 127.0.0.1 --http.port 8545 \
  --http.api eth,net,web3 \
  --datadir /data/geth \
  --maxpeers 50
```

### Windows (нативно)

```powershell
# Скачать бинарник: https://geth.ethereum.org/downloads/
# Распаковать, добавить в PATH, затем:
geth `
  --syncmode snap `
  --http --http.addr 127.0.0.1 --http.port 8545 `
  --http.api eth,net,web3 `
  --datadir D:\geth-data `
  --maxpeers 50
```

Первоначальная синхронизация занимает **12–48 часов** в зависимости от
скорости сети и диска.

---

## 4. Установка Erigon

```bash
# Собрать из исходников (Go 1.21+)
git clone https://github.com/ledgerwatch/erigon.git
cd erigon && make erigon

# Запуск
./build/bin/erigon \
  --chain mainnet \
  --datadir /data/erigon \
  --http --http.addr 127.0.0.1 --http.port 8545 \
  --http.api eth,net,web3,ots
```

Erigon синхронизируется быстрее Geth по истории, но потребляет больше
оперативной памяти в пике (~28 ГБ).

---

## 5. Переключение `RpcClient` на свой узел

В QuoteSpring HTTP-клиент к Ethereum описан в
`src/quotespring/rpc_client.py`. По умолчанию используется публичный RPC.

### Через переменную окружения

```dotenv
# .env  (не коммитить!)
ETH_RPC_URL=http://127.0.0.1:8545
```

```python
# src/quotespring/rpc_client.py (фрагмент)
import os
_DEFAULT_RPC = os.getenv("ETH_RPC_URL", "https://cloudflare-eth.com")
```

### Явно при инициализации

```python
from quotespring.rpc_client import RpcClient

client = RpcClient(url="http://127.0.0.1:8545")
```

### Проверка соединения

```python
import requests, json

rpc = "http://127.0.0.1:8545"
payload = {"jsonrpc": "2.0", "method": "eth_blockNumber", "params": [], "id": 1}
r = requests.post(rpc, json=payload, timeout=5)
block = int(r.json()["result"], 16)
print(f"Текущий блок: {block:,}")
```

---

## 6. Мониторинг синхронизации

```bash
# Geth — прогресс через консоль
geth attach http://127.0.0.1:8545 --exec "eth.syncing"
# Если false — узел синхронизирован.

# Erigon — диагностика через metrics
curl http://127.0.0.1:6060/metrics | grep erigon_sync
```

---

## 7. Автозапуск

### systemd (Linux)

```ini
# /etc/systemd/system/geth.service
[Unit]
Description=Geth Ethereum Node
After=network.target

[Service]
User=ethereum
ExecStart=/usr/bin/geth \
  --syncmode snap \
  --http --http.addr 127.0.0.1 --http.port 8545 \
  --http.api eth,net,web3 \
  --datadir /data/geth
Restart=on-failure
RestartSec=10

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now geth
```

### Windows Task Scheduler / NSSM

```powershell
# Установить NSSM: https://nssm.cc
nssm install Geth "C:\geth\geth.exe" `
  "--syncmode snap --http --http.addr 127.0.0.1 --http.port 8545 --datadir D:\geth-data"
nssm start Geth
```

---

## 8. Безопасность

- RPC слушает только `127.0.0.1` — **не открывать** на публичный интерфейс без
  аутентификации и TLS.
- Для доступа с другой машины: SSH-туннель (`ssh -L 8545:127.0.0.1:8545 user@node`).
- Не включать `personal` в `--http.api` — это открывает управление ключами.

---

## 9. Ссылки

- Geth: <https://geth.ethereum.org/docs/getting-started>
- Erigon: <https://github.com/ledgerwatch/erigon>
- Nethermind: <https://docs.nethermind.io/>
- ethereum.org — запуск узла: <https://ethereum.org/en/run-a-node/>
