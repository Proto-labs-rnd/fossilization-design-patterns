"""CLI for fossilization-design-patterns.

Usage:
    fossilize fossilize skill.json --pattern death_bloom --output skill.fossil
    fossilize reconstruct skill.fossil --output restored.json
    fossilize compare left.fossil right.fossil
    fossilize validate skill.fossil
    fossilize lifecycle skill.json --output-dir ./fossils
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, Sequence

from fossilization_patterns import __version__
from fossilization_patterns.config import load_config, setup_logging
from fossilization_patterns.io import FossilReader, FossilVersioning, FossilWriter
from fossilization_patterns.models import AgentSkill
from fossilization_patterns.patterns import (
    AmberPattern,
    CompositeFossilizer,
    DeathBloomPattern,
    ExoskeletonPattern,
)


def _load_skill(path: str) -> AgentSkill:
    """Load an AgentSkill from a JSON file."""
    p = Path(path)
    if not p.exists():
        print(f"error: skill file not found: {path}", file=sys.stderr)
        raise SystemExit(1)
    try:
        return AgentSkill.from_dict(json.loads(p.read_text(encoding="utf-8")))
    except (json.JSONDecodeError, KeyError, ValueError) as exc:
        print(f"error: invalid skill file: {exc}", file=sys.stderr)
        raise SystemExit(1)


def _format_output(payload: Dict[str, Any], fmt: str) -> str:
    """Format output as JSON or key-value text."""
    if fmt == "json":
        return json.dumps(payload, indent=2, sort_keys=True)
    return "\n".join(f"{k}: {v}" for k, v in payload.items())


def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser."""
    p = argparse.ArgumentParser(
        prog="fossilize",
        description="Preserve agent skill state with fossilization design patterns.",
    )
    p.add_argument("--version", action="version", version=__version__)
    p.add_argument(
        "--config",
        default=None,
        help="Path to YAML config file (default: built-in defaults)",
    )
    sub = p.add_subparsers(dest="cmd", required=True)

    # fossilize
    f = sub.add_parser("fossilize", help="Create a fossil from a skill JSON file")
    f.add_argument("skill_json", help="Path to skill JSON file")
    f.add_argument(
        "--pattern",
        choices=["exoskeleton", "amber", "death_bloom", "composite"],
        required=True,
        help="Preservation pattern to use",
    )
    f.add_argument("--output", required=True, help="Output fossil file path")
    f.add_argument(
        "--format",
        choices=["json", "table"],
        default="json",
        help="Output format (default: json)",
    )
    f.add_argument(
        "--interval",
        type=int,
        default=5,
        help="Amber snapshot interval (default: 5)",
    )
    f.add_argument("--cause", default="cli", help="Death cause for death_bloom pattern")

    # reconstruct
    r = sub.add_parser("reconstruct", help="Reconstruct a skill from a fossil file")
    r.add_argument("fossil_file", help="Path to fossil JSON file")
    r.add_argument("--output", help="Output reconstructed skill JSON file")
    r.add_argument(
        "--format",
        choices=["json", "table"],
        default="json",
        help="Output format (default: json)",
    )

    # compare
    c = sub.add_parser("compare", help="Compare two fossil files")
    c.add_argument("left", help="Path to first fossil file")
    c.add_argument("right", help="Path to second fossil file")
    c.add_argument(
        "--format",
        choices=["json", "table"],
        default="json",
        help="Output format (default: json)",
    )

    # validate
    v = sub.add_parser("validate", help="Validate a fossil file")
    v.add_argument("fossil_file", help="Path to fossil JSON file")
    v.add_argument(
        "--format",
        choices=["json", "table"],
        default="json",
        help="Output format (default: json)",
    )

    # lifecycle
    lc = sub.add_parser("lifecycle", help="Run full lifecycle demo (exo → amber → bloom)")
    lc.add_argument("skill_json", help="Path to skill JSON file")
    lc.add_argument("--output-dir", default="./fossils", help="Output directory")
    lc.add_argument("--cause", default="lifecycle_complete", help="Death cause")

    return p


