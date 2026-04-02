"""I/O operations: reading, writing, and versioning fossil files."""

from __future__ import annotations

import json
import logging
import os
import tempfile
from dataclasses import asdict
from pathlib import Path
from typing import Any, Dict, List

from fossilization_patterns.models import (
    VALID_PATTERNS,
    AgentSkill,
    Fossil,
    SkillComponent,
)

logger = logging.getLogger(__name__)


class FossilWriter:
    """Atomic JSON writer for fossil files.

    Uses tempfile + os.replace for crash-safe writes.
    """

    @staticmethod
    def write(fossil: Fossil, path: str) -> str:
        """Write a fossil to disk atomically.

        Args:
            fossil: The fossil to serialize.
            path: Destination file path.

        Returns:
            The absolute path of the written file.

        Raises:
            OSError: If the write fails after cleanup attempt.
        """
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(fossil.to_dict(), indent=2, sort_keys=True)
        fd, tmp_path = tempfile.mkstemp(
            prefix=target.name, suffix=".tmp", dir=str(target.parent)
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(tmp_path, target)
        except Exception:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
            raise
        logger.debug("Fossil written to %s", target)
        return str(target)


class FossilVersioning:
    """Schema validation and migration for fossil data."""

    CURRENT_VERSION = 1

    @staticmethod
    def validate(data: Dict[str, Any]) -> None:
        """Validate fossil data has required fields and valid values.

        Args:
            data: Parsed JSON dictionary to validate.

        Raises:
            ValueError: If required fields are missing or values are invalid.
        """
        if not isinstance(data, dict):
            raise ValueError("fossil data must be a JSON object")
        for field_name in ("pattern", "skill_name", "timestamp"):
            if field_name not in data:
                raise ValueError(f"missing required field: {field_name}")
        if data["pattern"] not in VALID_PATTERNS:
            raise ValueError(
                f"invalid pattern '{data['pattern']}'; must be one of {sorted(VALID_PATTERNS)}"
            )

    @staticmethod
    def migrate(data: Dict[str, Any]) -> Dict[str, Any]:
        """Migrate fossil data to the current schema version.

        Args:
            data: Parsed JSON dictionary (possibly from an older version).

        Returns:
            Migrated dictionary with all fields populated.
        """
        migrated = dict(data)
        version = migrated.get("schema_version", 0)
        if version < 1:
            migrated.setdefault("schema_version", 1)
            migrated.setdefault("preserved_components", [])
            migrated.setdefault("metadata", {})
            migrated.setdefault("reconstruction_hints", [])
            migrated.setdefault("fidelity", 0.0)
        migrated["schema_version"] = FossilVersioning.CURRENT_VERSION
        return migrated


class FossilReader:
    """Read, validate, compare, and reconstruct fossil files."""

    @staticmethod
    def read(path: str) -> Fossil:
        """Read and validate a fossil file.

        Args:
            path: Path to the fossil JSON file.

        Returns:
            A validated Fossil instance.

        Raises:
            FileNotFoundError: If the file does not exist.
            json.JSONDecodeError: If the file is not valid JSON.
            ValueError: If the fossil data fails validation.
        """
        file_path = Path(path)
        if not file_path.exists():
            raise FileNotFoundError(f"fossil file not found: {path}")
        data = json.loads(file_path.read_text(encoding="utf-8"))
        FossilVersioning.validate(data)
        return Fossil.from_dict(FossilVersioning.migrate(data))

    @staticmethod
    def reconstruct_skill(fossil: Fossil) -> AgentSkill:
        """Reconstruct an AgentSkill from a fossil record.

        The reconstruction strategy depends on the fossil pattern:
        - death_bloom: full component snapshot available
        - amber: soft/meta components preserved
        - exoskeleton: hard components only

        Args:
            fossil: The fossil to reconstruct from.

        Returns:
            A reconstructed AgentSkill with whatever components were preserved.
        """
        components: List[SkillComponent] = []
        if fossil.pattern == "death_bloom":
            source = fossil.metadata.get("all_components_snapshot", [])
            for item in source:
                components.append(
                    SkillComponent(
                        name=item["name"],
                        component_type=item.get(
                            "component_type", item.get("type", "hard")
                        ),
                        value=item.get("value", 0.5),
                        content=item.get("content", item.get("content_preview", "")),
                    )
                )
        elif fossil.pattern == "amber":
            for item in fossil.metadata.get("preserved_soft", []):
                components.append(
                    SkillComponent(
                        name=item["name"],
                        component_type=item.get(
                            "component_type", item.get("type", "soft")
                        ),
                        value=item.get("value", 0.5),
                        content=item.get("content", ""),
                    )
                )
        elif fossil.pattern == "exoskeleton":
            for item in fossil.metadata.get("hard_artifacts", []):
                components.append(
                    SkillComponent(
                        name=item["name"],
                        component_type=item.get(
                            "component_type", item.get("type", "hard")
                        ),
                        value=item.get("value", 0.5),
                        content=item.get("content", ""),
                    )
                )
        return AgentSkill(
            name=fossil.skill_name,
            components=components,
            fitness=fossil.metadata.get(
                "skill_fitness_at_death", fossil.metadata.get("fitness", 0.5)
            ),
            domain=fossil.metadata.get("domain", "general"),
            created=fossil.metadata.get("created", ""),
        )

    @staticmethod
    def compare(fossil_a: Fossil, fossil_b: Fossil) -> Dict[str, Any]:
        """Compare two fossils and return overlap analysis.

        Args:
            fossil_a: First fossil to compare.
            fossil_b: Second fossil to compare.

        Returns:
            Dictionary with overlap statistics, unique components, and fidelity delta.
        """
        a = set(fossil_a.preserved_components)
        b = set(fossil_b.preserved_components)
        return {
            "fossil_a": {
                "pattern": fossil_a.pattern,
                "fidelity": fossil_a.fidelity,
                "count": len(a),
            },
            "fossil_b": {
                "pattern": fossil_b.pattern,
                "fidelity": fossil_b.fidelity,
                "count": len(b),
            },
            "overlap": sorted(a & b),
            "overlap_count": len(a & b),
            "a_only": sorted(a - b),
            "b_only": sorted(b - a),
            "fidelity_delta": fossil_b.fidelity - fossil_a.fidelity,
        }
