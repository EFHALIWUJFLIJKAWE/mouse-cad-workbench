from pathlib import Path

import manifold3d as mf
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
import numpy as np
from scipy.spatial import cKDTree
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union
import trimesh as tm

from inspect_mesh import SRC


OUT = Path("outputs/VY1PRO-INTERNET_BAR_BOTTOM_3395_X-RIB.stl")
WELD_TOLERANCE = 0.0003
FILLET = 1.4


def repair_source():
    raw = tm.load_mesh(SRC, process=False)
    vertices, indices = np.unique(raw.vertices, axis=0, return_inverse=True)
    faces = indices[raw.faces]
    location = np.arange(len(vertices))
    for a, b in cKDTree(vertices).query_pairs(WELD_TOLERANCE):
        while location[a] != a:
            a = location[a]
        while location[b] != b:
            b = location[b]
        location[max(a, b)] = min(a, b)
    for i in range(len(location)):
        j = i
        while location[j] != j:
            j = location[j]
        location[i] = j
    faces = location[faces]
    faces = faces[np.all(faces != np.roll(faces, 1, axis=1), axis=1)]
    _, inverse, counts = np.unique(np.sort(faces, axis=1), axis=0, return_inverse=True, return_counts=True)
    faces = faces[counts[inverse] == 1]
    clean = tm.Trimesh(vertices, faces, process=False)
    clean.remove_unreferenced_vertices()
    before = len(clean.faces)
    assert clean.fill_holes() and len(clean.faces) == before + 1
    assert clean.is_volume and len(clean.split()) == 1
    print(f"Original {raw.volume:.6f} mm³, repaired {clean.volume:.6f} mm³")
    return clean


def rounded_box(x0, y0, x1, y1, radius):
    return box(x0 + radius, y0 + radius, x1 - radius, y1 - radius).buffer(radius, quad_segs=16)


def band(points, width):
    return LineString(points).buffer(width / 2, quad_segs=16)


def openings():
    # The long side ribs and the vented front/rear skate beds sit outside this envelope.
    left = [(14.5, 28.7), (11.8, 35), (9.8, 46), (9.5, 59), (9.9, 72), (11.6, 82), (13.6, 88)]
    front = [(17, 86.2), (21, 84.9), (27, 83.6), (33.6, 83.6), (39.6, 84.9), (43.6, 86.2)]
    rear = [(42, 27), (37.5, 25.8), (23.1, 25.8), (18.6, 27)]
    boundary = Polygon(left + front + [(60.60878 - x, y) for x, y in reversed(left)] + rear)
    support = [
        # One continuous X, connected through the optical mount and into the perimeter.
        band([(10.0, 87.8), (30.3, 58.2), (51, 31.5)], 4.2),
        band([(51.0, 87.8), (30.3, 58.2), (9.6, 29.2)], 4.2),
        band([(30.3, 53.0), (30.3, 24)], 3.4),
        rounded_box(23.6, 48.5, 37, 69, 4.2),
        # Mode-button opening and its adjacent guides share the upper-left X leg.
        Point(22.7, 75.15).buffer(4.65, quad_segs=20),
        rounded_box(16.0, 66.1, 27.0, 73.4, 1.6),
        # Switch, PCB supports and the two raised pads on either side of the sensor.
        rounded_box(16.2, 53.6, 23.5, 63.4, 1.3),
        rounded_box(37.1, 53.6, 43.9, 63.4, 1.3),
        Point(19.3, 52.75).buffer(2.7, quad_segs=16),
        Point(40.0, 64.65).buffer(2.75, quad_segs=16),
        band([(9, 59.4), (19.5, 58.5), (26, 57.9)], 3.2),
        band([(34.7, 58.0), (41.0, 58.5), (51.6, 59.4)], 3.2),
        band([(38, 86), (38.0, 82.4), (40.1, 77.1)], 4.25),
        # Lower PCB pads and locating rails tie into the X and the skate bed.
        Point(15.35, 30.2).buffer(3.4, quad_segs=16),
        Point(46.05, 37.23).buffer(3.55, quad_segs=16),
        band([(12.4, 27), (15.3, 30.2), (18.35, 35.8)], 4.3),
        band([(18.35, 32.5), (18.35, 38.8)], 3.0),
        band([(42.34, 32.5), (42.34, 39.0)], 3.0),
        band([(41.5, 42.5), (46.05, 37.23), (51.4, 36.5)], 3.5),
    ]
    raw = boundary.difference(unary_union(support))
    opened = raw.buffer(-FILLET, quad_segs=20).buffer(FILLET, quad_segs=20)
    polys = [polygon.simplify(.012, preserve_topology=True) for polygon in opened.geoms if polygon.area >= 20]
    return sorted(polys, key=lambda polygon: (-polygon.centroid.y, polygon.centroid.x))


