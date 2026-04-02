"""Full lifecycle demo: create skill, fossilize with all patterns, reconstruct."""
from __future__ import annotations

import json
from pathlib import Path

from fossilization_patterns import (
    AgentSkill,
    AmberPattern,
    CompositeFossilizer,
    DeathBloomPattern,
    ExoskeletonPattern,
    FossilReader,
    FossilWriter,
    SkillComponent,
)


def build_skill() -> AgentSkill:
    return AgentSkill(
        name="smart-code-review",
        domain="coding",
        fitness=0.82,
        components=[
            SkillComponent("review_logic", "hard", 0.8, "def review(code): ..."),
            SkillComponent("style_rules", "hard", 0.6, "max_line_length=120"),
            SkillComponent("context_patterns", "soft", 0.75, "learned: prefer early returns"),
            SkillComponent("review_rationale", "meta", 0.9, "why: flag unused imports"),
        ],
    )


def main() -> None:
    skill = build_skill()

    # Individual patterns
    exo = ExoskeletonPattern(skill).snapshot()
    amber = AmberPattern(skill, snapshot_interval=1).snapshot({"summary": "demo"})
    bloom = DeathBloomPattern(skill)
    bloom.set_task("review PR #42", "check security regressions")
    death = bloom.on_death("context_window_exhausted")

    out = Path("demo-output")
    out.mkdir(exist_ok=True)
    FossilWriter.write(exo, str(out / "exo.fossil"))
    FossilWriter.write(amber, str(out / "amber.fossil"))
    FossilWriter.write(death, str(out / "death.fossil"))

    # Reconstruct from death bloom
    restored = FossilReader.reconstruct_skill(FossilReader.read(str(out / "death.fossil")))
    print("Reconstructed skill:")
    print(json.dumps(restored.to_dict(), indent=2, sort_keys=True))

    # Composite lifecycle
    comp = CompositeFossilizer(skill, fossil_dir=str(out), enable_signal=False)
    print(f"\nState changed: {comp.state_changed().pattern}")
    print(f"Died: {comp.die('manual').pattern}")
    print(f"Total fossils collected: {len(comp.fossils)}")


if __name__ == "__main__":
    main()
