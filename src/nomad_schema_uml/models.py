"""Data models for NOMAD schema dependency graphs."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class RelationKind(str, Enum):
    """Kind of relationship between two NOMAD sections."""

    INHERITS = 'inherits'
    SUB_SECTION = 'sub_section'
    REFERENCE = 'reference'


@dataclass
class QuantityInfo:
    """Extracted metadata for a NOMAD Quantity."""

    name: str
    type_name: str
    shape: list[str] = field(default_factory=list)
    unit: str | None = None
    inherited: bool = False
    is_reference: bool = False
    description: str | None = None


@dataclass
class SubSectionInfo:
    """Extracted metadata for a NOMAD SubSection."""

    name: str
    target_qualified_name: str
    target_name: str
    repeats: bool = False
    inherited: bool = False
    description: str | None = None


@dataclass
class SectionNode:
    """Represents a NOMAD Section (MSection subclass) in the dependency graph."""

    qualified_name: str
    name: str
    module: str
    description: str | None = None
    is_root: bool = False
    depth: int = 0
    base_sections: list[str] = field(default_factory=list)
    quantities: list[QuantityInfo] = field(default_factory=list)
    sub_sections: list[SubSectionInfo] = field(default_factory=list)


@dataclass(frozen=True)
class DependencyEdge:
    """Directed relationship edge between two sections in the schema graph."""

    source: str
    target: str
    kind: RelationKind
    label: str | None = None
    repeats: bool = False


@dataclass
class SchemaGraph:
    """Complete extracted NOMAD metainfo dependency graph."""

    nodes: dict[str, SectionNode] = field(default_factory=dict)
    edges: list[DependencyEdge] = field(default_factory=list)
    roots: list[str] = field(default_factory=list)
