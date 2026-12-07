"""UML diagram renderer built on ``pylint.pyreverse`` printers."""

from __future__ import annotations

import html
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from nomad_schema_uml.models import (
    DependencyEdge,
    QuantityInfo,
    RelationKind,
    SchemaGraph,
    SectionNode,
)

if TYPE_CHECKING:
    from pylint.pyreverse.printer import EdgeType, Layout, Printer

SUPPORTED_FORMATS: tuple[str, ...] = (
    'svg',
    'png',
    'pdf',
    'dot',
    'gv',
    'mmd',
    'mermaid',
    'puml',
    'plantuml',
    'html',
    'html-simple',
)

TEXT_FORMATS: frozenset[str] = frozenset(
    {'dot', 'gv', 'mmd', 'mermaid', 'puml', 'plantuml', 'html', 'html-simple'}
)

GRAPHVIZ_FORMATS: frozenset[str] = frozenset({'svg', 'png', 'pdf', 'dot', 'gv'})

MODULE_PALETTE: tuple[str, ...] = (
    '#DBEAFE',
    '#DCFCE7',
    '#FEF3C7',
    '#FCE7F3',
    '#EDE9FE',
    '#CCFBF1',
    '#FFEDD5',
    '#E0E7FF',
    '#FAE8FF',
    '#F1F5F9',
)


@dataclass
class RenderConfig:
    """Configuration for UML diagram rendering."""

    output_format: str = 'html'
    title: str = 'NOMAD Schema UML'
    layout: str = 'TB'
    show_quantities: bool = True
    show_units: bool = True
    show_types: bool = True
    max_attributes: int | None = None
    color_by_module: bool = True
    show_qualified_names: bool = False


def _sanitize_identifier(raw: str) -> str:
    """Convert an arbitrary string into a dot-free UML node identifier."""
    cleaned = re.sub(r'[^0-9A-Za-z_]', '_', raw)
    if not cleaned or cleaned[0].isdigit():
        cleaned = f'_{cleaned}'
    return cleaned


def _build_node_id_map(graph: SchemaGraph) -> dict[str, str]:
    """Map every SectionNode qualified_name to a unique dot-free identifier."""
    name_counts: dict[str, int] = {}
    for node in graph.nodes.values():
        name_counts[node.name] = name_counts.get(node.name, 0) + 1

    id_map: dict[str, str] = {}
    used_ids: set[str] = set()
    for qname, node in graph.nodes.items():
        if name_counts[node.name] == 1:
            candidate = _sanitize_identifier(node.name)
        else:
            mod_suffix = node.module.rsplit('.', 1)[-1] if node.module else 'pkg'
            candidate = _sanitize_identifier(f'{mod_suffix}_{node.name}')
        unique = candidate
        counter = 2
        while unique in used_ids:
            unique = f'{candidate}_{counter}'
            counter += 1
        used_ids.add(unique)
        id_map[qname] = unique
    return id_map


def _assign_module_colors(graph: SchemaGraph) -> dict[str, str]:
    """Assign a deterministic pastel fill color to each module in ``graph``."""
    modules = sorted({node.module for node in graph.nodes.values()})
    return {
        mod: MODULE_PALETTE[idx % len(MODULE_PALETTE)]
        for idx, mod in enumerate(modules)
    }


def _format_quantity_line(
    qty: QuantityInfo, config: RenderConfig, escape_html: bool
) -> str:
    """Format a single quantity line for display inside a UML class box."""
    parts = [qty.name]
    if config.show_types:
        shape_suffix = f'[{", ".join(qty.shape)}]' if qty.shape else ''
        parts.append(f': {qty.type_name}{shape_suffix}')
    if config.show_units and qty.unit:
        parts.append(f' [{qty.unit}]')
    line = ''.join(parts)
    if escape_html:
        return html.escape(line, quote=False)
    return line


def _build_node_attrs(
    node: SectionNode, config: RenderConfig, escape_html: bool
) -> list[str] | None:
    """Build attribute lines for a SectionNode, applying truncation if set."""
    if not config.show_quantities or not node.quantities:
        return None
    attrs = [
        _format_quantity_line(qty, config, escape_html=escape_html)
        for qty in node.quantities
    ]
    if config.max_attributes is not None and len(attrs) > config.max_attributes:
        remaining = len(attrs) - config.max_attributes
        attrs = attrs[: config.max_attributes]
        attrs.append(f'... (+{remaining} more)')
    return attrs or None


def _build_node_metadata(
    graph: SchemaGraph, id_map: dict[str, str]
) -> dict[str, dict[str, object]]:
    """Serialize graph node metadata keyed by rendered node ID for HTML output."""
    result: dict[str, dict[str, object]] = {}
    for qname, node in graph.nodes.items():
        node_id = id_map[qname]
        result[node_id] = {
            'id': node_id,
            'name': node.name,
            'qualified_name': node.qualified_name,
            'module': node.module,
            'description': node.description,
            'is_root': node.is_root,
            'depth': node.depth,
            'base_sections': node.base_sections,
            'quantities': [
                {
                    'name': q.name,
                    'type_name': q.type_name,
                    'shape': q.shape,
                    'unit': q.unit,
                    'inherited': q.inherited,
                    'is_reference': q.is_reference,
                }
                for q in node.quantities
            ],
            'sub_sections': [
                {
                    'name': s.name,
                    'target_name': s.target_name,
                    'target_qualified_name': s.target_qualified_name,
                    'repeats': s.repeats,
                    'inherited': s.inherited,
                }
                for s in node.sub_sections
            ],
        }
    return result


