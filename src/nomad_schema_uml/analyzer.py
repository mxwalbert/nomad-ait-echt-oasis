"""Runtime analyzer for NOMAD metainfo classes via ``m_def``."""

from __future__ import annotations

import importlib
import inspect
import pkgutil
from collections import deque
from collections.abc import Sequence
from dataclasses import dataclass

from nomad.metainfo import (
    Datetime,
    MEnum,
    MSection,
    Quantity,
    QuantityReference,
    Reference,
    Section,
    SectionProxy,
)

from nomad_schema_uml.models import (
    DependencyEdge,
    QuantityInfo,
    RelationKind,
    SchemaGraph,
    SectionNode,
    SubSectionInfo,
)

DEFAULT_BUILTIN_SECTIONS: frozenset[str] = frozenset(
    {
        'nomad.metainfo.metainfo.MSection',
        'nomad.datamodel.data.ArchiveSection',
        'nomad.datamodel.data.EntryData',
        'nomad.datamodel.data.EntryDataCategory',
    }
)


@dataclass
class AnalyzerConfig:
    """Configuration controlling runtime NOMAD schema traversal."""

    max_depth: int | None = None
    include_inheritance: bool = True
    include_sub_sections: bool = True
    include_references: bool = True
    include_inherited_members: bool = False
    include_external: bool = True
    include_builtins: bool = False
    include_subclasses: bool = False
    recursive_modules: bool = False
    exclude_packages: tuple[str, ...] = ()
    include_packages: tuple[str, ...] = ()


def _get_section_module(section: Section) -> str:
    """Return the Python module name for a NOMAD Section."""
    section_cls = getattr(section, 'section_cls', None)
    if section_cls is not None and getattr(section_cls, '__module__', None):
        return str(section_cls.__module__)
    qname = section.qualified_name()
    if '.' in qname:
        return qname.rsplit('.', 1)[0]
    return ''


def _resolve_section(obj: object) -> Section | None:
    """Resolve a Section or SectionProxy into a concrete Section."""
    if isinstance(obj, SectionProxy):
        try:
            resolved = obj.m_proxy_resolve()
        except Exception:
            return None
        return resolved if isinstance(resolved, Section) else None
    return obj if isinstance(obj, Section) else None


def _collect_module_sections(module: object) -> list[Section]:
    """Collect all NOMAD Section definitions belonging to a module."""
    mod_name = getattr(module, '__name__', '')
    sections: list[Section] = []
    seen: set[str] = set()
    for _, obj in inspect.getmembers(module, inspect.isclass):
        if not issubclass(obj, MSection):
            continue
        if obj.__module__ != mod_name:
            continue
        m_def = getattr(obj, 'm_def', None)
        if isinstance(m_def, Section):
            qname = m_def.qualified_name()
            if qname not in seen:
                seen.add(qname)
                sections.append(m_def)
    return sections


def _import_module_or_class(target: str) -> tuple[list[Section], str]:
    """Resolve a single target string into Section(s) and its module prefix."""
    if ':' in target:
        mod_path, attr_name = target.split(':', 1)
        module = importlib.import_module(mod_path)
        obj = getattr(module, attr_name)
        section = _extract_section_from_obj(obj, target)
        return [section], mod_path

    try:
        module = importlib.import_module(target)
        return _collect_module_sections(module), target
    except ModuleNotFoundError as exc:
        if '.' not in target:
            raise ValueError(f'Could not resolve target {target!r}: {exc}') from exc
        mod_path, attr_name = target.rsplit('.', 1)
        try:
            module = importlib.import_module(mod_path)
        except ModuleNotFoundError as mod_exc:
            raise ValueError(
                f'Could not resolve target {target!r}: {mod_exc}'
            ) from mod_exc
        if not hasattr(module, attr_name):
            raise ValueError(
                f'Module {mod_path!r} has no attribute {attr_name!r}.'
            ) from exc
        obj = getattr(module, attr_name)
        section = _extract_section_from_obj(obj, target)
        return [section], mod_path


def _extract_section_from_obj(obj: object, target: str) -> Section:
    """Extract a Section from an MSection subclass or Section instance."""
    if isinstance(obj, Section):
        return obj
    if inspect.isclass(obj) and issubclass(obj, MSection):
        m_def = getattr(obj, 'm_def', None)
        if isinstance(m_def, Section):
            return m_def
    raise ValueError(
        f'Target {target!r} is not a NOMAD MSection class or Section definition.'
    )


