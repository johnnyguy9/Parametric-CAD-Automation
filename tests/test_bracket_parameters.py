"""
Tests for the bracket generator's parameter validation and feature placement.

These cover the pure-math layer, which decides whether a part is valid and
where every hole goes. FreeCAD is replaced with a minimal stub so the suite
runs anywhere with plain Python:

    pip install pytest
    pytest

Solid modeling (booleans, fillets) still needs a real FreeCAD run.
"""

import importlib
import os
import sys
import types
from dataclasses import replace

import pytest


class _Vector:
    def __init__(self, x: float = 0.0, y: float = 0.0, z: float = 0.0):
        self.x, self.y, self.z = float(x), float(y), float(z)


@pytest.fixture(scope="module")
def gen():
    """Import the generator with FreeCAD and Part stubbed out."""
    freecad = types.ModuleType("FreeCAD")
    freecad.Vector = _Vector
    part = types.ModuleType("Part")
    part.Shape = object
    saved = {name: sys.modules.get(name) for name in ("FreeCAD", "Part")}
    sys.modules["FreeCAD"], sys.modules["Part"] = freecad, part
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    try:
        yield importlib.import_module("freecad_bracket_generator")
    finally:
        sys.path.pop(0)
        for name, module in saved.items():
            if module is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = module


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------
def test_default_parameters_are_valid(gen):
    gen.BracketParameters().validate()


@pytest.mark.parametrize(
    "override",
    [
        {"length": 0.0},
        {"width": -1.0},
        {"thickness": 0.0},
        {"wall_height": 8.0, "thickness": 8.0},
        {"bolt_count": 1},
        {"bolt_diameter": 54.0, "width": 54.0},
        {"bolt_edge_margin": 60.0, "length": 120.0},
        {"fillet_radius": -0.1},
    ],
)
def test_invalid_parameters_are_rejected(gen, override):
    with pytest.raises(ValueError):
        replace(gen.BracketParameters(), **override).validate()


def test_parameters_are_immutable(gen):
    params = gen.BracketParameters()
    with pytest.raises(Exception):
        params.length = 999.0


# ---------------------------------------------------------------------------
# Base bolt pattern
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("count", [2, 3, 4, 7, 12])
def test_bolt_holes_are_evenly_spaced_inside_the_margins(gen, count):
    params = replace(gen.BracketParameters(), bolt_count=count)
    centers = gen.bolt_center_positions(params)
    xs = [c.x for c in centers]

    assert len(centers) == count
    assert xs[0] == pytest.approx(params.bolt_edge_margin)
    assert xs[-1] == pytest.approx(params.length - params.bolt_edge_margin)

    expected_pitch = (params.length - 2 * params.bolt_edge_margin) / (count - 1)
    for left, right in zip(xs, xs[1:]):
        assert right - left == pytest.approx(expected_pitch)


def test_bolt_pattern_is_symmetric_about_the_part_midline(gen):
    params = replace(gen.BracketParameters(), length=200.0, bolt_count=5)
    xs = [c.x for c in gen.bolt_center_positions(params)]
    for left, right in zip(xs, reversed(xs)):
        assert left + right == pytest.approx(params.length)


def test_bolt_holes_sit_on_the_base_centerline_at_mid_thickness(gen):
    params = gen.BracketParameters()
    for center in gen.bolt_center_positions(params):
        assert center.y == pytest.approx(params.width / 2)
        assert center.z == pytest.approx(params.thickness / 2)


def test_bolt_pattern_tracks_length_changes(gen):
    short = replace(gen.BracketParameters(), length=100.0)
    long = replace(gen.BracketParameters(), length=300.0)
    for params in (short, long):
        xs = [c.x for c in gen.bolt_center_positions(params)]
        assert min(xs) >= params.bolt_edge_margin - 1e-9
        assert max(xs) <= params.length - params.bolt_edge_margin + 1e-9


# ---------------------------------------------------------------------------
# Wall holes and inspection table
# ---------------------------------------------------------------------------
def test_wall_holes_are_level_inside_the_wall_and_above_the_base(gen):
    params = gen.BracketParameters()
    first, second = gen.wall_hole_positions(params)

    assert first.z == pytest.approx(second.z)
    assert params.thickness < first.z < params.thickness + params.wall_height
    assert first.y == pytest.approx(second.y)
    assert params.width - params.wall_thickness < first.y < params.width
    assert first.x + second.x == pytest.approx(params.length)


def test_inspection_table_lists_every_hole_with_matching_centers(gen):
    params = replace(gen.BracketParameters(), bolt_count=6)
    rows = gen.inspection_table(params)

    base_rows = [r for r in rows if r["feature"].startswith("base_bolt_")]
    wall_rows = [r for r in rows if r["feature"].startswith("wall_mount_")]
    assert len(base_rows) == 6 and len(wall_rows) == 2
    assert len({r["feature"] for r in rows}) == len(rows)

    for row, center in zip(base_rows, gen.bolt_center_positions(params)):
        assert row["diameter"] == params.bolt_diameter
        assert row["axis"] == "+Z"
        assert row["center_mm"] == pytest.approx((center.x, center.y, center.z), abs=1e-3)
    for row in wall_rows:
        assert row["diameter"] == params.wall_hole_diameter
        assert row["axis"] == "-Y"
