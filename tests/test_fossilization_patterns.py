"""Tests for fossilization-design-patterns.

Covers all patterns, I/O, config, CLI, edge cases, and error paths.
"""
from __future__ import annotations

import json
import signal
import textwrap
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from fossilization_patterns import (
    AgentSkill,
    AmberPattern,
    CompositeFossilizer,
    DeathBloomPattern,
    ExoskeletonPattern,
    Fossil,
    FossilReader,
    FossilVersioning,
    FossilWriter,
    SkillComponent,
)
from fossilization_patterns.cli import main as cli_main
from fossilization_patterns.config import (
    DEFAULT_CONFIG,
    validate_config,
    _deep_merge,
)


# ── Fixtures ──────────────────────────────────────────────────────────


def sample_skill() -> AgentSkill:
    return AgentSkill(
        name="smart-code-review",
        domain="coding",
        fitness=0.82,
        components=[
            SkillComponent("review_logic", "hard", 0.8, "def review(code): ..."),
            SkillComponent("style_rules", "hard", 0.6, "max_line_length=120"),
            SkillComponent(
                "context_patterns", "soft", 0.75, "learned: prefer early returns"
            ),
            SkillComponent(
                "review_rationale", "meta", 0.9, "why: flag unused imports"
            ),
        ],
    )


def minimal_skill() -> AgentSkill:
    return AgentSkill(name="minimal")


def write_skill_json(tmp_path: Path, skill: AgentSkill | None = None) -> Path:
    skill = skill or sample_skill()
    p = tmp_path / "skill.json"
    p.write_text(json.dumps(skill.to_dict()), encoding="utf-8")
    return p


# ── Models ────────────────────────────────────────────────────────────


class TestSkillComponent:
    def test_valid_component(self):
        c = SkillComponent("x", "hard", 0.5, "content")
        assert c.name == "x"
        assert c.component_type == "hard"

    def test_invalid_type_raises(self):
        with pytest.raises(ValueError, match="invalid component_type"):
            SkillComponent("x", "bad", 0.5)

    def test_value_out_of_range(self):
        with pytest.raises(ValueError, match="value must be between"):
            SkillComponent("x", "hard", 1.5)

    def test_negative_value(self):
        with pytest.raises(ValueError):
            SkillComponent("x", "hard", -0.1)

    def test_boundary_values(self):
        SkillComponent("lo", "hard", 0.0)
        SkillComponent("hi", "hard", 1.0)

    def test_to_from_dict(self):
        c = SkillComponent("x", "soft", 0.7, "data")
        d = c.to_dict()
        restored = SkillComponent.from_dict(d)
        assert restored.name == c.name
        assert restored.component_type == c.component_type
        assert restored.value == c.value


class TestAgentSkill:
    def test_auto_timestamp(self):
        s = AgentSkill(name="test")
        assert s.created
        assert "T" in s.created  # ISO format

    def test_total_value(self):
        s = sample_skill()
        assert s.total_value == pytest.approx(0.8 + 0.6 + 0.75 + 0.9)

    def test_empty_total_value(self):
        s = AgentSkill(name="empty")
        assert s.total_value == 0.0

    def test_fitness_out_of_range(self):
        with pytest.raises(ValueError, match="fitness"):
            AgentSkill(name="bad", fitness=2.0)

    def test_to_from_dict_roundtrip(self):
        s = sample_skill()
        d = s.to_dict()
        restored = AgentSkill.from_dict(d)
        assert restored.name == s.name
        assert len(restored.components) == len(s.components)
        assert restored.fitness == s.fitness


