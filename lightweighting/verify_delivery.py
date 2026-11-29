import json
import re
from pathlib import Path

import numpy as np
from shapely.geometry import Point, box
from shapely.ops import unary_union
import trimesh as tm

from lighten import OUT, openings, repair_source, rounded_box, to_manifold, verify_stl


source = repair_source()
solid = to_manifold(source)
polygons = openings()
cuts = unary_union(polygons)
guards = {
    "five screw pillars and recesses": [Point(*center).buffer(4.2) for center in
        [(8.25, 98.2), (52.35, 98.2), (8.25, 26.1), (52.35, 26.1), (30.3, 10.1)]],
    "sensor mount": [rounded_box(25.6, 49.9, 35, 67.4, 3)],
    "button seat": [Point(22.7, 75.15).buffer(3.8)],
    "side clips": [box(2, 63, 5.5, 68), box(55, 63, 58, 68)],
    "front support": [box(25, 86.1, 36.7, 97.5)],
    "PCB posts": [Point(x, y).buffer(1.95) for x, y in
        [(19.3, 52.75), (40, 64.65), (38, 82.4), (15.35, 30.2), (46.05, 37.23)]],
    "skate regions": [box(0, 0, 61, 23), box(0, 93, 61, 113)],
}
for name, shapes in guards.items():
    margin = min(cuts.distance(shape) for shape in shapes)
    print(f"{name}: projected guard margin {margin:.3f} mm")
    assert margin > 0

cutters = [
    to_manifold(tm.creation.extrude_polygon(poly, 25, engine="earcut").apply_translation([0, 0, -2]))
    for poly in polygons
]
removed = [solid ^ cutter for cutter in cutters]
upper_z = max(solid_cut.bounding_box()[5] for solid_cut in removed)
print(f"Highest point changed on floor ramps: {upper_z:.4f} mm")
expected = source.volume - sum(solid_cut.volume() for solid_cut in removed)
result = verify_stl(OUT, source, cutters, expected)
assert len(cutters) == 8
print(f"Minimum distance between window boundaries: {min(a.distance(b) for i, a in enumerate(polygons) for b in polygons[i+1:]):.3f} mm")

source.export("work/repaired-source.stl")

# Compare any reported thin-wall locations with the original surface.
dfm_path = Path("work/dfm.json")
if dfm_path.is_file():
    dfm = json.loads(dfm_path.read_text(encoding="utf-8-sig"))
    wall_errors = [
        item for item in dfm["findings"] if item["severity"] == "error"
        and item["code"].startswith("printing.wall") and item["location"].count(",") == 2
    ]
    points = np.array([
        [float(number) for number in re.split(r",\s*", item["location"])]
        for item in wall_errors
    ])
    original_distances = [
        tm.proximity.closest_point_naive(source, point.reshape(1, 3))[1][0]
        for point in points
    ]
    location_delta = np.array(original_distances)
    print("FDM status:", dfm["status"], "wall errors:", len(wall_errors))
    print("Wall-error sample points within 0.001 mm of source surface:",
          int((location_delta < 0.001).sum()), "of", len(wall_errors))
    print("Wall-error sample points away from source:", [
        (point.tolist(), round(float(distance), 4))
        for point, distance in zip(points, location_delta) if distance >= 0.001
    ])
