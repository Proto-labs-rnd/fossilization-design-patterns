"""Preservation patterns: Exoskeleton, Amber, Death Bloom, and CompositeFossilizer."""

from __future__ import annotations

import logging
import signal
from dataclasses import asdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

from fossilization_patterns.models import (
    AgentSkill,
    Fossil,
    SkillComponent,
    utc_now,
)

logger = logging.getLogger(__name__)


class ExoskeletonPattern:
    """Hard-component manifest plus references to softer layers.

    Best for: skills that primarily consist of code, configs, or other
    durable artifacts. Preserves the skeleton; references the flesh.
    """

    def __init__(self, skill: AgentSkill) -> None:
        self.skill = skill
        self.failures: List[str] = []
        self.config: Dict[str, Any] = {}
        self.state_changes = 0

    def record_failure(self, description: str) -> None:
        """Record a known failure for inclusion in the fossil metadata."""
        if not description.strip():
            raise ValueError("failure description must not be empty")
        self.failures.append(description)

    def set_config(self, config: Dict[str, Any]) -> None:
        """Store the last known working configuration."""
        self.config = dict(config)

    def snapshot(self) -> Fossil:
        """Create an exoskeleton fossil of the current skill state."""
        hard = [c for c in self.skill.components if c.component_type == "hard"]
        soft_refs = [
            {"name": c.name, "type": c.component_type, "value": c.value}
            for c in self.skill.components
            if c.component_type in {"soft", "meta"}
        ]
        manifest = {
            "skill_name": self.skill.name,
            "domain": self.skill.domain,
            "fitness": self.skill.fitness,
            "hard_artifacts": [asdict(c) for c in hard],
            "soft_references": soft_refs,
            "dependency_graph": self._infer_dependency_graph(),
            "known_failures": list(self.failures),
            "last_working_config": dict(self.config),
        }
        total = self.skill.total_value or 1.0
        self.state_changes += 1
        fossil = Fossil(
            pattern="exoskeleton",
            skill_name=self.skill.name,
            timestamp=utc_now(),
            preserved_components=[c.name for c in hard],
            metadata=manifest,
            reconstruction_hints=[
                f"revisit soft/meta component {item['name']}" for item in soft_refs
            ],
            fidelity=sum(c.value for c in hard) / total,
        )
        logger.debug("Exoskeleton snapshot created for %s", self.skill.name)
        return fossil

    def _infer_dependency_graph(self) -> Dict[str, List[str]]:
        """Build a simple all-to-all dependency graph from component names."""
        names = [c.name for c in self.skill.components]
        return {name: [other for other in names if other != name] for name in names}


class AmberPattern:
    """Periodic snapshot of soft/meta state, context, and decisions.

    Best for: skills with valuable learned patterns, heuristics, or
    reasoning chains that would be lost between agent sessions.
    """

    def __init__(self, skill: AgentSkill, snapshot_interval: int = 5) -> None:
        if snapshot_interval < 1:
            raise ValueError("snapshot_interval must be >= 1")
        self.skill = skill
        self.interval = max(1, snapshot_interval)
        self.tick_count = 0
        self.history: List[Dict[str, Any]] = []

    def maybe_snapshot(
        self, context: Optional[Dict[str, Any]] = None
    ) -> Optional[Fossil]:
        """Take a snapshot if the tick interval has elapsed.

        Args:
            context: Optional context dict describing the current state.

        Returns:
            A Fossil if the interval elapsed, None otherwise.
        """
        self.tick_count += 1
        if self.tick_count % self.interval != 0:
            return None
        return self.snapshot(context)

    def snapshot(self, context: Optional[Dict[str, Any]] = None) -> Fossil:
        """Force a snapshot regardless of tick interval.

        Args:
            context: Optional context dict describing the current state.

        Returns:
            An amber Fossil with soft/meta component data.
        """
        context = context or {}
        soft_meta = [
            c
            for c in self.skill.components
            if c.component_type in {"soft", "meta"}
        ]
        metadata = {
            "skill_name": self.skill.name,
            "context_at_snapshot": context,
            "decision_log": self.history[-5:],
            "domain_heuristics": self._extract_heuristics(soft_meta),
            "preserved_soft": [asdict(c) for c in soft_meta],
        }
        self.history.append(
            {
                "tick": self.tick_count,
                "timestamp": utc_now(),
                "summary": context.get("summary", "routine snapshot"),
            }
        )
        total = self.skill.total_value or 1.0
        fossil = Fossil(
            pattern="amber",
            skill_name=self.skill.name,
            timestamp=utc_now(),
            preserved_components=[c.name for c in soft_meta],
            metadata=metadata,
            reconstruction_hints=[
                f"restore {c.component_type} component {c.name}: {c.content[:80]}"
                for c in soft_meta
            ],
            fidelity=sum(c.value for c in soft_meta) / total,
        )
        logger.debug("Amber snapshot created for %s", self.skill.name)
        return fossil

    def _extract_heuristics(
        self, components: Sequence[SkillComponent]
    ) -> List[Dict[str, str]]:
        """Extract domain heuristics from components with known markers."""
        markers = ("learned:", "pattern:", "why:")
        heuristics: List[Dict[str, str]] = []
        for c in components:
            content = c.content.lower()
            if any(token in content for token in markers):
                heuristics.append({"source": c.name, "hint": c.content[:120]})
        return heuristics


