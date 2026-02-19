#!/usr/bin/env python3
"""NURBS-based gradient generator with per-origin color stops and blend curves."""

import argparse
import json
import math
import sys
from pathlib import Path


def parse_color(color_str):
    """Parse a color string (named or hex) to [R, G, B] 0-255."""
    named = {
        "red": [255, 0, 0], "green": [0, 128, 0], "blue": [0, 0, 255],
        "white": [255, 255, 255], "black": [0, 0, 0], "yellow": [255, 255, 0],
        "cyan": [0, 255, 255], "magenta": [255, 0, 255], "orange": [255, 165, 0],
        "purple": [128, 0, 128], "pink": [255, 192, 203], "lime": [0, 255, 0],
        "navy": [0, 0, 128], "teal": [0, 128, 128], "maroon": [128, 0, 0],
        "gray": [128, 128, 128], "grey": [128, 128, 128],
    }
    c = color_str.strip().lower()
    if c in named:
        return named[c]
    c = c.lstrip("#")
    if len(c) == 3:
        c = c[0]*2 + c[1]*2 + c[2]*2
    if len(c) == 6:
        return [int(c[i:i+2], 16) for i in (0, 2, 4)]
    raise ValueError(f"Unknown color: {color_str}")


def parse_color_stop(stop_str):
    if "@" not in stop_str:
        raise ValueError(f"Color stop must be 'color@position', got: {stop_str}")
    color_part, pos_part = stop_str.rsplit("@", 1)
    return parse_color(color_part), float(pos_part)


def generate_knot_vector(n, degree):
    p = degree
    m = n + p + 1
    knots = []
    for i in range(m):
        if i <= p:
            knots.append(0.0)
        elif i >= m - p - 1:
            knots.append(1.0)
        else:
            knots.append((i - p) / (n - p))
    return knots


def default_blend_curve():
    """Default blend: smooth falloff via 4-point S-curve."""
    points = [1.0, 1.0, 0.0, 0.0]
    positions = [0.0, 0.3, 0.7, 1.0]
    degree = 3
    knots = generate_knot_vector(len(points), degree)
    return {
        "blendPoints": points,
        "blendPositions": positions,
        "blendWeights": [1.0] * len(points),
        "blendKnots": knots,
        "blendDegree": degree,
    }


def parse_blend(blend_str):
    """Parse blend string 'val@pos,val@pos,...[;degree]'.

    Example: '1@0,1@0.3,0@0.7,0@1' or '1@0,1@0.3,0@0.7,0@1;3'
    """
    degree_part = None
    if ";" in blend_str:
        blend_str, degree_part = blend_str.rsplit(";", 1)
    pairs = blend_str.split(",")
    points, positions = [], []
    for p in pairs:
        if "@" not in p:
            raise ValueError(f"Blend point must be 'value@position', got: {p}")
        val, pos = p.split("@", 1)
        points.append(float(val))
        positions.append(float(pos))
    degree = int(degree_part) if degree_part else min(3, len(points) - 1)
    degree = min(degree, len(points) - 1)
    knots = generate_knot_vector(len(points), degree)
    return {
        "blendPoints": points,
        "blendPositions": positions,
        "blendWeights": [1.0] * len(points),
        "blendKnots": knots,
        "blendDegree": degree,
    }


def parse_gradient(grad_str):
    parts = grad_str.split("|")
    if len(parts) < 3:
        raise ValueError(f"Gradient needs 'x,y|color@pos|color@pos...', got: {grad_str}")
    coords = parts[0].split(",")
    if len(coords) != 2:
        raise ValueError(f"Origin must be 'x,y', got: {parts[0]}")
    x, y = float(coords[0]), float(coords[1])
    stops = [parse_color_stop(s) for s in parts[1:]]
    stops.sort(key=lambda s: s[1])
    return {
        "x": x, "y": y,
        "controlPoints": [s[0] for s in stops],
        "positions": [s[1] for s in stops],
    }


def build_html(config):
    template_path = Path(__file__).parent / "template.html"
    template = template_path.read_text()
    return template.replace("/*__CONFIG__*/", json.dumps(config, indent=2))


