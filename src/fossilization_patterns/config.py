"""Configuration loading and validation for fossilization patterns."""

from __future__ import annotations

import logging
import sys
from pathlib import Path
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)

DEFAULT_CONFIG: Dict[str, Any] = {
    "snapshot_interval": 5,
    "fossil_directory": ".fossils",
    "pattern_defaults": {
        "primary": "death_bloom",
        "periodic": "amber",
        "state_change": "exoskeleton",
    },
    "logging": {
        "level": "WARNING",
        "format": "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    },
}

VALID_PRIMARY_PATTERNS = {"exoskeleton", "amber", "death_bloom"}
VALID_LOG_LEVELS = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}


def load_config(config_path: Optional[str] = None) -> Dict[str, Any]:
    """Load configuration from a YAML file with fallback to defaults.

    Args:
        config_path: Path to a YAML config file. If None, returns defaults.

    Returns:
        Merged configuration dictionary.

    Raises:
        FileNotFoundError: If config_path is provided but doesn't exist.
        ValueError: If config values are invalid.
    """
    config = dict(DEFAULT_CONFIG)

    if config_path is None:
        return config

    path = Path(config_path)
    if not path.exists():
        raise FileNotFoundError(f"config file not found: {config_path}")

    try:
        import yaml  # type: ignore[import-untyped]
    except ImportError:
        logger.warning("PyYAML not installed; using defaults")
        return config

    with open(path, "r", encoding="utf-8") as f:
        user_config = yaml.safe_load(f) or {}

    config = _deep_merge(config, user_config)
    validate_config(config)
    return config


def validate_config(config: Dict[str, Any]) -> None:
    """Validate configuration values.

    Args:
        config: Configuration dictionary to validate.

    Raises:
        ValueError: If any value is invalid.
    """
    interval = config.get("snapshot_interval", 5)
    if not isinstance(interval, int) or interval < 1:
        raise ValueError("snapshot_interval must be a positive integer")

    fossil_dir = config.get("fossil_directory", ".fossils")
    if not isinstance(fossil_dir, str) or not fossil_dir.strip():
        raise ValueError("fossil_directory must be a non-empty string")

    pattern_defaults = config.get("pattern_defaults", {})
    for key, value in pattern_defaults.items():
        if value not in VALID_PRIMARY_PATTERNS:
            raise ValueError(
                f"pattern_defaults.{key} must be one of {sorted(VALID_PRIMARY_PATTERNS)}, "
                f"got '{value}'"
            )

    log_level = config.get("logging", {}).get("level", "WARNING")
    if log_level not in VALID_LOG_LEVELS:
        raise ValueError(
            f"logging.level must be one of {sorted(VALID_LOG_LEVELS)}, got '{log_level}'"
        )


def setup_logging(config: Dict[str, Any]) -> None:
    """Configure logging from config dictionary."""
    log_cfg = config.get("logging", {})
    level = getattr(logging, log_cfg.get("level", "WARNING"), logging.WARNING)
    fmt = log_cfg.get("format", DEFAULT_CONFIG["logging"]["format"])
    logging.basicConfig(level=level, format=fmt, stream=sys.stderr)


def _deep_merge(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    """Recursively merge override into base."""
    result = dict(base)
    for key, value in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = value
    return result
