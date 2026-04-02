"""Data models for fossilization design patterns."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List

VALID_COMPONENT_TYPES = {"hard", "soft", "meta"}
VALID_PATTERNS = {"exoskeleton", "amber", "death_bloom"}


def utc_now() -> str:
    """Return the current UTC time as an ISO-8601 string."""
    return datetime.now(timezone.utc).isoformat()


@dataclass
class SkillComponent:
    """A single typed component within an agent skill.

    Args:
        name: Human-readable component identifier.
        component_type: One of 'hard', 'soft', or 'meta'.
        value: Importance weight in [0.0, 1.0].
        content: Optional text payload for the component.
    """

    name: str
    component_type: str
    value: float
    content: str = ""

    def __post_init__(self) -> None:
        if self.component_type not in VALID_COMPONENT_TYPES:
            raise ValueError(
                f"invalid component_type '{self.component_type}'; "
                f"must be one of {sorted(VALID_COMPONENT_TYPES)}"
            )
        if not 0.0 <= self.value <= 1.0:
            raise ValueError(f"value must be between 0.0 and 1.0, got {self.value}")

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SkillComponent":
        return cls(
            name=data["name"],
            component_type=data["component_type"],
            value=data["value"],
            content=data.get("content", ""),
        )


@dataclass
class AgentSkill:
    """An agent skill composed of typed, valued components.

    Args:
        name: Skill identifier.
        components: List of typed components.
        fitness: Overall fitness score in [0.0, 1.0].
        domain: Domain tag (e.g. 'coding', 'research').
        created: ISO-8601 creation timestamp (auto-filled if empty).
    """

    name: str
    components: List[SkillComponent] = field(default_factory=list)
    fitness: float = 0.5
    domain: str = "general"
    created: str = ""

    def __post_init__(self) -> None:
        if not self.created:
            self.created = utc_now()
        if not 0.0 <= self.fitness <= 1.0:
            raise ValueError(f"fitness must be between 0.0 and 1.0, got {self.fitness}")

    @property
    def total_value(self) -> float:
        """Sum of all component values."""
        return sum(c.value for c in self.components)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AgentSkill":
        components = [SkillComponent(**c) for c in data.get("components", [])]
        return cls(
            name=data["name"],
            components=components,
            fitness=data.get("fitness", 0.5),
            domain=data.get("domain", "general"),
            created=data.get("created", ""),
        )


@dataclass
class Fossil:
    """Serialized fossil record capturing skill state at a point in time.

    Args:
        schema_version: Fossil format version (currently 1).
        pattern: The preservation pattern used.
        skill_name: Name of the source skill.
        timestamp: ISO-8601 timestamp of fossil creation.
        preserved_components: Names of components preserved.
        metadata: Pattern-specific payload.
        reconstruction_hints: Human-readable reconstruction guidance.
        fidelity: Fraction of total value preserved [0.0, 1.0].
    """

    schema_version: int = 1
    pattern: str = ""
    skill_name: str = ""
    timestamp: str = ""
    preserved_components: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    reconstruction_hints: List[str] = field(default_factory=list)
    fidelity: float = 0.0

    def __post_init__(self) -> None:
        if self.pattern and self.pattern not in VALID_PATTERNS:
            raise ValueError(
                f"invalid pattern '{self.pattern}'; must be one of {sorted(VALID_PATTERNS)}"
            )

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Fossil":
        return cls(
            schema_version=data.get("schema_version", 1),
            pattern=data["pattern"],
            skill_name=data["skill_name"],
            timestamp=data["timestamp"],
            preserved_components=data.get("preserved_components", []),
            metadata=data.get("metadata", {}),
            reconstruction_hints=data.get("reconstruction_hints", []),
            fidelity=data.get("fidelity", 0.0),
        )

    def content_hash(self) -> str:
        """Deterministic SHA-256 hash of the fossil payload (first 16 hex chars)."""
        raw = json.dumps(self.to_dict(), sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]