class DeathBloomPattern:
    """Terminal complete fossil with reconstruction recipe and task continuity.

    Best for: capturing the full state at the moment of agent death,
    including what the agent was doing and how to resume.
    """

    def __init__(self, skill: AgentSkill) -> None:
        self.skill = skill
        self.current_task: Optional[Dict[str, Any]] = None

    def set_task(self, task: str, intent: str = "") -> None:
        """Set the current active task for task-continuity capture.

        Args:
            task: Description of the current task.
            intent: Why the task was started (optional).

        Raises:
            ValueError: If task description is empty.
        """
        if not task.strip():
            raise ValueError("task description must not be empty")
        self.current_task = {"task": task, "intent": intent, "started": utc_now()}

    def on_death(self, cause: str = "unknown") -> Fossil:
        """Generate a death bloom fossil.

        Args:
            cause: Why the agent died (e.g. 'SIGTERM', 'OOM', 'context_window_exhausted').

        Returns:
            A death_bloom Fossil with complete state and reconstruction recipe.
        """
        recipe = self._build_recipe()
        components_snapshot = [asdict(c) for c in self.skill.components]
        metadata = {
            "cause_of_death": cause,
            "current_task": self.current_task,
            "skill_fitness_at_death": self.skill.fitness,
            "all_components_snapshot": components_snapshot,
            "most_valuable_lost": sorted(
                (
                    {
                        "name": c.name,
                        "type": c.component_type,
                        "value": c.value,
                    }
                    for c in self.skill.components
                ),
                key=lambda item: item["value"],
                reverse=True,
            )[:3],
            "reconstruction_recipe": recipe,
            "next_step_if_resurrected": self._next_step(),
            "death_timestamp": utc_now(),
        }
        logger.info(
            "Death Bloom generated for %s (cause: %s)", self.skill.name, cause
        )
        return Fossil(
            pattern="death_bloom",
            skill_name=self.skill.name,
            timestamp=metadata["death_timestamp"],
            preserved_components=[c.name for c in self.skill.components],
            metadata=metadata,
            reconstruction_hints=recipe,
            fidelity=1.0,
        )

    def _build_recipe(self) -> List[str]:
        """Build a reconstruction recipe from component types."""
        recipe: List[str] = []
        for c in self.skill.components:
            if c.component_type == "meta":
                recipe.append(
                    f"CRITICAL: reconstruct meta {c.name} from upstream traces"
                )
            elif c.component_type == "soft":
                recipe.append(
                    f"relearn soft component {c.name} from examples: {c.content[:60]}"
                )
            else:
                recipe.append(
                    f"recover hard artifact {c.name} from repo/config/state"
                )
        return recipe

    def _next_step(self) -> str:
        """Determine what to do if the agent is resurrected."""
        if not self.current_task:
            return "No active task at death"
        return (
            f"Resume {self.current_task['task']} with intent: "
            f"{self.current_task.get('intent', '')}"
        )


class CompositeFossilizer:
    """Convenience orchestrator that manages all three patterns together.

    Provides a simple tick/state_changed/die lifecycle and optionally
    installs a SIGTERM handler to auto-write a Death Bloom on termination.
    """

    def __init__(
        self,
        skill: AgentSkill,
        snapshot_interval: int = 5,
        fossil_dir: str = ".fossils",
        enable_signal: bool = True,
    ) -> None:
        self.skill = skill
        self.exoskeleton = ExoskeletonPattern(skill)
        self.amber = AmberPattern(skill, snapshot_interval=snapshot_interval)
        self.death_bloom = DeathBloomPattern(skill)
        self.fossil_dir = Path(fossil_dir)
        self.fossils: List[Fossil] = []
        self._signal_enabled = enable_signal
        self._original_sigterm = None
        if enable_signal:
            self._install_signal_handler()

    def _install_signal_handler(self) -> None:
        """Install a SIGTERM handler that writes a Death Bloom before exiting."""
        self._original_sigterm = signal.getsignal(signal.SIGTERM)

        def _handler(signum: int, frame: Any) -> None:
            logger.warning(
                "SIGTERM received for %s; writing Death Bloom", self.skill.name
            )
            fossil = self.die("SIGTERM")
            from fossilization_patterns.io import FossilWriter

            FossilWriter.write(
                fossil, str(self.fossil_dir / f"{self.skill.name}.fossil")
            )
            original = self._original_sigterm
            if callable(original) and original not in {
                signal.SIG_DFL,
                signal.SIG_IGN,
            }:
                original(signum, frame)

        signal.signal(signal.SIGTERM, _handler)

    def tick(self, context: Optional[Dict[str, Any]] = None) -> Optional[Fossil]:
        """Call once per agent tick; returns Amber fossil on interval, else None."""
        fossil = self.amber.maybe_snapshot(context)
        if fossil:
            self.fossils.append(fossil)
        return fossil

    def state_changed(self) -> Fossil:
        """Call when significant state change occurs; returns Exoskeleton fossil."""
        fossil = self.exoskeleton.snapshot()
        self.fossils.append(fossil)
        return fossil

    def die(self, cause: str = "manual") -> Fossil:
        """Call on agent death; returns Death Bloom fossil."""
        fossil = self.death_bloom.on_death(cause)
        self.fossils.append(fossil)
        return fossil

    def set_task(self, task: str, intent: str = "") -> None:
        """Set the current task for death-bloom task continuity."""
        self.death_bloom.set_task(task, intent)