def resolve_targets(
    targets: Sequence[str],
    recursive_modules: bool = False,
) -> tuple[list[Section], set[str]]:
    """Resolve module or class target strings into root NOMAD Section objects.

    Supports:
    - ``package.module:ClassName``
    - ``package.module.ClassName``
    - ``package.module`` (all ``MSection`` classes defined in the module)
    """
    if not targets:
        raise ValueError('At least one target module or class must be provided.')

    root_sections: list[Section] = []
    root_prefixes: set[str] = set()
    seen_qnames: set[str] = set()

    for target in targets:
        sections, prefix = _import_module_or_class(target)
        root_prefixes.add(prefix)

        if recursive_modules and ':' not in target:
            try:
                module = importlib.import_module(target)
            except ModuleNotFoundError:
                module = None
            if module is not None and hasattr(module, '__path__'):
                for mod_info in pkgutil.walk_packages(
                    module.__path__, prefix=f'{module.__name__}.'
                ):
                    sub_mod = importlib.import_module(mod_info.name)
                    sections.extend(_collect_module_sections(sub_mod))

        if not sections:
            raise ValueError(
                f'Target {target!r} resolved, but no NOMAD MSection classes were found.'
            )

        for section in sections:
            qname = section.qualified_name()
            if qname not in seen_qnames:
                seen_qnames.add(qname)
                root_sections.append(section)

    return root_sections, root_prefixes


def _format_quantity_type(quantity: Quantity) -> str:
    """Format a NOMAD Quantity's runtime type as a concise UML type string."""
    qtype = quantity.type
    result = ''
    if isinstance(qtype, QuantityReference):
        target_q = getattr(qtype, 'target_quantity_def', None)
        if target_q is not None:
            owner = getattr(target_q, 'm_parent', None)
            owner_name = getattr(owner, 'name', '')
            q_name = getattr(target_q, 'name', str(target_q))
            result = (
                f'QtyRef[{owner_name}.{q_name}]' if owner_name else f'QtyRef[{q_name}]'
            )
        else:
            result = 'QtyRef'
    elif isinstance(qtype, Reference):
        target = _resolve_section(getattr(qtype, 'target_section_def', None))
        target_name = target.name if target is not None else 'Section'
        result = f'Ref[{target_name}]'
    elif isinstance(qtype, MEnum):
        result = 'Enum'
    elif isinstance(qtype, Datetime):
        result = 'datetime'
    elif isinstance(qtype, type):
        result = qtype.__name__
    else:
        type_name = type(qtype).__name__
        if type_name.startswith('m_') and len(type_name) > 2:  # noqa: PLR2004
            result = type_name[2:]
        else:
            result = type_name
    return result


def _format_unit(unit: object) -> str | None:
    """Return a readable unit string or None."""
    if unit is None:
        return None
    return str(unit)


def _should_visit(
    section: Section,
    is_root: bool,
    root_prefixes: set[str],
    config: AnalyzerConfig,
) -> bool:
    """Check whether a Section should be included according to filter rules."""
    qname = section.qualified_name()
    module = _get_section_module(section)

    if not config.include_builtins and qname in DEFAULT_BUILTIN_SECTIONS:
        return False

    if any(
        module == pkg or module.startswith(f'{pkg}.') for pkg in config.exclude_packages
    ):
        return False

    if config.include_packages and not any(
        module == pkg or module.startswith(f'{pkg}.') for pkg in config.include_packages
    ):
        return False

    if not is_root and not config.include_external:
        if not any(
            module == prefix or module.startswith(f'{prefix}.')
            for prefix in root_prefixes
        ):
            return False

    return True


def _extract_reference_target(quantity: Quantity) -> Section | None:
    """Return the target Section for a Reference or QuantityReference quantity."""
    qtype = quantity.type
    if isinstance(qtype, QuantityReference):
        target_q = getattr(qtype, 'target_quantity_def', None)
        parent = getattr(target_q, 'm_parent', None)
        return _resolve_section(parent)
    if isinstance(qtype, Reference):
        return _resolve_section(getattr(qtype, 'target_section_def', None))
    return None


