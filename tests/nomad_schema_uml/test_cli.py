from __future__ import annotations

from pathlib import Path

from click.testing import CliRunner

from nomad_schema_uml.cli import main


def test_cli_stdout_mermaid():
    runner = CliRunner()
    result = runner.invoke(
        main,
        [
            'nomad_ait_echt_oasis.schema_packages.general.v0:MappingStep',
            '-f',
            'mmd',
            '-d',
            '1',
            '--stdout',
        ],
    )
    assert result.exit_code == 0, result.output
    assert 'classDiagram' in result.output
    assert 'class MappingStep {' in result.output


def test_cli_infers_format_from_output_extension(tmp_path: Path):
    runner = CliRunner()
    out_file = tmp_path / 'out.puml'
    result = runner.invoke(
        main,
        [
            'nomad_ait_echt_oasis.schema_packages.general.v0',
            '-o',
            str(out_file),
            '-d',
            '0',
        ],
    )
    assert result.exit_code == 0, result.output
    assert out_file.exists()
    text = out_file.read_text(encoding='utf-8')
    assert '@startuml' in text
    assert 'MappingStep' in text


def test_cli_recursive_package_and_invalid_target(tmp_path: Path):
    runner = CliRunner()
    out_html = tmp_path / 'schema.html'
    result = runner.invoke(
        main,
        [
            'nomad_ait_echt_oasis.schema_packages.general',
            '-r',
            '-d',
            '1',
            '-o',
            str(out_html),
        ],
    )
    assert result.exit_code == 0, result.output
    assert out_html.exists()
    assert '<!DOCTYPE html>' in out_html.read_text(encoding='utf-8')

    bad = runner.invoke(main, ['nonexistent.module.MissingClass'])
    assert bad.exit_code != 0
