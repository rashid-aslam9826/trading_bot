#!/usr/bin/env python3
"""
cli.py — Command-line interface for the Binance Futures Testnet Trading Bot.

Usage examples:
    python cli.py order --symbol BTCUSDT --side BUY --type MARKET --qty 0.001
    python cli.py order --symbol BTCUSDT --side SELL --type LIMIT --qty 0.001 --price 95000
    python cli.py order --symbol ETHUSDT --side SELL --type STOP_MARKET --qty 0.01 --price 3000
    python cli.py account
    python cli.py open-orders --symbol BTCUSDT
"""

from __future__ import annotations

import argparse
import json
import os
import sys

from bot.client import BinanceFuturesClient, BinanceAPIError
from bot.logging_config import setup_logging
from bot.orders import OrderManager, OrderResult


# ---------------------------------------------------------------------------
# Formatting helpers
# ---------------------------------------------------------------------------

def _separator(char: str = "─", width: int = 60) -> str:
    return char * width


def _print_order_summary(params: dict) -> None:
    """Print the order request summary table."""
    print(_separator())
    print("  ORDER REQUEST SUMMARY")
    print(_separator())
    rows = [
        ("Symbol",     params.get("symbol", "—")),
        ("Side",       params.get("side", "—")),
        ("Order Type", params.get("order_type", "—")),
        ("Quantity",   params.get("quantity", "—")),
        ("Price",      params.get("price") or "MARKET (best available)"),
    ]
    for label, value in rows:
        print(f"  {label:<14} {value}")
    print(_separator())


def _print_order_response(result: OrderResult) -> None:
    """Print the order response details table."""
    print("  ORDER RESPONSE")
    print(_separator())
    r = result.response
    rows = [
        ("Order ID",     result.order_id),
        ("Status",       result.status),
        ("Symbol",       result.symbol),
        ("Side",         result.side),
        ("Type",         result.order_type),
        ("Executed Qty", result.executed_qty),
        ("Avg Price",    result.avg_price),
        ("Client OID",   r.get("clientOrderId", "—")),
        ("Update Time",  r.get("updateTime", "—")),
    ]
    for label, value in rows:
        print(f"  {label:<14} {value}")
    print(_separator())


def _print_success(result: OrderResult) -> None:
    _print_order_summary(result.params)
    _print_order_response(result)
    print("  ✅  ORDER PLACED SUCCESSFULLY")
    print(_separator())


def _print_failure(result: OrderResult) -> None:
    if result.params:
        _print_order_summary(result.params)
    print(_separator())
    print("  ❌  ORDER FAILED")
    print(f"  Reason: {result.error}")
    print(_separator())


# ---------------------------------------------------------------------------
# Credential loading
# ---------------------------------------------------------------------------

def _load_credentials() -> tuple[str, str]:
    """
    Load API key and secret from environment variables.
    BINANCE_API_KEY and BINANCE_API_SECRET must be set.
    """
    api_key = os.environ.get("BINANCE_API_KEY", "").strip()
    api_secret = os.environ.get("BINANCE_API_SECRET", "").strip()

    if not api_key or not api_secret:
        print(
            "\n❌  Missing credentials.\n"
            "    Set environment variables before running:\n\n"
            "      export BINANCE_API_KEY=your_key\n"
            "      export BINANCE_API_SECRET=your_secret\n"
        )
        sys.exit(1)

    return api_key, api_secret


# ---------------------------------------------------------------------------
# Sub-command handlers
# ---------------------------------------------------------------------------

def cmd_order(args: argparse.Namespace, manager: OrderManager, logger) -> int:
    """Handle the 'order' sub-command."""
    logger.info(
        "CLI order command → symbol=%s side=%s type=%s qty=%s price=%s",
        args.symbol, args.side, args.type, args.qty, args.price,
    )

    result = manager.place_order(
        symbol=args.symbol,
        side=args.side,
        order_type=args.type,
        quantity=args.qty,
        price=args.price,
        time_in_force=args.tif,
        reduce_only=args.reduce_only,
    )

    if result.success:
        _print_success(result)
        logger.info("Order success: orderId=%s status=%s", result.order_id, result.status)
        return 0
    else:
        _print_failure(result)
        logger.error("Order failure: %s", result.error)
        return 1