def _build_section_node(
    section: Section,
    is_root: bool,
    depth: int,
    config: AnalyzerConfig,
) -> tuple[SectionNode, list[tuple[Section, DependencyEdge]]]:
    """Extract a SectionNode and its outgoing neighbor edges from ``section``."""
    qname = section.qualified_name()
    module = _get_section_module(section)
    own_quantity_names = {q.name for q in section.quantities}
    own_sub_names = {s.name for s in section.sub_sections}

    raw_quantities = (
        list(section.all_quantities.values())
        if config.include_inherited_members
        else list(section.quantities)
    )
    raw_subs = (
        list(section.all_sub_sections.values())
        if config.include_inherited_members
        else list(section.sub_sections)
    )

    neighbors: list[tuple[Section, DependencyEdge]] = []
    base_names: list[str] = []

    if config.include_inheritance:
        for base in section.base_sections:
            resolved_base = _resolve_section(base)
            if resolved_base is None:
                continue
            base_qname = resolved_base.qualified_name()
            base_names.append(base_qname)
            neighbors.append(
                (
                    resolved_base,
                    DependencyEdge(
                        source=qname,
                        target=base_qname,
                        kind=RelationKind.INHERITS,
                    ),
                )
            )

    sub_infos: list[SubSectionInfo] = []
    for sub in raw_subs:
        target_sec = _resolve_section(sub.sub_section)
        if target_sec is None:
            continue
        target_qname = target_sec.qualified_name()
        is_inherited = sub.name not in own_sub_names
        sub_infos.append(
            SubSectionInfo(
                name=sub.name,
                target_qualified_name=target_qname,
                target_name=target_sec.name,
                repeats=bool(sub.repeats),
                inherited=is_inherited,
                description=sub.description,
            )
        )
        if config.include_sub_sections:
            label = f'{sub.name} [0..*]' if sub.repeats else sub.name
            neighbors.append(
                (
                    target_sec,
                    DependencyEdge(
                        source=qname,
                        target=target_qname,
                        kind=RelationKind.SUB_SECTION,
                        label=label,
                        repeats=bool(sub.repeats),
                    ),
                )
            )

    quantity_infos: list[QuantityInfo] = []
    for quantity in raw_quantities:
        is_ref = isinstance(quantity.type, Reference)
        is_inherited = quantity.name not in own_quantity_names
        quantity_infos.append(
            QuantityInfo(
                name=quantity.name,
                type_name=_format_quantity_type(quantity),
                shape=[str(dim) for dim in (quantity.shape or [])],
                unit=_format_unit(quantity.unit),
                inherited=is_inherited,
                is_reference=is_ref,
                description=quantity.description,
            )
        )
        if config.include_references and is_ref:
            ref_target = _extract_reference_target(quantity)
            if ref_target is not None:
                neighbors.append(
                    (
                        ref_target,
                        DependencyEdge(
                            source=qname,
                            target=ref_target.qualified_name(),
                            kind=RelationKind.REFERENCE,
                            label=quantity.name,
                        ),
                    )
                )

    if config.include_subclasses and config.include_inheritance:
        for sub_cls in getattr(section, 'all_inheriting_sections', ()):
            resolved_sub = _resolve_section(sub_cls)
            if resolved_sub is None:
                continue
            sub_qname = resolved_sub.qualified_name()
            neighbors.append(
                (
                    resolved_sub,
                    DependencyEdge(
                        source=sub_qname,
                        target=qname,
                        kind=RelationKind.INHERITS,
                    ),
                )
            )

    node = SectionNode(
        qualified_name=qname,
        name=section.name,
        module=module,
        description=section.description,
        is_root=is_root,
        depth=depth,
        base_sections=base_names,
        quantities=quantity_infos,
        sub_sections=sub_infos,
    )
    return node, neighbors


def analyze_targets(
    targets: Sequence[str],
    config: AnalyzerConfig | None = None,
) -> SchemaGraph:
    """Analyze NOMAD metainfo ``m_def`` dependencies starting from ``targets``."""
    cfg = config or AnalyzerConfig()
    root_sections, root_prefixes = resolve_targets(
        targets, recursive_modules=cfg.recursive_modules
    )

    nodes: dict[str, SectionNode] = {}
    candidate_edges: list[DependencyEdge] = []
    visited_depth: dict[str, int] = {}
    queue: deque[tuple[Section, int, bool]] = deque()
    root_qnames: list[str] = []

    for section in root_sections:
        qname = section.qualified_name()
        if not _should_visit(section, True, root_prefixes, cfg):
            continue
        if qname not in visited_depth:
            visited_depth[qname] = 0
            root_qnames.append(qname)
            queue.append((section, 0, True))

    while queue:
        section, depth, is_root = queue.popleft()
        qname = section.qualified_name()
        if qname in nodes:
            continue

        node, neighbors = _build_section_node(section, is_root, depth, cfg)
        nodes[qname] = node

        for neighbor_sec, edge in neighbors:
            candidate_edges.append(edge)
            if cfg.max_depth is not None and depth >= cfg.max_depth:
                continue
            neighbor_qname = neighbor_sec.qualified_name()
            if neighbor_qname in visited_depth:
                continue
            if not _should_visit(neighbor_sec, False, root_prefixes, cfg):
                continue
            visited_depth[neighbor_qname] = depth + 1
            queue.append((neighbor_sec, depth + 1, False))

    filtered_edges: list[DependencyEdge] = []
    seen_edges: set[DependencyEdge] = set()
    for edge in candidate_edges:
        if edge.source in nodes and edge.target in nodes and edge not in seen_edges:
            seen_edges.add(edge)
            filtered_edges.append(edge)

    return SchemaGraph(nodes=nodes, edges=filtered_edges, roots=root_qnames)
