import numpy as np
from shapely.geometry import Point, box
from shapely.ops import unary_union
import trimesh as tm

from lighten import to_manifold
from skeleton import SHELL_SCREWS, footprint, mirror, prism
from vt1_skeleton import OUT, PCB_SCREWS, DOCK_SCREWS, profile

source = tm.load_mesh("work/vt1-repaired.stl")
mesh = tm.load_mesh(OUT)
assert mesh.is_watertight and mesh.is_winding_consistent and mesh.is_volume and len(mesh.split()) == 1
assert np.max(abs(source.bounds[:,:2]-mesh.bounds[:,:2]))<1e-5
original,result = to_manifold(source),to_manifold(mesh)
pads=footprint(tm.load_mesh("work/repaired-source.stl"))
d = np.load("work/vt1-heights.npz")
windows,_,_=profile(d["x"],d["y"],d["low"],pads)
cut=unary_union(windows)
err=cut.symmetric_difference(mirror(cut)).area
assert len(windows)==12 and err<1e-7
assert sum((result ^ prism(poly.buffer(-.12))).volume() for poly in windows)<1e-5

def compare(mask,label):
    a,b=original^mask,result^mask
    diff=(a-b).volume()+(b-a).volume()
    print(label,f"volume {b.volume():.6f} mm³, mismatch {diff:.8f} mm³")
    assert b.volume()>2 and diff<.001

for i,pad in enumerate(pads,1):
    compare(prism(pad.buffer(.12),-.1,1.16),f"Foot pad {i}")
for xy in SHELL_SCREWS:
    compare(prism(Point(*xy).buffer(2.47),1.65,7),f"Shell screw {xy}")
for xy in PCB_SCREWS:
    z0=4.54 if xy in DOCK_SCREWS else 1.7
    compare(prism(Point(*xy).buffer(1.29),z0,10),f"Board screw {xy}")

dock=box(17.0,23,43.6,48.45).difference(unary_union([Point(*xy).buffer(1.7) for xy in DOCK_SCREWS]))
assert (result^prism(dock,1.8)).volume()<.001
print("Main openings",len(windows),"area",round(cut.area,3),"mirror difference",err)
print("Final closed components",len(mesh.split()),"bounds",mesh.extents,"volume",mesh.volume)
print("Repaired source volume",source.volume,"removed percent",100*(1-mesh.volume/source.volume))
