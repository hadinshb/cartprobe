"""Tool contracts (Pydantic v2) and deterministic tool implementations.

Each tool exposes a typed contract to the model: name, description, and a
JSON Schema derived from its Pydantic argument model.
"""

from __future__ import annotations

import re
from collections.abc import Callable
import re
from typing import Any

from pydantic import BaseModel, Field

# Synthetic local demo orders (never real customer data).
DEMO_ORDERS: dict[str, dict[str, Any]] = {
    "ORD-1001": {
        "order_id": "ORD-1001",
        "status": "paid",
        "subtotal_cents": 10000,
        "discount_cents": 1500,
        "tax_rate_bps": 825,  # 8.25% expressed in basis points (integer math!)
        "charged_cents": 9201,
    },
    "ORD-1002": {
        "order_id": "ORD-1002",
        "status": "failed",
        "subtotal_cents": 5000,
        "discount_cents": 0,
        "tax_rate_bps": 1900,  # 19.00%
        "charged_cents": 0,
    },
    "ORD-1003": {
        "order_id": "ORD-1003",
        "status": "paid",
        "subtotal_cents": 10000,
        "discount_cents": 1500,
        "tax_rate_bps": 825,
        # Intentionally planted rounding/discount bug: charged 9351 instead of 9201!
        "charged_cents": 9351,
    },
}


class GetOrderArgs(BaseModel):
    """Arguments for looking up a synthetic demo checkout order."""

    order_id: str = Field(
        ...,
        description="Order identifier such as 'ORD-1001', '#1001', or 'ord 1001'.",
    )


class CalculateTotalArgs(BaseModel):
    """Arguments for deterministic integer-math checkout total calculation."""

    subtotal_cents: int = Field(..., ge=0, description="Cart subtotal in integer cents.")
    discount_cents: int = Field(default=0, ge=0, description="Discount in integer cents.")
    tax_rate_bps: int = Field(
        default=0,
        ge=0,
        le=10000,
        description="Tax rate in basis points (e.g., 825 = 8.25%, 1900 = 19%).",
    )


_ORDER_ID_PATTERN = re.compile(r"^(?:ORD[\s_-]*)?#?\s*(\d+)$", re.IGNORECASE)


def get_checkout_order(order_id: str) -> dict[str, Any]:
    """Look up a checkout order by ID, normalizing common input formats.

    Requirements:
      1. Normalize inputs like "ord-1001", "#1001", "  1001  ", "ORD 1001"
         into the canonical key "ORD-1001".
      2. If found in DEMO_ORDERS, return a shallow copy of the order dict.
      3. If not found, return an error dict as data (do not raise):
         {"error": "order_not_found", "requested_id": order_id, "normalized_id": normalized}
    """
    raw = order_id.strip()
    match = _ORDER_ID_PATTERN.match(raw)
    normalized = f"ORD-{match.group(1)}" if match else raw.upper()

    order = DEMO_ORDERS.get(normalized)
    if order is None:
        return {
            "error": "order_not_found",
            "requested_id": order_id,
            "normalized_id": normalized,
        }
    return order.copy()


def calculate_expected_total(
    subtotal_cents: int,
    discount_cents: int = 0,
    tax_rate_bps: int = 0,
) -> dict[str, int]:
    """Compute checkout total using integer math (half-up rounding for tax).

    Requirements:
      1. taxable = max(0, subtotal_cents - discount_cents)
      2. tax_cents = (taxable * tax_rate_bps + 5_000) // 10_000
      3. total_cents = taxable + tax_cents
      4. Return {"taxable_cents": taxable, "tax_cents": tax_cents, "total_cents": total_cents}
    """
    taxable = max(0, subtotal_cents - discount_cents)
    tax_cents = (taxable * tax_rate_bps + 5_000) // 10_000
    total_cents = taxable + tax_cents
    return {
        "taxable_cents": taxable,
        "tax_cents": tax_cents,
        "total_cents": total_cents,
    }


ToolHandler = Callable[..., dict[str, Any]]


class ToolSpec(BaseModel):
    """Schema metadata sent to an OpenAI-compatible LLM endpoint."""

    name: str
    description: str
    args_model: type[BaseModel]

    def to_openai_schema(self) -> dict[str, Any]:
        """Convert this tool contract into the standard OpenAI tools[] JSON format."""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.args_model.model_json_schema(),
            },
        }


TOOL_SPECS: list[ToolSpec] = [
    ToolSpec(
        name="get_checkout_order",
        description=(
            "Fetch a checkout order's payment status, subtotal, discount, tax rate, and "
            "charged amount. Use when the user asks about a specific order ID."
        ),
        args_model=GetOrderArgs,
    ),
    ToolSpec(
        name="calculate_expected_total",
        description=(
            "Calculate the exact expected checkout total in integer cents given subtotal, "
            "discount, and tax rate in basis points. Do not use for general concept questions."
        ),
        args_model=CalculateTotalArgs,
    ),
]

TOOL_HANDLERS: dict[str, ToolHandler] = {
    "get_checkout_order": get_checkout_order,
    "calculate_expected_total": calculate_expected_total,
}