class TestFossil:
    def test_valid_patterns(self):
        for p in ("exoskeleton", "amber", "death_bloom"):
            f = Fossil(pattern=p, skill_name="x", timestamp="now")
            assert f.pattern == p

    def test_invalid_pattern(self):
        with pytest.raises(ValueError, match="invalid pattern"):
            Fossil(pattern="bad", skill_name="x", timestamp="now")

    def test_content_hash_deterministic(self):
        f = Fossil(pattern="amber", skill_name="x", timestamp="t")
        assert f.content_hash() == f.content_hash()
        assert len(f.content_hash()) == 16

    def test_to_from_dict(self):
        f = Fossil(
            pattern="death_bloom",
            skill_name="x",
            timestamp="t",
            preserved_components=["a", "b"],
            metadata={"key": "val"},
            fidelity=0.9,
        )
        d = f.to_dict()
        restored = Fossil.from_dict(d)
        assert restored.pattern == f.pattern
        assert restored.preserved_components == ["a", "b"]


# ── Patterns ──────────────────────────────────────────────────────────


class TestExoskeletonPattern:
    def test_basic_snapshot(self):
        fossil = ExoskeletonPattern(sample_skill()).snapshot()
        assert fossil.pattern == "exoskeleton"
        assert fossil.fidelity == pytest.approx(
            (0.8 + 0.6) / (0.8 + 0.6 + 0.75 + 0.9)
        )
        assert "review_logic" in fossil.preserved_components
        assert "review_rationale" not in fossil.preserved_components

    def test_empty_skill_gives_zero_fidelity(self):
        fossil = ExoskeletonPattern(minimal_skill()).snapshot()
        assert fossil.fidelity == 0.0
        assert fossil.preserved_components == []

    def test_failures_and_config_recorded(self):
        exo = ExoskeletonPattern(sample_skill())
        exo.record_failure("test failure")
        exo.set_config({"key": "value"})
        fossil = exo.snapshot()
        assert "test failure" in fossil.metadata["known_failures"]
        assert fossil.metadata["last_working_config"] == {"key": "value"}

    def test_empty_failure_raises(self):
        exo = ExoskeletonPattern(sample_skill())
        with pytest.raises(ValueError, match="must not be empty"):
            exo.record_failure("")

    def test_dependency_graph(self):
        fossil = ExoskeletonPattern(sample_skill()).snapshot()
        graph = fossil.metadata["dependency_graph"]
        assert "review_logic" in graph
        assert "review_logic" not in graph["review_logic"]

    def test_state_changes_increment(self):
        exo = ExoskeletonPattern(sample_skill())
        assert exo.state_changes == 0
        exo.snapshot()
        assert exo.state_changes == 1
        exo.snapshot()
        assert exo.state_changes == 2


class TestAmberPattern:
    def test_interval_respected(self):
        amber = AmberPattern(sample_skill(), snapshot_interval=3)
        assert amber.maybe_snapshot() is None  # tick 1
        assert amber.maybe_snapshot() is None  # tick 2
        fossil = amber.maybe_snapshot({"summary": "tick3"})
        assert fossil is not None
        assert fossil.pattern == "amber"

    def test_forced_snapshot(self):
        amber = AmberPattern(sample_skill(), snapshot_interval=100)
        fossil = amber.snapshot({"summary": "forced"})
        assert fossil.pattern == "amber"
        assert fossil.fidelity > 0

    def test_empty_skill_snapshot(self):
        fossil = AmberPattern(minimal_skill(), snapshot_interval=1).snapshot()
        assert fossil.preserved_components == []

    def test_heuristic_extraction(self):
        fossil = AmberPattern(sample_skill(), snapshot_interval=1).snapshot()
        heuristics = fossil.metadata["domain_heuristics"]
        assert len(heuristics) > 0
        assert any("context_patterns" in h["source"] for h in heuristics)

    def test_decision_log_history(self):
        amber = AmberPattern(sample_skill(), snapshot_interval=1)
        amber.snapshot({"summary": "first"})
        amber.snapshot({"summary": "second"})
        assert len(amber.history) == 2

    def test_invalid_interval(self):
        with pytest.raises(ValueError, match="snapshot_interval"):
            AmberPattern(sample_skill(), snapshot_interval=0)