def cmd_fossilize(args: argparse.Namespace) -> int:
    """Execute the fossilize subcommand."""
    skill = _load_skill(args.skill_json)
    if args.pattern == "exoskeleton":
        fossil = ExoskeletonPattern(skill).snapshot()
    elif args.pattern == "amber":
        fossil = AmberPattern(skill, snapshot_interval=args.interval).snapshot(
            {"summary": "cli"}
        )
    elif args.pattern == "death_bloom":
        fossil = DeathBloomPattern(skill).on_death(args.cause)
    else:
        fossil = CompositeFossilizer(
            skill, snapshot_interval=args.interval, enable_signal=False
        ).die(args.cause)
    FossilWriter.write(fossil, args.output)
    print(_format_output(fossil.to_dict(), args.format))
    return 0


def cmd_reconstruct(args: argparse.Namespace) -> int:
    """Execute the reconstruct subcommand."""
    fossil = FossilReader.read(args.fossil_file)
    skill = FossilReader.reconstruct_skill(fossil)
    payload = skill.to_dict()
    if args.output:
        Path(args.output).write_text(
            json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8"
        )
    print(_format_output(payload, args.format))
    return 0


def cmd_compare(args: argparse.Namespace) -> int:
    """Execute the compare subcommand."""
    left = FossilReader.read(args.left)
    right = FossilReader.read(args.right)
    print(_format_output(FossilReader.compare(left, right), args.format))
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    """Execute the validate subcommand."""
    path = Path(args.fossil_file)
    if not path.exists():
        print(f"error: file not found: {args.fossil_file}", file=sys.stderr)
        return 1
    data = json.loads(path.read_text(encoding="utf-8"))
    try:
        FossilVersioning.validate(data)
    except ValueError as exc:
        print(f"invalid: {exc}", file=sys.stderr)
        return 1
    print(
        _format_output(
            {"valid": True, "schema_version": data.get("schema_version", 1)},
            args.format,
        )
    )
    return 0


def cmd_lifecycle(args: argparse.Namespace) -> int:
    """Execute the lifecycle demo subcommand."""
    skill = _load_skill(args.skill_json)
    out = Path(args.output_dir)
    out.mkdir(parents=True, exist_ok=True)

    results = []

    exo = ExoskeletonPattern(skill).snapshot()
    FossilWriter.write(exo, str(out / "exoskeleton.fossil"))
    results.append({"pattern": "exoskeleton", "fidelity": exo.fidelity})

    amber = AmberPattern(skill, snapshot_interval=1).snapshot(
        {"summary": "lifecycle demo"}
    )
    FossilWriter.write(amber, str(out / "amber.fossil"))
    results.append({"pattern": "amber", "fidelity": amber.fidelity})

    bloom = DeathBloomPattern(skill)
    bloom.set_task("lifecycle demo", "validate all patterns")
    death = bloom.on_death(args.cause)
    FossilWriter.write(death, str(out / "death_bloom.fossil"))
    results.append({"pattern": "death_bloom", "fidelity": death.fidelity})

    print(json.dumps(results, indent=2))
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Entry point for the fossilize CLI."""
    args = build_parser().parse_args(argv)

    if args.config:
        config = load_config(args.config)
        setup_logging(config)

    dispatch = {
        "fossilize": cmd_fossilize,
        "reconstruct": cmd_reconstruct,
        "compare": cmd_compare,
        "validate": cmd_validate,
        "lifecycle": cmd_lifecycle,
    }
    handler = dispatch.get(args.cmd)
    if handler is None:
        print(f"error: unknown command '{args.cmd}'", file=sys.stderr)
        return 1
    return handler(args)


if __name__ == "__main__":
    raise SystemExit(main())
