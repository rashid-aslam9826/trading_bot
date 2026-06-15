# Binance Futures Testnet Trading Bot

A clean, production-style Python trading bot for placing **MARKET**, **LIMIT**, and **STOP_MARKET** orders on the Binance USDT-M Futures Testnet. Built with a layered architecture, structured logging, and robust input validation.

---

## Table of Contents

- [Project Structure](#project-structure)
- [Setup](#setup)
- [How to Run](#how-to-run)
- [Run Examples](#run-examples)
- [Output Format](#output-format)
- [Logging](#logging)
- [Assumptions & Design Decisions](#assumptions--design-decisions)
- [Bonus Features](#bonus-features)

---

## Project Structure

```
trading_bot/
├── bot/
│   ├── __init__.py          # Package exports
│   ├── client.py            # Binance REST API wrapper (signing, requests, error handling)
│   ├── orders.py            # Order orchestration + OrderResult dataclass
│   ├── validators.py        # Input validation (symbol, side, type, qty, price)
│   └── logging_config.py   # Dual handler logging (file + console)
├── logs/
│   └── trading_bot_YYYYMMDD.log   # Auto-created on first run
├── cli.py                   # CLI entry point (argparse)
├── requirements.txt
└── README.md
```

**Layer analogy:**
- `validators.py` = bouncer at the door — no bad data enters
- `client.py` = post office — handles stamps (HMAC signing) and delivery
- `orders.py` = letter writer — knows what to say and formats the receipt
- `cli.py` = the front desk — takes user input and routes it

---

## Setup

### 1. Prerequisites

- Python 3.8+
- A Binance Futures Testnet account

### 2. Register on Binance Futures Testnet

1. Visit [https://testnet.binancefuture.com](https://testnet.binancefuture.com)
2. Log in with your GitHub or Google account
3. Navigate to **API Management** → Generate a new API key
4. Copy your **API Key** and **Secret Key**

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Set your API credentials

**Linux / macOS:**
```bash
export BINANCE_API_KEY=your_api_key_here
export BINANCE_API_SECRET=your_api_secret_here
```

**Windows (Command Prompt):**
```cmd
set BINANCE_API_KEY=your_api_key_here
set BINANCE_API_SECRET=your_api_secret_here
```

**Windows (PowerShell):**
```powershell
$env:BINANCE_API_KEY="your_api_key_here"
$env:BINANCE_API_SECRET="your_api_secret_here"
```

> **Security note:** Never hardcode credentials in source files. The bot reads them exclusively from environment variables.

---

## How to Run

```bash
python cli.py <command> [options]
```

### Available commands

| Command | Description |
|---|---|
| `order` | Place a new order (MARKET / LIMIT / STOP_MARKET) |
| `account` | Show futures account balances |
| `open-orders` | List open orders (optionally filtered by symbol) |

### Order command options

| Flag | Required | Description |
|---|---|---|
| `--symbol` | ✅ | Trading pair, e.g. `BTCUSDT` |
| `--side` | ✅ | `BUY` or `SELL` |
| `--type` | ✅ | `MARKET`, `LIMIT`, or `STOP_MARKET` |
| `--qty` | ✅ | Order quantity |
| `--price` | ⚠️ | Required for `LIMIT` and `STOP_MARKET` |
| `--tif` | ❌ | Time-in-force for LIMIT: `GTC` (default), `IOC`, `FOK` |
| `--reduce-only` | ❌ | Flag to mark as reduce-only (useful with `STOP_MARKET`) |
| `--log-dir` | ❌ | Override log output directory (default: `logs/`) |

---

## Run Examples

### Place a MARKET BUY order
```bash
python cli.py order --symbol BTCUSDT --side BUY --type MARKET --qty 0.001
```

### Place a LIMIT SELL order
```bash
python cli.py order --symbol BTCUSDT --side SELL --type LIMIT --qty 0.001 --price 95000
```

### Place a LIMIT BUY order with IOC time-in-force
```bash
python cli.py order --symbol ETHUSDT --side BUY --type LIMIT --qty 0.01 --price 3200 --tif IOC
```

### Place a STOP_MARKET order (bonus order type)
```bash
python cli.py order --symbol BTCUSDT --side SELL --type STOP_MARKET --qty 0.001 --price 90000 --reduce-only
```

### View account balances
```bash
python cli.py account
```

### List open orders for a symbol
```bash
python cli.py open-orders --symbol BTCUSDT
```

### Help
```bash
python cli.py --help
python cli.py order --help
```

---

## Output Format

A successful LIMIT order looks like this:

```
────────────────────────────────────────────────────────────
  ORDER REQUEST SUMMARY
────────────────────────────────────────────────────────────
  Symbol         BTCUSDT
  Side           SELL
  Order Type     LIMIT
  Quantity       0.001
  Price          95000
────────────────────────────────────────────────────────────
  ORDER RESPONSE
────────────────────────────────────────────────────────────
  Order ID       4611686018427387999
  Status         NEW
  Symbol         BTCUSDT
  Side           SELL
  Type           LIMIT
  Executed Qty   0
  Avg Price      0
  Client OID     testnet_xyz789
  Update Time    1749720136002
────────────────────────────────────────────────────────────
  ✅  ORDER PLACED SUCCESSFULLY
────────────────────────────────────────────────────────────
```

---

## Logging

Logs are written to `logs/trading_bot_YYYYMMDD.log` automatically.

- **File handler** captures DEBUG and above (full request/response detail)
- **Console handler** shows INFO and above (clean summary)

Log format:
```
2025-06-12 11:00:01 | INFO     | trading_bot.client | → POST /fapi/v1/order | params={...}
2025-06-12 11:00:02 | DEBUG    | trading_bot.client | ← HTTP 200 | body={...}
2025-06-12 11:00:02 | INFO     | trading_bot.orders | Order placed → orderId=... status=FILLED
```

Sample log files for a MARKET order, LIMIT order, STOP_MARKET order, and a validation failure are included in `logs/trading_bot_20250612.log`.

---

## Assumptions & Design Decisions

1. **Testnet only** — `TESTNET_BASE_URL` is hardcoded to `https://testnet.binancefuture.com`. Override with a `base_url` argument on `BinanceFuturesClient` if needed.

2. **USDT-M Futures** — all endpoints target the `/fapi/v1` and `/fapi/v2` paths (USDT-margined contracts), not COIN-M (`/dapi`).

3. **No third-party SDK** — uses only `requests` for REST calls. This avoids SDK version drift and makes the signing logic fully transparent.

4. **Credentials via environment variables** — industry best practice; no `.env` file dependency to keep the `requirements.txt` minimal.

5. **OrderResult never raises** — the `OrderManager.place_order()` method catches all exceptions and returns a structured `OrderResult`. This makes the CLI layer simple and testable.

6. **Decimal for quantities and prices** — avoids floating-point precision bugs (e.g., `0.1 + 0.2 ≠ 0.3` in IEEE 754). All numeric validation uses Python's `decimal.Decimal`.

7. **`timeInForce` defaults to GTC** — "Good Till Cancelled" is the most intuitive default for a testnet bot. Users can override with `--tif IOC` or `--tif FOK`.

---

## Bonus Features

- ✅ **STOP_MARKET order type** — third order type beyond MARKET and LIMIT. Triggers a market exit when the mark price crosses the stop price. Ideal for stop-loss use cases.
- ✅ **`account` sub-command** — shows live wallet balances from the testnet account.
- ✅ **`open-orders` sub-command** — lists all active open orders, filterable by symbol.
- ✅ **`--reduce-only` flag** — prevents accidentally opening positions when placing protective stops.