class TestDeathBloomPattern:
    def test_basic_death(self):
        db = DeathBloomPattern(sample_skill())
        fossil = db.on_death("test")
        assert fossil.pattern == "death_bloom"
        assert fossil.fidelity == 1.0

    def test_task_continuity(self):
        db = DeathBloomPattern(sample_skill())
        db.set_task("Review PR #42", "security")
        fossil = db.on_death("SIGTERM")
        assert "Resume Review PR #42" in fossil.metadata["next_step_if_resurrected"]

    def test_empty_task_raises(self):
        db = DeathBloomPattern(sample_skill())
        with pytest.raises(ValueError, match="must not be empty"):
            db.set_task("")

    def test_no_task_continuity(self):
        db = DeathBloomPattern(sample_skill())
        fossil = db.on_death("unknown")
        assert fossil.metadata["next_step_if_resurrected"] == "No active task at death"

    def test_recipe_content(self):
        db = DeathBloomPattern(sample_skill())
        fossil = db.on_death("test")
        recipe = fossil.metadata["reconstruction_recipe"]
        assert any("CRITICAL: reconstruct meta" in r for r in recipe)
        assert any("relearn soft" in r for r in recipe)
        assert any("recover hard" in r for r in recipe)

    def test_most_valuable_lost(self):
        db = DeathBloomPattern(sample_skill())
        fossil = db.on_death("test")
        top = fossil.metadata["most_valuable_lost"]
        assert len(top) <= 3
        assert top[0]["name"] == "review_rationale"  # 0.9 is highest


class TestCompositeFossilizer:
    def test_full_lifecycle(self, tmp_path: Path):
        comp = CompositeFossilizer(
            sample_skill(), fossil_dir=str(tmp_path), enable_signal=False
        )
        comp.set_task("work", "intent")

        exo = comp.state_changed()
        assert exo.pattern == "exoskeleton"

        # tick until amber fires
        fossil = None
        for _ in range(5):
            fossil = comp.tick({"summary": "tick"})
            if fossil:
                break
        assert fossil is not None
        assert fossil.pattern == "amber"

        death = comp.die("manual")
        assert death.pattern == "death_bloom"
        assert len(comp.fossils) == 3

    def test_signal_handler_installed(self):
        with patch("fossilization_patterns.patterns.signal") as mock_sig:
            mock_sig.getsignal.return_value = signal.SIG_DFL
            mock_sig.SIG_DFL = signal.SIG_DFL
            mock_sig.SIG_IGN = signal.SIG_IGN
            CompositeFossilizer(sample_skill(), enable_signal=True)
            mock_sig.signal.assert_called_once()


# ── I/O ───────────────────────────────────────────────────────────────


class TestFossilWriter:
    def test_write_and_read(self, tmp_path: Path):
        fossil = DeathBloomPattern(sample_skill()).on_death("test")
        path = str(tmp_path / "skill.fossil")
        result = FossilWriter.write(fossil, path)
        assert Path(result).exists()

    def test_creates_parent_dirs(self, tmp_path: Path):
        fossil = DeathBloomPattern(sample_skill()).on_death("test")
        path = str(tmp_path / "deep" / "nested" / "skill.fossil")
        FossilWriter.write(fossil, path)
        assert Path(path).exists()

    def test_atomic_write(self, tmp_path: Path):
        fossil = DeathBloomPattern(sample_skill()).on_death("test")
        path = str(tmp_path / "atomic.fossil")
        FossilWriter.write(fossil, path)
        loaded = FossilReader.read(path)
        assert loaded.skill_name == fossil.skill_name


