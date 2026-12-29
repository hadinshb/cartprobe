"""Single-turn tool-calling evaluation tests (replay mode, no API key required)."""

from __future__ import annotations

import json

import pytest

from cartprobe.planner.single_turn import (
    ModelResponse,
    ScriptedReplayClient,
    ToolCall,
    execute_tool_call,
    run_single_turn,
)
from cartprobe.planner.tools import (
    TOOL_SPECS,
    calculate_expected_total,
    get_checkout_order,
)


def test_tool_specs_produce_valid_openai_schema() -> None:
    schemas = [spec.to_openai_schema() for spec in TOOL_SPECS]
    assert len(schemas) == 2
    assert schemas[0]["type"] == "function"
    assert schemas[0]["function"]["name"] == "get_checkout_order"
    assert "order_id" in schemas[0]["function"]["parameters"]["properties"]


@pytest.mark.parametrize(
    "raw_id",
    ["ORD-1001", "ord-1001", "#1001", "  1001  ", "ORD 1001"],
)
def test_eval_get_order_normalizes_formats(raw_id: str) -> None:
    client = ScriptedReplayClient(
        [
            ModelResponse(
                tool_call=ToolCall(
                    id="call_1",
                    name="get_checkout_order",
                    arguments_json=json.dumps({"order_id": raw_id}),
                )
            ),
            ModelResponse(content="Order ORD-1001 is paid and charged 9201 cents."),
        ]
    )
    result = run_single_turn(f"Check order {raw_id}", client)

    assert result.called_tool == "get_checkout_order"
    assert result.tool_result is not None
    assert result.tool_result["order_id"] == "ORD-1001"
    assert result.tool_result["charged_cents"] == 9201


def test_eval_missing_order_returns_error_as_data() -> None:
    result = get_checkout_order("ORD-9999")
    assert result["error"] == "order_not_found"
    assert result["requested_id"] == "ORD-9999"


def test_eval_calculate_expected_total_integer_math() -> None:
    # 10000 - 1500 = 8500 taxable; 8500 * 8.25% = 701.25 -> rounds half-up to 701; total = 9201
    result = calculate_expected_total(
        subtotal_cents=10000,
        discount_cents=1500,
        tax_rate_bps=825,
    )
    assert result == {
        "taxable_cents": 8500,
        "tax_cents": 701,
        "total_cents": 9201,
    }


def test_eval_calculate_total_half_up_rounding_and_floor() -> None:
    # 100 * 50 / 10000 = 0.5 -> half-up rounds to 1
    assert calculate_expected_total(100, discount_cents=0, tax_rate_bps=50)["tax_cents"] == 1
    # Discount larger than subtotal floors taxable at 0 (never negative!)
    assert calculate_expected_total(500, discount_cents=900, tax_rate_bps=1900) == {
        "taxable_cents": 0,
        "tax_cents": 0,
        "total_cents": 0,
    }


def test_eval_negative_case_no_tool_called() -> None:
    client = ScriptedReplayClient(
        [ModelResponse(content="Idempotency ensures duplicate webhook events apply once.")]
    )
    result = run_single_turn("What is idempotency in Stripe webhooks?", client)

    assert result.called_tool is None
    assert result.tool_args is None
    assert result.tool_result is None
    assert len(result.messages) == 2


def test_eval_execute_tool_call_handles_bad_inputs_safely() -> None:
    args_u, res_u = execute_tool_call(ToolCall(id="c1", name="drop_database", arguments_json="{}"))
    assert args_u is None and res_u["error"] == "unknown_tool"

    args_j, res_j = execute_tool_call(
        ToolCall(id="c2", name="get_checkout_order", arguments_json="{not json")
    )
    assert args_j is None and res_j["error"] == "invalid_json"

    args_v, res_v = execute_tool_call(
        ToolCall(
            id="c3",
            name="calculate_expected_total",
            arguments_json=json.dumps({"subtotal_cents": -50}),
        )
    )
    assert args_v is None and res_v["error"] == "invalid_args"
