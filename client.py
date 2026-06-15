"""
Binance Futures Testnet REST client.

Analogy: think of this module as a *typed envelope factory*.
Every outbound message to Binance gets the right stamp
(HMAC-SHA256 signature) and the right return address
(correct base URL), while every inbound reply is
unwrapped and logged before being handed upstream.
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import time
from typing import Any
from urllib.parse import urlencode

import requests

logger = logging.getLogger("trading_bot.client")

# Binance USDT-M Futures testnet base URL
TESTNET_BASE_URL = "https://testnet.binancefuture.com"


class BinanceAPIError(Exception):
    """Raised when the Binance API returns a non-2xx response or error payload."""

    def __init__(self, code: int, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(f"[{code}] {message}")


class BinanceFuturesClient:
    """
    Thin wrapper around the Binance USDT-M Futures REST API.

    Responsibilities:
      - Attach API key header to every request.
      - Sign SIGNED endpoints with HMAC-SHA256.
      - Log every request and response (or error) at DEBUG level.
      - Raise BinanceAPIError for API-level errors.
      - Raise requests.exceptions.* for transport-level errors.
    """

    def __init__(self, api_key: str, api_secret: str, base_url: str = TESTNET_BASE_URL) -> None:
        if not api_key or not api_secret:
            raise ValueError("api_key and api_secret must not be empty.")

        self._api_key = api_key
        self._api_secret = api_secret
        self._base_url = base_url.rstrip("/")

        self._session = requests.Session()
        self._session.headers.update(
            {
                "X-MBX-APIKEY": self._api_key,
                "Content-Type": "application/x-www-form-urlencoded",
            }
        )
        logger.info("BinanceFuturesClient ready → %s", self._base_url)

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _sign(self, params: dict) -> dict:
        """Append timestamp + HMAC-SHA256 signature to params dict."""
        params["timestamp"] = int(time.time() * 1000)
        query_string = urlencode(params)
        signature = hmac.new(
            self._api_secret.encode("utf-8"),
            query_string.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        params["signature"] = signature
        return params

    def _request(
        self,
        method: str,
        path: str,
        params: dict | None = None,
        signed: bool = False,
    ) -> Any:
        """
        Core HTTP dispatch.

        Args:
            method: HTTP verb ('GET', 'POST', …).
            path:   API path, e.g. '/fapi/v1/order'.
            params: Query / body parameters.
            signed: Whether to attach timestamp + signature.

        Returns:
            Parsed JSON response.

        Raises:
            BinanceAPIError: API returned an error payload.
            requests.exceptions.RequestException: Network / transport error.
        """
        params = params or {}
        if signed:
            params = self._sign(params)

        url = f"{self._base_url}{path}"
        logger.debug("→ %s %s | params=%s", method, url, {k: v for k, v in params.items() if k != "signature"})

        try:
            if method.upper() in ("GET", "DELETE"):
                response = self._session.request(method, url, params=params, timeout=10)
            else:
                response = self._session.request(method, url, data=params, timeout=10)
        except requests.exceptions.Timeout:
            logger.error("Request timed out: %s %s", method, url)
            raise
        except requests.exceptions.ConnectionError as exc:
            logger.error("Connection error: %s", exc)
            raise

        logger.debug("← HTTP %s | body=%s", response.status_code, response.text[:500])

        # Binance returns errors as JSON even on 4xx/5xx
        try:
            data = response.json()
        except ValueError:
            response.raise_for_status()
            return response.text

        if isinstance(data, dict) and "code" in data and data["code"] != 200:
            # Binance error codes are negative integers (e.g. -1121)
            if isinstance(data["code"], int) and data["code"] < 0:
                logger.error("Binance API error: %s", data)
                raise BinanceAPIError(data["code"], data.get("msg", "Unknown error"))

        response.raise_for_status()
        return data

    # ------------------------------------------------------------------
    # Public API methods
    # ------------------------------------------------------------------

    def get_server_time(self) -> dict:
        """Check connectivity and return server time."""
        return self._request("GET", "/fapi/v1/time")

    def get_exchange_info(self) -> dict:
        """Return exchange trading rules and symbol information."""
        return self._request("GET", "/fapi/v1/exchangeInfo")

    def get_account(self) -> dict:
        """Return futures account information (requires signing)."""
        return self._request("GET", "/fapi/v2/account", signed=True)

    def place_order(
        self,
        symbol: str,
        side: str,
        order_type: str,
        quantity: str,
        price: str | None = None,
        time_in_force: str | None = None,
        stop_price: str | None = None,
        reduce_only: bool = False,
    ) -> dict:
        """
        Place an order on Binance USDT-M Futures Testnet.

        Args:
            symbol:        Trading pair, e.g. 'BTCUSDT'.
            side:          'BUY' or 'SELL'.
            order_type:    'MARKET', 'LIMIT', or 'STOP_MARKET'.
            quantity:      Order quantity as string.
            price:         Limit price (required for LIMIT/STOP_MARKET).
            time_in_force: 'GTC', 'IOC', 'FOK' (required for LIMIT).
            stop_price:    Stop trigger price (for STOP_MARKET).
            reduce_only:   Whether to reduce position only.

        Returns:
            Raw Binance order response dict.
        """
        params: dict[str, Any] = {
            "symbol":   symbol,
            "side":     side,
            "type":     order_type,
            "quantity": quantity,
        }

        if order_type == "LIMIT":
            params["price"] = price
            params["timeInForce"] = time_in_force or "GTC"

        if order_type == "STOP_MARKET":
            params["stopPrice"] = stop_price or price

        if reduce_only:
            params["reduceOnly"] = "true"

        logger.info(
            "Placing order → symbol=%s side=%s type=%s qty=%s price=%s",
            symbol, side, order_type, quantity, price or "MARKET",
        )

        response = self._request("POST", "/fapi/v1/order", params=params, signed=True)
        logger.info("Order placed → orderId=%s status=%s", response.get("orderId"), response.get("status"))
        return response

    def cancel_order(self, symbol: str, order_id: int) -> dict:
        """Cancel an open order by orderId."""
        params = {"symbol": symbol, "orderId": order_id}
        return self._request("DELETE", "/fapi/v1/order", params=params, signed=True)

    def get_open_orders(self, symbol: str | None = None) -> list:
        """Return all open orders, optionally filtered by symbol."""
        params = {}
        if symbol:
            params["symbol"] = symbol
        return self._request("GET", "/fapi/v1/openOrders", params=params, signed=True)
