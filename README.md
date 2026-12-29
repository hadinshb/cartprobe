# CartProbe

**AI-powered checkout testing framework for e-commerce and payment flows.**

> *Status: Early active development (v0.1.0 scaffold). Built in public as part of the **AI Engineering for Commerce** series.*

CartProbe discovers tricky checkout and payment edge cases with an LLM scenario planner, executes them deterministically with Playwright and webhook failure injection, and verifies pass/fail with **code assertions** — never by asking an LLM to grade its own homework.

## Core Principle

**AI discovers and plans scenarios; deterministic code decides pass/fail.**

```text
CartProbe CLI / MCP Server
        │
        ▼
AI Scenario Planner (OpenAI-compatible: Ollama / Cloud)
        │  validated Pydantic Scenario Specs
        ▼
Deterministic Execution Engine
  - Checkout & Playwright runner
  - Webhook chaos & idempotency checks
  - State-machine & payment assertions
        │
        ▼
Evidence & Evaluation Reports
  - Traces, screenshots, video replay
  - Pass/Fail & regression diff (CI-ready)
```

## Planned Modes

- `cartprobe demo` — Run `BugBench` (10 intentionally planted checkout bugs) locally in seconds with no API key.
- `cartprobe webhook` — Fire duplicate, out-of-order, delayed, malformed, and timeout webhook scenarios against a local/staging endpoint.
- `cartprobe checkout` — Run checkout flows with Playwright, Stripe Test Mode, and trace/video replay.
- **AI Shopper Security Suite** — Test whether malicious product/coupon content can hijack an autonomous buying agent past deterministic policy assertions.

## Development Setup

Requires Python **3.12+** and [`uv`](https://docs.astral.sh/uv/).

```bash
uv sync --dev
uv run cartprobe --version
uv run ruff check .
uv run pyright
uv run pytest
```

## Roadmap

- [x] **Day 0:** Pro repo scaffold, CI (`ruff` + `pyright` + `pytest`), ADR & contribution templates
- [ ] **Phase I:** Scenario-planner agent loop, demo buggy store, workflow ADR, payment state machine, webhook chaos engine, `BugBench` v1
- [ ] **Phase II:** CLI + Replay mode, Stripe Test Mode adapter, context engineering, PostgreSQL regression history, Playwright replay, AI Shopper Security Suite
- [ ] **Phase III:** OpenTelemetry tracing, GitHub Actions reusable action, Ollama vs. cloud benchmarks, MCP server, `v1.0.0` release

## Safety Notice

CartProbe is designed strictly for **local demo environments, explicitly authorized staging endpoints, and Stripe Test Mode** using synthetic data.

## License

[MIT](./LICENSE)