class TestFossilReader:
    def test_read_nonexistent_raises(self):
        with pytest.raises(FileNotFoundError):
            FossilReader.read("/nonexistent/path.fossil")

    def test_read_invalid_json(self, tmp_path: Path):
        p = tmp_path / "bad.fossil"
        p.write_text("not json", encoding="utf-8")
        with pytest.raises(json.JSONDecodeError):
            FossilReader.read(str(p))

    def test_read_missing_fields(self, tmp_path: Path):
        p = tmp_path / "incomplete.fossil"
        p.write_text('{"pattern": "amber"}', encoding="utf-8")
        with pytest.raises(ValueError, match="missing required field"):
            FossilReader.read(str(p))

    def test_reconstruct_death_bloom(self, tmp_path: Path):
        skill = sample_skill()
        db = DeathBloomPattern(skill)
        db.set_task("task", "intent")
        fossil = db.on_death("test")
        path = str(tmp_path / "db.fossil")
        FossilWriter.write(fossil, path)

        restored = FossilReader.reconstruct_skill(FossilReader.read(path))
        assert restored.name == skill.name
        assert len(restored.components) == len(skill.components)

    def test_reconstruct_amber(self):
        fossil = AmberPattern(sample_skill(), snapshot_interval=1).snapshot()
        restored = FossilReader.reconstruct_skill(fossil)
        assert len(restored.components) == 2  # soft + meta

    def test_reconstruct_exoskeleton(self):
        fossil = ExoskeletonPattern(sample_skill()).snapshot()
        restored = FossilReader.reconstruct_skill(fossil)
        assert len(restored.components) == 2  # hard components only

    def test_compare(self):
        a = DeathBloomPattern(sample_skill()).on_death("a")
        b = ExoskeletonPattern(sample_skill()).snapshot()
        result = FossilReader.compare(a, b)
        assert "overlap" in result
        assert "fidelity_delta" in result
        assert result["fidelity_delta"] <= 0


class TestFossilVersioning:
    def test_validate_good(self):
        data = {"pattern": "amber", "skill_name": "x", "timestamp": "now"}
        FossilVersioning.validate(data)  # no exception

    def test_validate_missing_field(self):
        with pytest.raises(ValueError, match="missing required field"):
            FossilVersioning.validate({"pattern": "amber"})

    def test_validate_invalid_pattern(self):
        with pytest.raises(ValueError, match="invalid pattern"):
            FossilVersioning.validate(
                {"pattern": "bad", "skill_name": "x", "timestamp": "t"}
            )

    def test_validate_non_dict(self):
        with pytest.raises(ValueError, match="must be a JSON object"):
            FossilVersioning.validate("not a dict")

    def test_migration_adds_defaults(self):
        old = {"pattern": "amber", "skill_name": "x", "timestamp": "now"}
        migrated = FossilVersioning.migrate(old)
        assert migrated["schema_version"] == 1
        assert "preserved_components" in migrated

    def test_migration_preserves_existing(self):
        data = {
            "schema_version": 1,
            "pattern": "amber",
            "skill_name": "x",
            "timestamp": "now",
            "preserved_components": ["a"],
        }
        migrated = FossilVersioning.migrate(data)
        assert migrated["preserved_components"] == ["a"]


# ── Config ────────────────────────────────────────────────────────────


class TestConfig:
    def test_default_config_valid(self):
        validate_config(DEFAULT_CONFIG)

    def test_invalid_interval(self):
        with pytest.raises(ValueError, match="snapshot_interval"):
            validate_config({"snapshot_interval": 0})

    def test_invalid_fossil_dir(self):
        with pytest.raises(ValueError, match="fossil_directory"):
            validate_config({"fossil_directory": ""})

    def test_invalid_pattern_default(self):
        with pytest.raises(ValueError, match="pattern_defaults"):
            validate_config(
                {"pattern_defaults": {"primary": "invalid"}}
            )

    def test_invalid_log_level(self):
        with pytest.raises(ValueError, match="logging.level"):
            validate_config({"logging": {"level": "VERBOSE"}})

    def test_deep_merge(self):
        base = {"a": 1, "nested": {"b": 2, "c": 3}}
        override = {"nested": {"b": 99, "d": 4}}
        result = _deep_merge(base, override)
        assert result["a"] == 1
        assert result["nested"]["b"] == 99
        assert result["nested"]["c"] == 3
        assert result["nested"]["d"] == 4

    def test_load_config_defaults(self):
        from fossilization_patterns.config import load_config

        config = load_config(None)
        assert config["snapshot_interval"] == 5

    def test_load_config_missing_file(self):
        from fossilization_patterns.config import load_config

        with pytest.raises(FileNotFoundError):
            load_config("/nonexistent/config.yaml")


