# Contributing

## Development Setup

```bash
pip install -e ".[dev]"
```

## Running Tests

```bash
pytest                    # all tests
pytest -q                 # quiet
pytest -k "test_cli"      # only CLI tests
pytest -v                 # verbose
```

## Code Structure

- `src/fossilization_patterns/` — main package
  - `models.py` — data classes (AgentSkill, SkillComponent, Fossil)
  - `patterns.py` — preservation patterns
  - `io.py` — file I/O and versioning
  - `config.py` — configuration loading
  - `cli.py` — command-line interface
- `tests/` — test suite
- `examples/` — usage examples

## Guidelines

- Zero runtime dependencies (stdlib only)
- All public functions have docstrings
- Tests cover edge cases and error paths
- Run `pytest` before committing
