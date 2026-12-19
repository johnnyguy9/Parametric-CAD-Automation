# Parametric CAD Automation

Code-generated mechanical parts. A FreeCAD Python script builds a ribbed mounting bracket as a B-Rep solid from a validated parameter set, and an OpenSCAD script builds a meshing spur-gear pair from tooth counts and module. Feature positions are computed, never placed by hand, so changing one dimension regenerates a consistent part and a matching inspection table.

**Stack:** Python 3 with FreeCAD's `Part` API (OpenCASCADE kernel), OpenSCAD, pytest.

The design goal is a parameter contract that software can drive. Anything that can emit a parameter set, such as a batch script, a spreadsheet export, or a language model constrained to the schema, can produce a valid part or get a specific validation error back.

## Bracket generator (FreeCAD)

```mermaid
flowchart LR
    p[BracketParameters] --> v{validate}
    v -->|ValueError| stop([Rejected with reason])
    v --> base[Base plate]
    v --> wall[Back wall]
    v --> ribs[Gusset ribs]
    base --> fuse[Boolean fuse]
    wall --> fuse
    ribs --> fuse
    fuse --> holes[Cut base and wall holes]
    holes --> fillet[Fillet pass with fallback]
    fillet --> doc[FreeCAD document with parameters attached]
    fillet --> report[Inspection report]
    p --> table[Hole feature table]
    table --> report
```

**Parameter contract.** `BracketParameters` is a frozen dataclass with twelve dimensions. `validate()` rejects combinations that cannot produce a solid before any geometry is built: non-positive stock sizes, a wall no taller than the base, fewer than two bolts, a bolt wider than the part, a margin that leaves no span, and a negative fillet.

**Computed placement.** Base bolt centers are evenly spaced between the edge margins:

```
pitch = (length - 2 * edge_margin) / (bolt_count - 1)
x_i   = edge_margin + i * pitch          for i = 0 .. bolt_count - 1
```

Holes sit on the base centerline, wall holes are mirrored about the part midline, and ribs are spaced at `length / (rib_count + 1)`. Changing `length` or `bolt_count` moves every dependent feature.

**Solid modeling.** Base, wall, and ribs are fused into one shape, cylinders are cut through for the holes, and a fillet pass rounds the edges. Filleting after booleans can fail on short edges, so the pass is wrapped: on failure the unfilleted solid is kept and a warning is logged instead of losing the part.

**Inspection output.** The same parameter object produces the model and a feature table (hole name, diameter, center, axis) along with computed volume, surface area, and bounding box. The table is written to a plain-text report and the parameters are stored as properties on the FreeCAD feature, so a generated file documents how it was made.

Run it from the FreeCAD Python console or `FreeCADCmd`:

```python
exec(open("freecad_bracket_generator.py").read())
```

## Gear pair (OpenSCAD)

Gear geometry follows standard spur-gear relations, with tooth count `z`, module `m`, and pressure angle `a`:

| Quantity | Formula | Defaults (z = 28 and 18, m = 2.4) |
| --- | --- | --- |
| Pitch radius | `m * z / 2` | 33.6 mm and 21.6 mm |
| Addendum, dedendum | `m`, `1.25 * m` | 2.4 mm, 3.0 mm |
| Base radius | `pitch_radius * cos(a)` | `a` = 20 degrees |
| Center distance | `m * (z1 + z2) / 2` | 55.2 mm |
| Ratio | `z1 / z2` | 1.56 : 1 |

Tooth flanks are sampled from the involute of the base circle,

```
x = r_b * (cos t + t * sin t)
y = r_b * (sin t - t * cos t)
```

mirrored to form each tooth, and patterned around the gear. Each gear gets a hub, spokes, and a bore. The second gear is placed at the computed center distance and rotated by half a tooth pitch so the teeth interleave. Pitch circles and the centerline are drawn as reference geometry, and the script echoes radii and center distance to the console.

Open `parametric_gear_assembly.scad` in OpenSCAD, then change `gear_a_teeth`, `gear_b_teeth`, or `gear_module` and the pair is repositioned at the correct center distance.

## Tests

```bash
pip install pytest
pytest
```

20 tests cover the bracket's validation rules and placement math: even spacing inside the margins for several bolt counts, symmetry about the midline, tracking of length changes, wall-hole position, and agreement between the inspection table and the computed centers. FreeCAD is stubbed, so the suite runs with plain Python. Boolean and fillet operations are verified by running the script in FreeCAD.

## Limitations

- The tooth profile samples the involute at a few points per flank. It is suitable for visualization and printing, not for load-rated gear design, and it does not check undercut or interference at low tooth counts.
- The fillet pass targets all edges with one radius.
- Export to STEP or STL is done from the FreeCAD and OpenSCAD interfaces, not by the scripts.

## Next steps

- JSON-driven batches to generate a family of bracket variants in one run
- STEP and STL export from the script, with the inspection report alongside
- Tolerance and backlash studies for the gear pair

More detail in [docs/TECHNICAL_REVIEW.md](docs/TECHNICAL_REVIEW.md).