def to_manifold(mesh):
    result = mf.Manifold(mf.Mesh64(mesh.vertices.astype(np.float64), mesh.faces.astype(np.uint64)))
    assert result.status() == mf.Error.NoError, result.status()
    return result


def verify_stl(path, reference, cutters, expected_volume):
    mesh = tm.load_mesh(path)
    assert mesh.is_volume and len(mesh.split()) == 1
    assert mesh.euler_number == reference.euler_number - 2 * len(cutters)
    assert np.max(abs(mesh.bounds - reference.bounds)) < 0.001
    assert abs(mesh.volume - expected_volume) < 0.01
    print("Verified export", mesh.bounds, mesh.euler_number, mesh.volume, len(mesh.faces))
    return mesh


def plot(mesh, polygons):
    fig, ax = plt.subplots(figsize=(7, 9), layout="constrained")
    triangles = mesh.triangles
    order = np.argsort(triangles[:, :, 2].mean(axis=1))
    faces = PolyCollection(triangles[order, :, :2], linewidth=0)
    faces.set_array(triangles[order, :, 2].mean(axis=1))
    faces.set_clim(0, 5)
    ax.add_collection(faces)
    for i, polygon in enumerate(polygons, 1):
        x, y = polygon.exterior.xy
        ax.fill(x, y, color="white", alpha=.8)
        ax.plot(x, y, color="crimson", lw=1)
        ax.text(*polygon.representative_point().coords[0], str(i), color="crimson", ha="center", va="center")
    ax.set(xlim=(-1, 62), ylim=(-1, 114), aspect="equal", xticks=np.arange(0, 63, 5), yticks=np.arange(0, 114, 5))
    ax.grid(alpha=0.45)
    fig.savefig("work/design-map.png", dpi=130)


def main():
    source = repair_source()
    polygons = openings()
    plot(source, polygons)
    original = to_manifold(source)
    cutters = []
    for polygon in polygons:
        assert not polygon.interiors
        prism = tm.creation.extrude_polygon(polygon, 25, engine="earcut")
        prism.apply_translation([0, 0, -2])
        cutter = to_manifold(prism)
        cutters.append(cutter)
        removed = (original ^ cutter).volume()
        print(f"Window {len(cutters)} area {polygon.area:.1f} mm², removed {removed:.2f} mm³")
    result = mf.Manifold.batch_boolean([original, *cutters], mf.OpType.Subtract)
    assert result.status() == mf.Error.NoError and len(result.decompose()) == 1
    data = result.to_mesh64()
    mesh = tm.Trimesh(data.vert_properties[:, :3], data.tri_verts, process=False)
    assert mesh.is_volume
    mesh.export(OUT)
    output = verify_stl(OUT, source, cutters, result.volume())
    print(f"Removed {source.volume-output.volume:.3f} mm³ ({100 * (source.volume-output.volume)/source.volume:.3f}%)")


if __name__ == "__main__":
    main()