def cmd_account(args: argparse.Namespace, client: BinanceFuturesClient, logger) -> int:
    """Handle the 'account' sub-command."""
    print(_separator())
    print("  ACCOUNT INFORMATION")
    print(_separator())
    try:
        info = client.get_account()
        assets = [a for a in info.get("assets", []) if float(a.get("walletBalance", 0)) > 0]
        if assets:
            print(f"  {'Asset':<10} {'Wallet Balance':<20} {'Available'}")
            print("  " + "─" * 50)
            for a in assets:
                print(
                    f"  {a['asset']:<10} "
                    f"{float(a['walletBalance']):<20.4f} "
                    f"{float(a.get('availableBalance', 0)):.4f}"
                )
        else:
            print("  No funded assets found.")
        print(_separator())
        return 0
    except BinanceAPIError as exc:
        print(f"  ❌  API Error: {exc}")
        logger.error("Account fetch failed: %s", exc)
        return 1
    except Exception as exc:
        print(f"  ❌  Error: {exc}")
        logger.error("Unexpected error on account fetch: %s", exc)
        return 1


def cmd_open_orders(args: argparse.Namespace, client: BinanceFuturesClient, logger) -> int:
    """Handle the 'open-orders' sub-command."""
    symbol = args.symbol.upper() if args.symbol else None
    print(_separator())
    print(f"  OPEN ORDERS{' — ' + symbol if symbol else ''}")
    print(_separator())
    try:
        orders = client.get_open_orders(symbol)
        if not orders:
            print("  No open orders.")
        else:
            for o in orders:
                print(
                    f"  [{o.get('orderId')}] {o.get('symbol')} "
                    f"{o.get('side')} {o.get('type')} "
                    f"qty={o.get('origQty')} price={o.get('price')} "
                    f"status={o.get('status')}"
                )
        print(_separator())
        return 0
    except BinanceAPIError as exc:
        print(f"  ❌  API Error: {exc}")
        logger.error("Open orders fetch failed: %s", exc)
        return 1


# ---------------------------------------------------------------------------
# Argument parser
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="trading_bot",
        description="Binance Futures Testnet Trading Bot",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Market buy
  python cli.py order --symbol BTCUSDT --side BUY --type MARKET --qty 0.001

  # Limit sell
  python cli.py order --symbol BTCUSDT --side SELL --type LIMIT --qty 0.001 --price 95000

  # Stop-market (bonus order type)
  python cli.py order --symbol BTCUSDT --side SELL --type STOP_MARKET --qty 0.001 --price 90000

  # Account info
  python cli.py account

  # Open orders
  python cli.py open-orders --symbol BTCUSDT
        """,
    )

    parser.add_argument(
        "--log-dir", default="logs", help="Directory for log files (default: logs/)"
    )
    parser.add_argument(
        "--json", dest="output_json", action="store_true",
        help="Output raw JSON response (useful for scripting)"
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    # --- order sub-command ---
    order_p = subparsers.add_parser("order", help="Place a new order")
    order_p.add_argument("--symbol", required=True, help="Trading pair, e.g. BTCUSDT")
    order_p.add_argument(
        "--side", required=True, choices=["BUY", "SELL"],
        type=str.upper, help="Order side"
    )
    order_p.add_argument(
        "--type", required=True, choices=["MARKET", "LIMIT", "STOP_MARKET"],
        type=str.upper, metavar="ORDER_TYPE",
        help="Order type: MARKET | LIMIT | STOP_MARKET"
    )
    order_p.add_argument("--qty", required=True, type=str, help="Order quantity")
    order_p.add_argument(
        "--price", default=None, type=str,
        help="Order price (required for LIMIT and STOP_MARKET)"
    )
    order_p.add_argument(
        "--tif", default="GTC", choices=["GTC", "IOC", "FOK"],
        help="Time-in-force for LIMIT orders (default: GTC)"
    )
    order_p.add_argument(
        "--reduce-only", action="store_true",
        help="Reduce existing position only (useful for STOP_MARKET exits)"
    )

    # --- account sub-command ---
    subparsers.add_parser("account", help="Show futures account balances")

    # --- open-orders sub-command ---
    oo_p = subparsers.add_parser("open-orders", help="List open orders")
    oo_p.add_argument("--symbol", default=None, help="Filter by symbol")

    return parser


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    # Setup logging first
    logger = setup_logging(log_dir=args.log_dir)
    logger.info("=== Trading Bot session started | command=%s ===", args.command)

    # Load credentials
    api_key, api_secret = _load_credentials()

    # Build client
    try:
        client = BinanceFuturesClient(api_key=api_key, api_secret=api_secret)
        manager = OrderManager(client)
    except ValueError as exc:
        print(f"❌  Configuration error: {exc}")
        return 1

    # Dispatch
    if args.command == "order":
        exit_code = cmd_order(args, manager, logger)
        if args.output_json and hasattr(args, "_last_result"):
            print(json.dumps(args._last_result, indent=2))
        return exit_code

    elif args.command == "account":
        return cmd_account(args, client, logger)

    elif args.command == "open-orders":
        return cmd_open_orders(args, client, logger)

    return 0


if __name__ == "__main__":
    sys.exit(main())