# ── CLI ───────────────────────────────────────────────────────────────


class TestCLI:
    def test_fossilize_death_bloom(self, tmp_path: Path):
        skill_path = write_skill_json(tmp_path)
        output = str(tmp_path / "out.fossil")
        assert cli_main(["fossilize", str(skill_path), "--pattern", "death_bloom", "--output", output]) == 0
        assert Path(output).exists()

    def test_fossilize_exoskeleton(self, tmp_path: Path):
        skill_path = write_skill_json(tmp_path)
        output = str(tmp_path / "exo.fossil")
        assert cli_main(["fossilize", str(skill_path), "--pattern", "exoskeleton", "--output", output]) == 0

    def test_fossilize_amber(self, tmp_path: Path):
        skill_path = write_skill_json(tmp_path)
        output = str(tmp_path / "amber.fossil")
        assert cli_main(["fossilize", str(skill_path), "--pattern", "amber", "--output", output]) == 0

    def test_fossilize_composite(self, tmp_path: Path):
        skill_path = write_skill_json(tmp_path)
        output = str(tmp_path / "comp.fossil")
        assert cli_main(["fossilize", str(skill_path), "--pattern", "composite", "--output", output]) == 0

    def test_reconstruct(self, tmp_path: Path):
        skill_path = write_skill_json(tmp_path)
        fossil_path = str(tmp_path / "test.fossil")
        cli_main(["fossilize", str(skill_path), "--pattern", "death_bloom", "--output", fossil_path])
        out_json = str(tmp_path / "restored.json")
        assert cli_main(["reconstruct", fossil_path, "--output", out_json]) == 0
        restored = json.loads(Path(out_json).read_text())
        assert restored["name"] == "smart-code-review"

    def test_compare(self, tmp_path: Path):
        skill_path = write_skill_json(tmp_path)
        left = str(tmp_path / "left.fossil")
        right = str(tmp_path / "right.fossil")
        cli_main(["fossilize", str(skill_path), "--pattern", "death_bloom", "--output", left])
        cli_main(["fossilize", str(skill_path), "--pattern", "exoskeleton", "--output", right])
        assert cli_main(["compare", left, right]) == 0

    def test_validate_good(self, tmp_path: Path):
        skill_path = write_skill_json(tmp_path)
        fossil_path = str(tmp_path / "good.fossil")
        cli_main(["fossilize", str(skill_path), "--pattern", "amber", "--output", fossil_path])
        assert cli_main(["validate", fossil_path]) == 0

    def test_validate_bad_file(self, tmp_path: Path):
        bad = tmp_path / "bad.fossil"
        bad.write_text('{"pattern": "invalid", "skill_name": "x", "timestamp": "t"}', encoding="utf-8")
        assert cli_main(["validate", str(bad)]) == 1

    def test_validate_missing_file(self, tmp_path: Path):
        assert cli_main(["validate", str(tmp_path / "missing.fossil")]) == 1

    def test_lifecycle(self, tmp_path: Path):
        skill_path = write_skill_json(tmp_path)
        out_dir = str(tmp_path / "lifecycle_out")
        assert cli_main(["lifecycle", str(skill_path), "--output-dir", out_dir]) == 0
        assert (Path(out_dir) / "exoskeleton.fossil").exists()
        assert (Path(out_dir) / "amber.fossil").exists()
        assert (Path(out_dir) / "death_bloom.fossil").exists()

    def test_missing_skill_file(self, tmp_path: Path):
        with pytest.raises(SystemExit):
            cli_main(
                [
                    "fossilize",
                    str(tmp_path / "missing.json"),
                    "--pattern",
                    "death_bloom",
                    "--output",
                    str(tmp_path / "out.fossil"),
                ]
            )

    def test_version(self):
        with pytest.raises(SystemExit) as exc:
            cli_main(["--version"])
        assert exc.value.code == 0
