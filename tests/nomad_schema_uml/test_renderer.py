from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from nomad_schema_uml.models import (
    DependencyEdge,
    QuantityInfo,
    RelationKind,
    SchemaGraph,
    SectionNode,
    SubSectionInfo,
)
from nomad_schema_uml.renderer import RenderConfig, render_diagram


def _sample_graph() -> SchemaGraph:
    q_parent = 'pkg_a.v0.BaseProcess'
    q_child = 'pkg_a.v0.SputterProcess'
    q_sub = 'pkg_b.v0.ChamberPressure'
    q_ref = 'pkg_b.v0.Sample'

    nodes = {
        q_parent: SectionNode(
            qualified_name=q_parent,
            name='BaseProcess',
            module='pkg_a.v0',
            is_root=False,
            depth=1,
            quantities=[QuantityInfo(name='name', type_name='str')],
        ),
        q_child: SectionNode(
            qualified_name=q_child,
            name='SputterProcess',
            module='pkg_a.v0',
            description='Main sputter deposition process.',
            is_root=True,
            depth=0,
            base_sections=[q_parent],
            quantities=[
                QuantityInfo(name='power', type_name='float64', unit='watt'),
                QuantityInfo(name='duration', type_name='float64', unit='second'),
                QuantityInfo(
                    name='sample',
                    type_name='Ref[Sample]',
                    is_reference=True,
                ),
            ],
            sub_sections=[
                SubSectionInfo(
                    name='pressure',
                    target_qualified_name=q_sub,
                    target_name='ChamberPressure',
                    repeats=True,
                )
            ],
        ),
        q_sub: SectionNode(
            qualified_name=q_sub,
            name='ChamberPressure',
            module='pkg_b.v0',
            depth=1,
            quantities=[QuantityInfo(name='value', type_name='float64', shape=['*'])],
        ),
        q_ref: SectionNode(
            qualified_name=q_ref,
            name='Sample',
            module='pkg_b.v0',
            depth=1,
        ),
    }
    edges = [
        DependencyEdge(source=q_child, target=q_parent, kind=RelationKind.INHERITS),
        DependencyEdge(
            source=q_child,
            target=q_sub,
            kind=RelationKind.SUB_SECTION,
            label='pressure [0..*]',
            repeats=True,
        ),
        DependencyEdge(
            source=q_child,
            target=q_ref,
            kind=RelationKind.REFERENCE,
            label='sample',
        ),
    ]
    return SchemaGraph(nodes=nodes, edges=edges, roots=[q_child])


def test_render_mermaid():
    graph = _sample_graph()
    out = render_diagram(graph, None, RenderConfig(output_format='mmd'))
    assert 'classDiagram' in out
    assert 'class SputterProcess {' in out
    assert 'power: float64 [watt]' in out
    assert 'SputterProcess --|> BaseProcess' in out
    assert 'ChamberPressure --* SputterProcess : pressure [0..*]' in out
    assert 'SputterProcess --> Sample : sample' in out


def test_render_plantuml():
    graph = _sample_graph()
    out = render_diagram(graph, None, RenderConfig(output_format='puml', layout='LR'))
    assert '@startuml' in out
    assert 'left to right direction' in out
    assert 'SputterProcess --|> BaseProcess' in out
    assert '@enduml' in out

    with pytest.raises(ValueError):
        render_diagram(graph, None, RenderConfig(output_format='puml', layout='RL'))


def test_render_dot_and_max_attrs():
    graph = _sample_graph()
    out = render_diagram(
        graph,
        None,
        RenderConfig(output_format='dot', max_attributes=1),
    )
    assert 'digraph "NOMAD Schema UML"' in out
    assert '... (+2 more)' in out


def test_render_interactive_html_and_simple_html(tmp_path: Path):
    graph = _sample_graph()
    html_path = tmp_path / 'diagram.html'
    out = render_diagram(graph, html_path, RenderConfig(output_format='html'))
    assert html_path.exists()
    assert '<!DOCTYPE html>' in out
    assert 'mermaid.min.js' in out
    assert 'schema-metadata' in out
    assert 'SputterProcess' in out
    assert 'search-input' in out

    simple_out = render_diagram(
        graph, None, RenderConfig(output_format='html-simple')
    )
    assert '<div class="mermaid">' in simple_out


def test_render_svg_when_dot_available(tmp_path: Path):
    if shutil.which('dot') is None:
        pytest.skip('Graphviz dot executable not installed')
    graph = _sample_graph()
    svg_path = tmp_path / 'diagram.svg'
    render_diagram(graph, svg_path, RenderConfig(output_format='svg'))
    content = svg_path.read_text(encoding='utf-8')
    assert '<svg' in content
    assert 'SputterProcess' in content


def test_node_name_disambiguation():
    g = SchemaGraph(
        nodes={
            'mod_a.Item': SectionNode(
                qualified_name='mod_a.Item', name='Item', module='mod_a'
            ),
            'mod_b.Item': SectionNode(
                qualified_name='mod_b.Item', name='Item', module='mod_b'
            ),
        },
        edges=[
            DependencyEdge(
                source='mod_a.Item', target='mod_b.Item', kind=RelationKind.INHERITS
            )
        ],
        roots=['mod_a.Item'],
    )
    out = render_diagram(g, None, RenderConfig(output_format='mmd'))
    assert 'class mod_a_Item {' in out
    assert 'class mod_b_Item {' in out
    assert 'mod_a_Item --|> mod_b_Item' in out
