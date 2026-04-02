# Changelog

## 0.2.0 (2026-04-02)

### Changed
- Restructured to `src/` package layout with proper modules
- Split codebase: `models.py`, `patterns.py`, `io.py`, `config.py`, `cli.py`
- Enhanced error messages with actionable context
- Added input validation to `record_failure()`, `set_task()`, `AmberPattern.__init__()`
- CLI: added `--cause` flag, `lifecycle` subcommand, `--config` flag
- CLI: graceful error handling for missing/invalid files

### Added
- `fossilization_patterns.config` module: YAML config loading, validation, defaults
- 71 tests (up from 9): models, patterns, I/O, config, CLI, edge cases
- `ORIGINS.md` with source experiment references
- `.gitignore` with comprehensive Python ignores
- Proper `pyproject.toml` with optional deps, classifiers, keywords

## 0.1.0

- Initial release
- Exoskeleton, Amber, and Death Bloom patterns
- Atomic fossil writer and reader/reconstructor
- CLI, tests, docs, and sample lifecycle demo
