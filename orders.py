"""
Order placement orchestration layer.

Analogy: if client.py is the *post office* (handles delivery),
this module is the *letter writer* — it knows what to say,
validates the content, and formats the confirmation receipt.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

from .client import BinanceFuturesClient, BinanceAPIError
from .validators import validate_all

logger = logging.getLogger("trading_bot.orders")


# ---------------------------------------------------------------------------
# Result dataclass
# ---------------------------------------------------------------------------

@dataclass
class OrderResult:
    """Structured representation of a completed (or failed) order attempt."""

    success: bool
    params: dict = field(default_factory=dict)
    response: dict = field(default_factory=dict)
    error: str = ""

    # Convenience properties for display
    @property
    def order_id(self) -> str:
        return str(self.response.get("orderId", "—"))

    @property
    def status(self) -> str:
        return self.response.get("status", "—")

    @property
    def executed_qty(self) -> str:
        return self.response.get("executedQty", "—")

    @property
    def avg_price(self) -> str:
        return self.response.get("avgPrice", self.response.get("price", "—"))

    @property
    def symbol(self) -> str:
        return self.response.get("symbol", self.params.get("symbol", "—"))

    @property
    def side(self) -> str:
        return self.response.get("side", self.params.get("side", "—"))

    @property
    def order_type(self) -> str:
        return self.response.get("type", self.params.get("order_type", "—"))


# ---------------------------------------------------------------------------
# OrderManager
# ---------------------------------------------------------------------------

class OrderManager:
    """
    High-level order interface.

    Validates inputs, delegates to BinanceFuturesClient, and
    returns an OrderResult regardless of success or failure —
    so the CLI layer never has to catch exceptions itself.
    """

    def __init__(self, client: BinanceFuturesClient) -> None:
        self._client = client

    # ------------------------------------------------------------------
    # Core placement
    # ------------------------------------------------------------------

    def place_order(
        self,
        symbol: str,
        side: str,
        order_type: str,
        quantity: str | float,
        price: str | float | None = None,
        time_in_force: str = "GTC",
        reduce_only: bool = False,
    ) -> OrderResult:
        """
        Validate inputs, place an order, and return an OrderResult.

        Never raises — all errors are captured in OrderResult.error.
        """
        # Step 1: validate
        try:
            clean = validate_all(
                symbol=symbol,
                side=side,
                order_type=order_type,
                quantity=quantity,
                price=price,
            )
        except ValueError as exc:
            logger.warning("Validation failed: %s", exc)
            return OrderResult(success=False, error=str(exc))

        logger.info("Validated params: %s", clean)

        # Step 2: place
        try:
            response = self._client.place_order(
                symbol=clean["symbol"],
                side=clean["side"],
                order_type=clean["order_type"],
                quantity=clean["quantity"],
                price=clean["price"],
                time_in_force=time_in_force,
                reduce_only=reduce_only,
            )
        except BinanceAPIError as exc:
            logger.error("Binance API error while placing order: %s", exc)
            return OrderResult(success=False, params=clean, error=str(exc))
        except Exception as exc:
            logger.error("Unexpected error while placing order: %s", exc)
            return OrderResult(success=False, params=clean, error=f"Unexpected error: {exc}")

        return OrderResult(success=True, params=clean, response=response)

    # ------------------------------------------------------------------
    # Convenience methods
    # ------------------------------------------------------------------

    def market_buy(self, symbol: str, quantity: str | float) -> OrderResult:
        return self.place_order(symbol, "BUY", "MARKET", quantity)

    def market_sell(self, symbol: str, quantity: str | float) -> OrderResult:
        return self.place_order(symbol, "SELL", "MARKET", quantity)

    def limit_buy(self, symbol: str, quantity: str | float, price: str | float) -> OrderResult:
        return self.place_order(symbol, "BUY", "LIMIT", quantity, price)

    def limit_sell(self, symbol: str, quantity: str | float, price: str | float) -> OrderResult:
        return self.place_order(symbol, "SELL", "LIMIT", quantity, price)

    def stop_market(
        self,
        symbol: str,
        side: str,
        quantity: str | float,
        stop_price: str | float,
        reduce_only: bool = True,
    ) -> OrderResult:
        """
        Place a STOP_MARKET order (bonus order type).

        Useful for stop-losses: triggers a market order when
        the mark price crosses stop_price.
        """
        return self.place_order(
            symbol=symbol,
            side=side,
            order_type="STOP_MARKET",
            quantity=quantity,
            price=stop_price,
            reduce_only=reduce_only,
        )
