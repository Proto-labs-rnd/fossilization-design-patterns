# Fossilization Design Patterns

A zero-dependency Python library for preserving agent skill state when agents die.

## What

Three complementary preservation strategies for agent skills:

| Pattern | Preserves | Best For | Fidelity |
|---------|-----------|----------|----------|
| **Exoskeleton** | Hard components (code, config) + references to soft/meta | Structural skills with durable artifacts | Partial |
| **Amber** | Periodic snapshots of soft/meta knowledge | Learned patterns, heuristics, reasoning chains | Medium |
| **Death Bloom** | Complete state + reconstruction recipe + task continuity | Terminal capture before agent shutdown | Full (1.0) |

## Why

When agents die, valuable state evaporates:
- Hard artifacts survive *sometimes*
- Soft knowledge and meta reasoning usually vanish
- Task continuity is rarely preserved

These patterns make preservation **intentional** instead of accidental — inspired by real paleontological preservation modes.

## Install

```bash
pip install -e .
# or with YAML config support:
pip install -e ".[yaml]"
```

Requires Python 3.10+. No runtime dependencies.

## Quick Start

### Programmatic

```python
from fossilization_patterns import (
    AgentSkill, SkillComponent,
    ExoskeletonPattern, AmberPattern, DeathBloomPattern,
    CompositeFossilizer, FossilReader, FossilWriter,
)

skill = AgentSkill(
    name="code-review",
    domain="coding",
    fitness=0.82,
    components=[
        SkillComponent("review_logic", "hard", 0.8, "def review(code): ..."),
        SkillComponent("learned_patterns", "soft", 0.75, "learned: prefer early returns"),
        SkillComponent("review_philosophy", "meta", 0.9, "why: flag unused imports"),
    ],
)

# Simple: just capture state
fossil = ExoskeletonPattern(skill).snapshot()
FossilWriter.write(fossil, "review.fossil")

# Full lifecycle: tick-based with auto-snapshot
comp = CompositeFossilizer(skill, snapshot_interval=5, enable_signal=True)
comp.set_task("Review PR #42", "security")
comp.tick({"summary": "analyzing changes"})    # amber on interval
comp.state_changed()                            # exoskeleton on change
comp.die("shutdown")                            # death bloom on exit

# Reconstruct
loaded = FossilReader.read("review.fossil")
restored = FossilReader.reconstruct_skill(loaded)
print(restored.to_dict())
```

### CLI

```bash
# Create a fossil
fossilize fossilize skill.json --pattern death_bloom --output skill.fossil

# Reconstruct a skill from fossil
fossilize reconstruct skill.fossil --output restored.json

# Compare two fossils
fossilize compare exoskeleton.fossil death_bloom.fossil

# Validate a fossil file
fossilize validate skill.fossil

# Full lifecycle demo (all three patterns)
fossilize lifecycle skill.json --output-dir ./fossils
```

## Architecture

```
src/fossilization_patterns/
├── __init__.py      # Public API re-exports
├── models.py        # Data models: AgentSkill, SkillComponent, Fossil
├── patterns.py      # Exoskeleton, Amber, DeathBloom, CompositeFossilizer
├── io.py            # FossilWriter (atomic), FossilReader, FossilVersioning
├── config.py        # YAML config loading, validation, defaults
└── cli.py           # Command-line interface
```

### Pattern Details

**Exoskeleton** — Like an arthropod exoskeleton: the hard structural parts remain intact while the soft interior is lost. Captures hard components (code, config) and creates references to soft/meta components for later reconstruction.

**Amber** — Like insects preserved in amber: periodic snapshots trap soft knowledge in time. Preserves learned patterns, heuristics, and context at regular intervals. The `tick()` method checks if a snapshot is due.

**Death Bloom** — Like a plant's terminal flower: one final, complete capture before death. Preserves everything — all components, current task, reconstruction recipe, and what to do next if resurrected. Installs a SIGTERM handler for automatic capture.

### Fossil Format

Fossils are JSON files with a stable schema:

```json
{
  "schema_version": 1,
  "pattern": "death_bloom",
  "skill_name": "code-review",
  "timestamp": "2026-04-02T15:00:00+00:00",
  "preserved_components": ["review_logic", "learned_patterns"],
  "metadata": { ... },
  "reconstruction_hints": ["CRITICAL: reconstruct meta review_philosophy..."],
  "fidelity": 1.0
}
```

## Configuration

Create `config.yaml` (optional):

```yaml
snapshot_interval: 5
fossil_directory: .fossils
pattern_defaults:
  primary: death_bloom
  periodic: amber
  state_change: exoskeleton
logging:
  level: INFO
  format: "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
```

Use with CLI: `fossilize --config config.yaml fossilize skill.json ...`

## Development

```bash
pip install -e ".[dev]"
pytest
```

## License

MIT
