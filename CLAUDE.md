# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

NURBS-based color gradient generator with an interactive browser editor. Two-file architecture: a Python CLI (`nurbs_gradient.py`) generates HTML files from a template (`template.html`) that contains a self-contained JavaScript editor.

## Running

```bash
# Simple gradient (shared color stops across origins)
python nurbs_gradient.py "red@0.0" "blue@1.0" --origin 256,256

# Per-origin gradients
python nurbs_gradient.py --gradient "100,100|red@0.0|blue@1.0" --gradient "400,300|green@0.0|yellow@1.0"

# With custom blend curves
python nurbs_gradient.py --gradient "100,100|red@0.0|blue@1.0" --blend "1@0,1@0.3,0@0.7,0@1"

# From exported JSON config
python nurbs_gradient.py --config gradient.json

# Output defaults to index.html, override with -o
python nurbs_gradient.py "red@0" "blue@1" -o output.html
```

No external Python dependencies — uses only stdlib (argparse, json, math, pathlib).

## Architecture

**Template injection pattern:** `nurbs_gradient.py` reads `template.html`, replaces the `/*__CONFIG__*/` placeholder with a JSON config object, and writes a standalone HTML file. The generated HTML is fully self-contained with no external dependencies.

**NURBS math is implemented twice:**
- Python side (`nurbs_gradient.py`): only knot vector generation (`generate_knot_vector`) — used to build the initial config
- JavaScript side (`template.html`): full NURBS evaluation including `nurbsBasis` (Cox-de Boor recursive), `evaluateNurbs` (3D RGB curves), and `evaluateNurbs1D` (scalar blend curves). These must stay in sync if the knot generation algorithm changes.

**Multi-origin blending model:** Each origin has its own NURBS color curve and a separate NURBS blend (falloff) curve. Per-pixel rendering computes: distance from pixel to each origin → normalize by max corner distance → evaluate color NURBS at that t → evaluate blend NURBS at that t for influence weight → weighted average of all origins' contributions.

**State shape** (JavaScript `state` object and JSON config `origins` array):
```
origin: { x, y, degree, controlPoints[][], positions[], weights[], knots[],
           blendPoints[], blendPositions[], blendWeights[], blendKnots[], blendDegree }
```

**Three visualization canvases** in the editor (top panel): basis functions, blend overview (all origins), and RGB curves with control points. All support drag interaction for their respective control points/knots.

## Key Conventions

- Color stops use `color@position` format; blend points use `value@position` format
- `--gradient` and `--blend` flags are paired by index (first `--blend` applies to first `--gradient`)
- Knot vectors are clamped uniform: `p+1` zeros at start, `p+1` ones at end, uniform interior
- The editor generates a CLI command in the sidebar that reproduces the current state
- Export/import uses the same JSON config format as `--config`