def _create_printer(
    fmt: str,
    config: RenderConfig,
    layout: Layout,
    metadata: dict[str, dict[str, object]],
    module_colors: dict[str, str],
) -> Printer:
    """Instantiate the appropriate pyreverse Printer for ``fmt``."""
    try:
        from pylint.pyreverse.dot_printer import DotPrinter
        from pylint.pyreverse.mermaidjs_printer import (
            HTMLMermaidJSPrinter,
            MermaidJSPrinter,
        )
        from pylint.pyreverse.plantuml_printer import PlantUmlPrinter
        from pylint.pyreverse.printer import Layout as PyreverseLayout
    except ImportError as exc:
        raise ImportError(
            'UML rendering requires optional dependencies. Install them with: '
            'pip install "nomad-ait-echt-oasis[nomad-schema-uml]"'
        ) from exc

    from nomad_schema_uml.html_printer import InteractiveHTMLPrinter

    if fmt in ('puml', 'plantuml') and layout not in (
        PyreverseLayout.TOP_TO_BOTTOM,
        PyreverseLayout.LEFT_TO_RIGHT,
    ):
        raise ValueError(
            f'PlantUML only supports TB and LR layouts, got {layout.value!r}.'
        )

    if fmt == 'html':
        return InteractiveHTMLPrinter(
            title=config.title,
            layout=layout,
            metadata=metadata,
            module_colors=module_colors if config.color_by_module else {},
        )
    if fmt == 'html-simple':
        return HTMLMermaidJSPrinter(title=config.title, layout=layout)
    if fmt in ('mmd', 'mermaid'):
        return MermaidJSPrinter(title=config.title, layout=layout)
    if fmt in ('puml', 'plantuml'):
        return PlantUmlPrinter(title=config.title, layout=layout)
    return DotPrinter(title=config.title, layout=layout)


def _emit_edge(
    printer: Printer,
    edge: DependencyEdge,
    id_map: dict[str, str],
    edge_type_cls: type[EdgeType],
) -> None:
    """Emit a single UML edge with pyreverse-consistent directionality."""
    src_id = id_map[edge.source]
    tgt_id = id_map[edge.target]

    if edge.kind is RelationKind.INHERITS:
        printer.emit_edge(src_id, tgt_id, edge_type_cls.INHERITS)
    elif edge.kind is RelationKind.SUB_SECTION:
        # pyreverse COMPOSITION uses --* / arrowhead=diamond at to_node,
        # so emitting part -> whole places the filled diamond on the owning section.
        printer.emit_edge(tgt_id, src_id, edge_type_cls.COMPOSITION, label=edge.label)
    elif edge.kind is RelationKind.REFERENCE:
        printer.emit_edge(src_id, tgt_id, edge_type_cls.ASSOCIATION, label=edge.label)


def render_diagram(
    graph: SchemaGraph,
    output_path: Path | None,
    config: RenderConfig | None = None,
) -> str:
    """Render a ``SchemaGraph`` to a file or return text output for stdout."""
    cfg = config or RenderConfig()
    fmt = cfg.output_format.lower()
    if fmt not in SUPPORTED_FORMATS:
        supported = ', '.join(SUPPORTED_FORMATS)
        raise ValueError(f'Unsupported output format {fmt!r}. Supported: {supported}.')

    if output_path is None and fmt not in TEXT_FORMATS:
        raise ValueError(
            f'Binary format {fmt!r} requires an output file path (--output).'
        )

    try:
        from pylint.pyreverse.printer import EdgeType, Layout, NodeProperties, NodeType
    except ImportError as exc:
        raise ImportError(
            'UML rendering requires optional dependencies. Install them with: '
            'pip install "nomad-ait-echt-oasis[nomad-schema-uml]"'
        ) from exc

    layout_map: dict[str, Layout] = {
        'TB': Layout.TOP_TO_BOTTOM,
        'LR': Layout.LEFT_TO_RIGHT,
        'BT': Layout.BOTTOM_TO_TOP,
        'RL': Layout.RIGHT_TO_LEFT,
    }
    layout_key = cfg.layout.upper()
    if layout_key not in layout_map:
        raise ValueError(
            f'Unsupported layout {cfg.layout!r}. Choose from TB, LR, BT, RL.'
        )

    id_map = _build_node_id_map(graph)
    module_colors = _assign_module_colors(graph)
    metadata = _build_node_metadata(graph, id_map)

    printer = _create_printer(
        fmt=fmt,
        config=cfg,
        layout=layout_map[layout_key],
        metadata=metadata,
        module_colors=module_colors,
    )

    is_dot = fmt in GRAPHVIZ_FORMATS
    for qname, node in graph.nodes.items():
        node_id = id_map[qname]
        label = node.qualified_name if cfg.show_qualified_names else node.name
        if is_dot:
            label = html.escape(label, quote=False)
        color = module_colors[node.module] if cfg.color_by_module else None
        attrs = _build_node_attrs(node, cfg, escape_html=is_dot)
        props = NodeProperties(label=label, attrs=attrs, color=color)
        printer.emit_node(node_id, NodeType.CLASS, props)

    for edge in graph.edges:
        if edge.source in id_map and edge.target in id_map:
            _emit_edge(printer, edge, id_map, EdgeType)

    if output_path is None:
        printer._close_graph()  # noqa: SLF001
        return ''.join(printer.lines)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        printer.generate(str(output_path))
    except FileNotFoundError as exc:
        raise RuntimeError(
            f'Failed to render {fmt!r}: '
            'Graphviz "dot" executable was not found on PATH.'
        ) from exc
    except subprocess.CalledProcessError as exc:
        raise RuntimeError(
            f'Graphviz "dot" failed with exit code {exc.returncode}.'
        ) from exc

    return ''.join(printer.lines)
