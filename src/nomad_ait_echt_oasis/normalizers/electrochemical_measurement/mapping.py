from typing import TYPE_CHECKING

from nomad.units import ureg

if TYPE_CHECKING:
    from nomad.datamodel.datamodel import EntryArchive
    from structlog.stdlib import BoundLogger

    from nomad_ait_echt_oasis.schema_packages.electrochemical_measurement import (
        ElectrochemicalMapping,
    )


def normalize_electrochemical_mapping(
    mapping: 'ElectrochemicalMapping',
    archive: 'EntryArchive' = None,
    logger: 'BoundLogger' = None,
) -> None:
    """
    Normalizer for ElectrochemicalMapping entries.

    Sets descriptive names on steps if not already populated.
    """
    if mapping is None:
        return

    steps = getattr(mapping, 'steps', None) or []
    for step in steps:
        # Set step name if empty
        if not getattr(step, 'name', None):
            technique = 'Measurement'
            measurement = getattr(step.measurement_ref, 'reference', None)
            if measurement is not None:
                technique = type(measurement).__name__

            if isinstance(
                getattr(step, 'x_relative', None), ureg.Quantity
            ) and isinstance(getattr(step, 'y_relative', None), ureg.Quantity):
                x_mm = step.x_relative.to('mm').magnitude
                y_mm = step.y_relative.to('mm').magnitude
                step.name = (
                    f'{technique} at sample x = {x_mm:.1f} mm, y = {y_mm:.1f} mm'
                )
            elif isinstance(
                getattr(step, 'x_absolute', None), ureg.Quantity
            ) and isinstance(getattr(step, 'y_absolute', None), ureg.Quantity):
                x_mm = step.x_absolute.to('mm').magnitude
                y_mm = step.y_absolute.to('mm').magnitude
                step.name = f'{technique} at stage x = {x_mm:.1f} mm, y = {y_mm:.1f} mm'
            else:
                step.name = technique
