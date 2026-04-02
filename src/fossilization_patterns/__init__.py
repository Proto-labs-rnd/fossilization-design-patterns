"""Fossilization Design Patterns — preserve agent skill state when agents die.

Three complementary patterns:
- Exoskeleton: structural manifest of hard components + references to soft/meta
- Amber: periodic snapshots of soft/meta state with context and decision history
- Death Bloom: terminal complete snapshot with reconstruction recipe and task continuity
"""

from fossilization_patterns.models import AgentSkill, Fossil, SkillComponent
from fossilization_patterns.patterns import (
    AmberPattern,
    CompositeFossilizer,
    DeathBloomPattern,
    ExoskeletonPattern,
)
from fossilization_patterns.io import FossilReader, FossilWriter, FossilVersioning

__version__ = "0.2.0"
__all__ = [
    "AgentSkill",
    "AmberPattern",
    "CompositeFossilizer",
    "DeathBloomPattern",
    "ExoskeletonPattern",
    "Fossil",
    "FossilReader",
    "FossilVersioning",
    "FossilWriter",
    "SkillComponent",
]
