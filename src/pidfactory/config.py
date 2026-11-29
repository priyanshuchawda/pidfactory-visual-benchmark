"""Typed configuration loading with safe YAML parsing."""

from __future__ import annotations

import json
import tomllib
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from pidfactory.domain.patterns import EXPANDED_PATTERNS, LEGACY_PATTERNS
from pidfactory.domain.rewrites import EXPANDED_OPERATORS, LEGACY_OPERATORS, OPERATORS
from pidfactory.domain.schema import PatternId, QuestionFamily

GENERATOR_VERSION = "0.1.0"
LEGACY_GRAMMAR_VERSION = "legacy_v1"
EXPANDED_GRAMMAR_VERSION = "expanded_v2"


class GeneratorConfig(BaseModel):
    """Validated generator inputs. No network or provider settings live here."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: str = "1.0"
    seed: int = Field(default=42, ge=0)
    count: int = Field(default=10, ge=1, le=1000)
    max_attempts: int = Field(default=200, ge=1, le=10_000)
    grammar_profile: Literal["legacy_v1", "expanded_v2"] = "legacy_v1"
    patterns: tuple[PatternId, ...] = LEGACY_PATTERNS
    families: tuple[QuestionFamily, ...] = tuple(QuestionFamily)
    image_width: int = Field(default=1600, ge=800, le=4096)
    image_height: int = Field(default=1000, ge=500, le=4096)
    svg_width: int = Field(default=1200, ge=600, le=4096)
    svg_height: int = Field(default=750, ge=400, le=4096)
    font_size: int = Field(default=14, ge=12, le=24)
    image_profile: Literal["benchmark_clean", "audit_preview"] = "benchmark_clean"
    debug_overlays: bool = False
    rewrite_steps_min: int = Field(default=1, ge=0, le=8)
    rewrite_steps_max: int = Field(default=3, ge=0, le=8)
    max_components: int = Field(default=16, ge=4, le=40)
    rewrite_operators: tuple[str, ...] = LEGACY_OPERATORS
    patterns_explicit: bool = Field(default=False, exclude=True, repr=False)
    operators_explicit: bool = Field(default=False, exclude=True, repr=False)
    balance_families: bool = False
    output_dir: str = ""

    @field_validator("rewrite_operators")
    @classmethod
    def _known_operators(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        if not value or len(set(value)) != len(value):
            raise ValueError("rewrite_operators must be a non-empty unique list")
        unknown = sorted(set(value) - set(OPERATORS))
        if unknown:
            raise ValueError(f"unknown rewrite operators: {unknown}")
        return value

    @field_validator("patterns", "families")
    @classmethod
    def _non_empty_unique(cls, value: tuple[Any, ...]) -> tuple[Any, ...]:
        if not value:
            raise ValueError("must contain at least one entry")
        if len(set(value)) != len(value):
            raise ValueError("must not contain duplicates")
        return value

    @model_validator(mode="after")
    def _profile_defaults_and_scope(self) -> GeneratorConfig:
        # Expand only fields the caller left at the legacy defaults. Explicit
        # pattern/operator lists remain authoritative for reproducible studies.
        if self.grammar_profile == EXPANDED_GRAMMAR_VERSION:
            if self.patterns == LEGACY_PATTERNS and not (
                self.patterns_explicit or "patterns" in self.model_fields_set
            ):
                object.__setattr__(self, "patterns", EXPANDED_PATTERNS)
            if self.rewrite_operators == LEGACY_OPERATORS and not (
                self.operators_explicit or "rewrite_operators" in self.model_fields_set
            ):
                object.__setattr__(self, "rewrite_operators", EXPANDED_OPERATORS)
        elif any(pattern not in LEGACY_PATTERNS for pattern in self.patterns):
            raise ValueError("expanded patterns require grammar_profile='expanded_v2'")
        elif any(operator not in LEGACY_OPERATORS for operator in self.rewrite_operators):
            raise ValueError("expanded rewrite operators require grammar_profile='expanded_v2'")
        return self

    @model_validator(mode="after")
    def _attempts_cover_count(self) -> GeneratorConfig:
        if self.max_attempts < self.count:
            raise ValueError("max_attempts must be greater than or equal to count")
        if self.rewrite_steps_max < self.rewrite_steps_min:
            raise ValueError("rewrite_steps_max must be greater than or equal to rewrite_steps_min")
        return self

    def snapshot(self) -> dict[str, object]:
        """Return a run-safe, canonicalizable configuration snapshot."""
        snapshot = self.model_dump(mode="json")
        snapshot.pop("patterns_explicit", None)
        snapshot.pop("operators_explicit", None)
        return snapshot


def _read_mapping(path: Path) -> dict[str, Any]:
    suffix = path.suffix.lower()
    try:
        if suffix == ".yaml" or suffix == ".yml":
            loaded = yaml.safe_load(path.read_text(encoding="utf-8"))
        elif suffix == ".json":
            loaded = json.loads(path.read_text(encoding="utf-8"))
        elif suffix == ".toml":
            with path.open("rb") as handle:
                loaded = tomllib.load(handle)
        else:
            raise ValueError(f"unsupported config extension: {suffix or '(none)'}")
    except (yaml.YAMLError, json.JSONDecodeError, tomllib.TOMLDecodeError) as exc:
        raise ValueError(f"invalid {suffix.lstrip('.') or 'config'} file: {exc}") from exc
    if loaded is None:
        return {}
    if not isinstance(loaded, dict):
        raise ValueError("config root must be a mapping")
    return loaded


def load_config(path: Path | None = None, **overrides: object) -> GeneratorConfig:
    """Load a config file safely and apply explicit CLI overrides.

    Unknown keys, unsafe YAML tags, and non-mapping roots are rejected.
    """
    raw: dict[str, Any] = _read_mapping(path) if path is not None else {}
    raw.update({key: value for key, value in overrides.items() if value is not None})
    raw["patterns_explicit"] = "patterns" in raw
    raw["operators_explicit"] = "rewrite_operators" in raw
    return GeneratorConfig.model_validate(raw)