def main():
    parser = argparse.ArgumentParser(
        description="Generate NURBS-based color gradients with per-origin stops and blend curves",
        epilog="""Examples:
  Simple (shared stops):
    %(prog)s "red@0.0" "blue@1.0" --origin 256,256

  Per-origin colors:
    %(prog)s --gradient "100,100|red@0.0|blue@1.0" \\
             --gradient "400,300|green@0.0|yellow@1.0"

  Per-origin colors + blend curves:
    %(prog)s --gradient "100,100|red@0.0|blue@1.0" --blend "1@0,1@0.3,0@0.7,0@1" \\
             --gradient "400,300|green@0.0|yellow@1.0" --blend "1@0,0.5@0.5,0@1;2"

  From JSON config (exported from the editor):
    %(prog)s --config gradient.json

Blend format: "value@position,value@position,...[;degree]"
  value = influence 0-1, position = normalized distance 0-1
  Optional ;degree suffix sets NURBS degree (default: 3)
""",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("stops", nargs="*",
        help='Color stops "color@position" (shared by all --origin points)')
    parser.add_argument("--width", type=int, default=512, help="Canvas width (default: 512)")
    parser.add_argument("--height", type=int, default=512, help="Canvas height (default: 512)")
    parser.add_argument("--metric", choices=["euclidean", "manhattan"], default="euclidean",
        help="Distance metric (default: euclidean)")
    parser.add_argument("--degree", type=int, default=3, help="NURBS degree (default: 3)")
    parser.add_argument("--weights", type=float, nargs="+", default=None,
        help="Control point weights (simple mode only)")
    parser.add_argument("--origin", action="append", default=None,
        help="Origin 'x,y' (simple mode, repeatable)")
    parser.add_argument("--gradient", action="append", default=None,
        help='Per-origin: "x,y|color@pos|color@pos|..."')
    parser.add_argument("--blend", action="append", default=None,
        help='Per-origin blend curve: "val@pos,val@pos,...[;degree]" (paired with --gradient by order)')
    parser.add_argument("--config", type=str, default=None,
        help="Load full config from JSON file (overrides all other flags)")
    parser.add_argument("--output", "-o", default="index.html",
        help="Output HTML file (default: index.html)")

    args = parser.parse_args()

    # ── Config file mode ─────────────────────────────────────
    if args.config:
        config = json.loads(Path(args.config).read_text())
        # Allow overriding output
        html = build_html(config)
        Path(args.output).write_text(html)
        print(f"Generated {Path(args.output).resolve()}")
        return

    origins = []
    blend_defaults = default_blend_curve()

    if args.gradient:
        blends = args.blend or []
        for gi, g in enumerate(args.gradient):
            og = parse_gradient(g)
            degree = min(args.degree, len(og["controlPoints"]) - 1)
            if degree < 1:
                print(f"Error: gradient at {og['x']},{og['y']} needs >= 2 stops", file=sys.stderr)
                sys.exit(1)
            weights = [1.0] * len(og["controlPoints"])
            knots = generate_knot_vector(len(og["controlPoints"]), degree)

            # Pair blend curve by index
            if gi < len(blends):
                blend = parse_blend(blends[gi])
            else:
                blend = default_blend_curve()

            origins.append({
                "x": og["x"], "y": og["y"], "degree": degree,
                "controlPoints": og["controlPoints"],
                "positions": og["positions"],
                "weights": weights, "knots": knots,
                **blend,
            })
    elif args.stops:
        stops = [parse_color_stop(s) for s in args.stops]
        stops.sort(key=lambda s: s[1])
        cp = [s[0] for s in stops]
        pos = [s[1] for s in stops]
        degree = min(args.degree, len(cp) - 1)
        if degree < 1:
            print("Error: need at least 2 color stops", file=sys.stderr)
            sys.exit(1)
        weights = args.weights if args.weights else [1.0] * len(cp)
        if len(weights) != len(cp):
            print(f"Error: {len(weights)} weights but {len(cp)} control points", file=sys.stderr)
            sys.exit(1)
        knots = generate_knot_vector(len(cp), degree)

        blends = args.blend or []
        raw = [tuple(map(float, o.split(","))) for o in args.origin] if args.origin else [(0.0, 0.0)]
        for oi, (ox, oy) in enumerate(raw):
            blend = parse_blend(blends[oi]) if oi < len(blends) else default_blend_curve()
            origins.append({
                "x": ox, "y": oy, "degree": degree,
                "controlPoints": [list(c) for c in cp],
                "positions": list(pos),
                "weights": list(weights), "knots": list(knots),
                **blend,
            })
    else:
        print("Error: provide color stops or use --gradient or --config", file=sys.stderr)
        sys.exit(1)

    config = {
        "width": args.width, "height": args.height,
        "metric": args.metric,
        "showMarkers": True,
        "origins": origins,
    }
    html = build_html(config)
    Path(args.output).write_text(html)
    print(f"Generated {Path(args.output).resolve()}")


if __name__ == "__main__":
    main()
