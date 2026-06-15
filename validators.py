"""
Input validation for order parameters.

Think of this module as the 'bouncer at the door':
every order parameter must pass validation before it is
allowed anywhere near the Binance API.
"""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

VALID_SIDES = {"BUY", "SELL"}
VALID_ORDER_TYPES = {"MARKET", "LIMIT", "STOP_MARKET"}   # extensible

# Binance symbol pattern: 2-20 uppercase letters/digits
_SYMBOL_RE = re.compile(r"^[A-Z0-9]{2,20}$")


# ---------------------------------------------------------------------------
# Public helpers
# ---------------------------------------------------------------------------

def validate_symbol(symbol: str) -> str:
    """Return uppercased symbol or raise ValueError."""
    cleaned = symbol.strip().upper()
    if not _SYMBOL_RE.match(cleaned):
        raise ValueError(
            f"Invalid symbol '{symbol}'. "
            "Expected 2-20 uppercase letters/digits, e.g. BTCUSDT."
        )
    return cleaned


def validate_side(side: str) -> str:
    """Return uppercased side or raise ValueError."""
    cleaned = side.strip().upper()
    if cleaned not in VALID_SIDES:
        raise ValueError(
            f"Invalid side '{side}'. Must be one of: {', '.join(sorted(VALID_SIDES))}."
        )
    return cleaned


def validate_order_type(order_type: str) -> str:
    """Return uppercased order type or raise ValueError."""
    cleaned = order_type.strip().upper()
    if cleaned not in VALID_ORDER_TYPES:
        raise ValueError(
            f"Invalid order type '{order_type}'. "
            f"Must be one of: {', '.join(sorted(VALID_ORDER_TYPES))}."
        )
    return cleaned


def validate_quantity(quantity: str | float) -> str:
    """
    Return quantity as a string representation of a positive Decimal,
    or raise ValueError.
    """
    try:
        qty = Decimal(str(quantity))
    except InvalidOperation:
        raise ValueError(f"Quantity '{quantity}' is not a valid number.")

    if qty <= 0:
        raise ValueError(f"Quantity must be > 0, got {qty}.")

    return str(qty)


def validate_price(price: str | float | None, order_type: str) -> str | None:
    """
    Validate price field.

    - LIMIT / STOP_MARKET orders require a positive price.
    - MARKET orders must have no price (returns None).
    """
    ot = order_type.strip().upper()

    if ot == "MARKET":
        if price is not None and str(price).strip() != "":
            raise ValueError("MARKET orders do not accept a price parameter.")
        return None

    # LIMIT or STOP_MARKET
    if price is None or str(price).strip() == "":
        raise ValueError(f"{ot} orders require a price.")

    try:
        p = Decimal(str(price))
    except InvalidOperation:
        raise ValueError(f"Price '{price}' is not a valid number.")

    if p <= 0:
        raise ValueError(f"Price must be > 0, got {p}.")

    return str(p)


def validate_all(
    symbol: str,
    side: str,
    order_type: str,
    quantity: str | float,
    price: str | float | None = None,
) -> dict:
    """
    Run all validations and return a clean parameter dict.

    Returns:
        {
            "symbol":     str,
            "side":       str,
            "order_type": str,
            "quantity":   str,
            "price":      str | None,
        }

    Raises:
        ValueError with a descriptive message on the first failure found.
    """
    return {
        "symbol":     validate_symbol(symbol),
        "side":       validate_side(side),
        "order_type": validate_order_type(order_type),
        "quantity":   validate_quantity(quantity),
        "price":      validate_price(price, order_type),
    }
