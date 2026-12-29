# Contributing to CartProbe

Thank you for your interest in contributing!

## Principles
- **Deterministic verification over LLM say-so:** Pass/fail decisions belong in code assertions.
- **No live secrets or real payment data:** Tests must use local mocks, synthetic data, or Stripe Test Mode.
- **Small, focused PRs:** Keep changes reviewable and covered by tests.

## Local Workflow

```bash
uv sync --dev
uv run ruff check .
uv run ruff format .
uv run pyright
uv run pytest
```

## Commit Style
We follow [Conventional Commits](https://www.conventionalcommits.org/):
- `feat:` new user-facing capability
- `fix:` bug fix
- `test:` tests or eval cases
- `docs:` documentation or ADRs
- `refactor:` code structure change without behavior change
- `chore:` tooling, CI, dependencies

## Architecture Decisions
For non-trivial design choices, add a short ADR in `docs/adr/` using [`0000-template.md`](./docs/adr/0000-template.md).
