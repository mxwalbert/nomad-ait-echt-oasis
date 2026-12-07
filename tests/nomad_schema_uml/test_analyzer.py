from __future__ import annotations

import sys
import types

import pytest
from nomad.datamodel.data import ArchiveSection
from nomad.metainfo import (
    MSection,
    Quantity,
    QuantityReference,
    Reference,
    SectionProxy,
    SubSection,
)

from nomad_schema_uml.analyzer import AnalyzerConfig, analyze_targets, resolve_targets
from nomad_schema_uml.models import RelationKind


def _make_synthetic_modules(monkeypatch: pytest.MonkeyPatch) -> tuple[str, str]:
    """Create two temporary Python modules with NOMAD MSection classes."""
    base_mod_name = '_test_nomad_uml_base'
    ext_mod_name = '_test_nomad_uml_ext'

    base_mod = types.ModuleType(base_mod_name)
    ext_mod = types.ModuleType(ext_mod_name)

    class BaseItem(ArchiveSection):
        name = Quantity(type=str)

    BaseItem.__module__ = base_mod_name
    BaseItem.m_def.m_parent = None
    base_mod.BaseItem = BaseItem

    class TargetRef(MSection):
        title = Quantity(type=str)

    TargetRef.__module__ = ext_mod_name
    ext_mod.TargetRef = TargetRef

    class StepDetail(MSection):
        duration = Quantity(type=float, unit='s')

    StepDetail.__module__ = base_mod_name
    base_mod.StepDetail = StepDetail

    class ChildItem(BaseItem):
        detail = SubSection(sub_section=StepDetail.m_def, repeats=True)
        target = Quantity(type=Reference(SectionProxy(TargetRef.m_def.qualified_name())))
        target_title = Quantity(type=QuantityReference(TargetRef.title))

    ChildItem.__module__ = base_mod_name
    base_mod.ChildItem = ChildItem

    class SubChildItem(ChildItem):
        extra = Quantity(type=int)

    SubChildItem.__module__ = base_mod_name
    base_mod.SubChildItem = SubChildItem

    monkeypatch.setitem(sys.modules, base_mod_name, base_mod)
    monkeypatch.setitem(sys.modules, ext_mod_name, ext_mod)
    return base_mod_name, ext_mod_name


def test_resolve_targets_formats(monkeypatch: pytest.MonkeyPatch):
    base_mod, _ = _make_synthetic_modules(monkeypatch)

    secs_colon, _ = resolve_targets([f'{base_mod}:ChildItem'])
    assert [s.name for s in secs_colon] == ['ChildItem']

    secs_dot, _ = resolve_targets([f'{base_mod}.ChildItem'])
    assert [s.name for s in secs_dot] == ['ChildItem']

    secs_mod, _ = resolve_targets([base_mod])
    assert {'BaseItem', 'StepDetail', 'ChildItem', 'SubChildItem'} <= {
        s.name for s in secs_mod
    }


def test_resolve_targets_invalid():
    with pytest.raises(ValueError):
        resolve_targets(['nonexistent_pkg_xyz.missing'])
    with pytest.raises(ValueError):
        resolve_targets([])


def test_analyze_depth_and_relations(monkeypatch: pytest.MonkeyPatch):
    base_mod, _ = _make_synthetic_modules(monkeypatch)

    # depth=0 includes only root
    g0 = analyze_targets(
        [f'{base_mod}:ChildItem'], AnalyzerConfig(max_depth=0)
    )
    assert list(g0.nodes.keys()) == [
        next(k for k in g0.nodes if k.endswith('ChildItem'))
    ]
    assert g0.edges == []

    # depth=1 includes immediate inheritance, subsection, and references
    g1 = analyze_targets(
        [f'{base_mod}:ChildItem'], AnalyzerConfig(max_depth=1)
    )
    names = {n.name for n in g1.nodes.values()}
    assert names == {'ChildItem', 'BaseItem', 'StepDetail', 'TargetRef'}

    kinds = {(e.kind, e.label) for e in g1.edges}
    assert (RelationKind.INHERITS, None) in kinds
    assert (RelationKind.SUB_SECTION, 'detail [0..*]') in kinds
    assert (RelationKind.REFERENCE, 'target') in kinds
    assert (RelationKind.REFERENCE, 'target_title') in kinds


def test_analyze_no_external_and_builtins(monkeypatch: pytest.MonkeyPatch):
    base_mod, _ = _make_synthetic_modules(monkeypatch)

    g_no_ext = analyze_targets(
        [f'{base_mod}:ChildItem'],
        AnalyzerConfig(include_external=False),
    )
    names = {n.name for n in g_no_ext.nodes.values()}
    assert 'TargetRef' not in names
    assert {'ChildItem', 'BaseItem', 'StepDetail'} <= names

    g_no_builtins = analyze_targets(
        [f'{base_mod}:BaseItem'],
        AnalyzerConfig(include_builtins=False),
    )
    assert not any(n.name == 'ArchiveSection' for n in g_no_builtins.nodes.values())

    g_builtins = analyze_targets(
        [f'{base_mod}:BaseItem'],
        AnalyzerConfig(include_builtins=True),
    )
    assert any(n.name == 'ArchiveSection' for n in g_builtins.nodes.values())


def test_analyze_subclasses_and_exclude_package(monkeypatch: pytest.MonkeyPatch):
    base_mod, ext_mod = _make_synthetic_modules(monkeypatch)

    g_sub = analyze_targets(
        [f'{base_mod}:ChildItem'],
        AnalyzerConfig(include_subclasses=True, exclude_packages=(ext_mod,)),
    )
    names = {n.name for n in g_sub.nodes.values()}
    assert 'SubChildItem' in names
    assert 'TargetRef' not in names


def test_analyze_real_sputter_deposition_package():
    graph = analyze_targets(
        ['nomad_ait_echt_oasis.schema_packages.sputter_deposition.v0'],
        AnalyzerConfig(max_depth=1),
    )
    assert len(graph.roots) == 27
    assert len(graph.nodes) >= 27
    assert len(graph.edges) > 0
