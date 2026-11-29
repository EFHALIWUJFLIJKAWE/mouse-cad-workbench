import numpy as np
from shapely.geometry import Point, box
from shapely.ops import unary_union
import trimesh as tm

from lighten import repair_source, to_manifold
from skeleton import CENTER, OUT, PCB_SCREWS, SHELL_SCREWS, layout, mirror, prism


source = repair_source()
result = tm.load_mesh(OUT)
assert result.is_volume and result.is_winding_consistent and len(result.split()) == 1
assert np.max(abs(result.bounds[:, :2]-source.bounds[:, :2])) < 0.0001
before, after = to_manifold(source), to_manifold(result)

data = np.load("work/source-heights.npz")
windows, pads = layout(source, data["x"], data["y"], data["low"])
pattern = unary_union(windows)
mirror_error = pattern.symmetric_difference(mirror(pattern)).area
assert len(windows) == 12 and mirror_error < 1e-7
for patch, label in zip(pads, ["rear", "front"]):
    # The full pad relief and its original hole profiles must agree below the base.
    collar = prism(patch.buffer(.32), -.1, .565)
    old = before ^ collar
    new = after ^ collar
    residual = (old-new).volume()+(new-old).volume()
    print(f"{label} pad underside mismatch: {residual:.8f} mm³")
    assert residual < .001

for points, radius, label in [(SHELL_SCREWS, 2.48, "shell"), (PCB_SCREWS, 1.30, "PCB")]:
    for xy in points:
        fixture = prism(Point(*xy).buffer(radius, quad_segs=20), 1.7, 8)
        old = before ^ fixture
        new = after ^ fixture
        residual = (old-new).volume()+(new-old).volume()
        print(f"{label} screw column {xy}: {new.volume():.3f} mm³, mismatch {residual:.8f} mm³")
        assert new.volume() > 3 and residual < .001

for guard, depth, name in [
    (box(25, 86.1, 36.7, 97.5), 2.65, "front tray tower"),
    (box(25, 49.7, 35, 66.9), 1.1, "sensor seat"),
    (box(20.0, 72.5, 25.3, 77.6), 1.1, "mode button seat"),
]:
    clip = prism(guard, depth)
    residual = (after ^ clip).volume()
    print(f"{name} remaining over its floor: {residual:.8f} mm³")
    assert residual < .01

print(f"Windows {len(windows)} projected area {pattern.area:.2f} mm², mirror difference {mirror_error:.10f} mm²")
print(f"Volume {result.volume:.6f} mm³, removed {100*(1-result.volume/source.volume):.4f}%, one watertight body")
