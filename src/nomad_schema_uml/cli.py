"""Command-line interface for ``nomad-schema-uml``."""

from __future__ import annotations

import sys
from pathlib import Path

from nomad_schema_uml.analyzer import AnalyzerConfig, analyze_targets
from nomad_schema_uml.renderer import SUPPORTED_FORMATS, RenderConfig, render_diagram

try:
    import click
except ImportError:
    click = None  # type: ignore[assignment]


def _resolve_output_format(output: Path | None, fmt: str | None) -> str:
    """Resolve the output format from ``--format`` or the ``--output`` suffix."""
    if fmt is not None:
        return fmt.lower()
    if output is not None:
        suffix = output.suffix.lstrip('.').lower()
        if suffix in SUPPORTED_FORMATS:
            return suffix
    return 'html'


def _default_output_path(fmt: str) -> Path:
    """Return a default output file path for a given format."""
    ext = 'html' if fmt == 'html-simple' else fmt
    return Path(f'schema_uml.{ext}')


if click is not None:

    @click.command(context_settings={'help_option_names': ['-h', '--help']})
    @click.argument('targets', nargs=-1, required=True)
    @click.option(
        '-o',
        '--output',
        type=click.Path(dir_okay=False, path_type=Path),
        default=None,
        help='Output file path (default: schema_uml.<format>).',
    )
    @click.option(
        '-f',
        '--format',
        'output_format',
        type=click.Choice(SUPPORTED_FORMATS, case_sensitive=False),
        default=None,
        help='Output diagram format (inferred from --output suffix, or html).',
    )
    @click.option(
        '-d',
        '--depth',
        type=click.IntRange(min=0),
        default=None,
        help='Maximum dependency traversal depth from root section(s).',
    )
    @click.option(
        '-r',
        '--recursive',
        is_flag=True,
        default=False,
        help='Recursively discover submodules for package targets.',
    )
    @click.option(
        '--layout',
        type=click.Choice(['TB', 'LR', 'BT', 'RL'], case_sensitive=False),
        default='TB',
        show_default=True,
        help='Diagram layout direction.',
    )
    @click.option(
        '--title',
        default='NOMAD Schema UML',
        show_default=True,
        help='Title for the generated diagram.',
    )
    @click.option(
        '--no-inheritance',
        is_flag=True,
        default=False,
        help='Exclude base_sections inheritance edges.',
    )
    @click.option(
        '--no-sub-sections',
        is_flag=True,
        default=False,
        help='Exclude SubSection composition edges.',
    )
    @click.option(
        '--no-references',
        is_flag=True,
        default=False,
        help='Exclude Reference / QuantityReference association edges.',
    )
    @click.option(
        '--include-subclasses',
        is_flag=True,
        default=False,
        help='Also traverse known subclasses via all_inheriting_sections.',
    )
    @click.option(
        '--include-inherited',
        is_flag=True,
        default=False,
        help='Include inherited quantities and subsections on each class.',
    )
    @click.option(
        '--no-external',
        is_flag=True,
        default=False,
        help='Exclude classes outside the target module(s).',
    )
    @click.option(
        '--include-builtins',
        is_flag=True,
        default=False,
        help='Include built-in NOMAD base sections (MSection, ArchiveSection, ...).',
    )
    @click.option(
        '--exclude-package',
        multiple=True,
        help='Exclude sections from matching package prefix (repeatable).',
    )
    @click.option(
        '--include-package',
        multiple=True,
        help='Restrict traversal to matching package prefix (repeatable).',
    )
    @click.option(
        '--no-quantities',
        is_flag=True,
        default=False,
        help='Hide quantity attributes inside class nodes.',
    )
    @click.option(
        '--no-units',
        is_flag=True,
        default=False,
        help='Hide quantity units inside class nodes.',
    )
    @click.option(
        '--no-types',
        is_flag=True,
        default=False,
        help='Hide quantity types inside class nodes.',
    )
    @click.option(
        '--max-attrs',
        type=click.IntRange(min=0),
        default=None,
        help='Maximum number of quantity attributes displayed per class.',
    )
    @click.option(
        '--no-color',
        is_flag=True,
        default=False,
        help='Disable module-based node coloring.',
    )
    @click.option(
        '--qualified-names',
        is_flag=True,
        default=False,
        help='Display full qualified names as class labels.',
    )
    @click.option(
        '--stdout',
        'to_stdout',
        is_flag=True,
        default=False,
        help='Write text-based diagram output to stdout instead of a file.',
    )
    def main(  # noqa: PLR0913
        targets: tuple[str, ...],
        output: Path | None,
        output_format: str | None,
        depth: int | None,
        recursive: bool,
        layout: str,
        title: str,
        no_inheritance: bool,
        no_sub_sections: bool,
        no_references: bool,
        include_subclasses: bool,
        include_inherited: bool,
        no_external: bool,
        include_builtins: bool,
        exclude_package: tuple[str, ...],
        include_package: tuple[str, ...],
        no_quantities: bool,
        no_units: bool,
        no_types: bool,
        max_attrs: int | None,
        no_color: bool,
        qualified_names: bool,
        to_stdout: bool,
    ) -> None:
        """Visualize runtime NOMAD metainfo dependencies via ``m_def``."""
        resolved_fmt = _resolve_output_format(output, output_format)
        target_path = (
            None if to_stdout else (output or _default_output_path(resolved_fmt))
        )

        analyzer_cfg = AnalyzerConfig(
            max_depth=depth,
            include_inheritance=not no_inheritance,
            include_sub_sections=not no_sub_sections,
            include_references=not no_references,
            include_inherited_members=include_inherited,
            include_external=not no_external,
            include_builtins=include_builtins,
            include_subclasses=include_subclasses,
            recursive_modules=recursive,
            exclude_packages=exclude_package,
            include_packages=include_package,
        )
        render_cfg = RenderConfig(
            output_format=resolved_fmt,
            title=title,
            layout=layout.upper(),
            show_quantities=not no_quantities,
            show_units=not no_units,
            show_types=not no_types,
            max_attributes=max_attrs,
            color_by_module=not no_color,
            show_qualified_names=qualified_names,
        )

        try:
            graph = analyze_targets(targets, analyzer_cfg)
            rendered = render_diagram(graph, target_path, render_cfg)
        except (ValueError, ImportError, RuntimeError) as exc:
            raise click.ClickException(str(exc)) from exc

        if to_stdout:
            click.echo(rendered, nl=False)
        else:
            click.echo(
                f'Wrote {len(graph.nodes)} classes and {len(graph.edges)} '
                f'relationships to {target_path}'
            )

else:

    def main() -> None:
        """Fallback entrypoint when optional CLI dependencies are not installed."""
        print(
            'nomad-schema-uml requires optional dependencies. Install them with:\n'
            '  pip install "nomad-ait-echt-oasis[nomad-schema-uml]"',
            file=sys.stderr,
        )
        raise SystemExit(1)
