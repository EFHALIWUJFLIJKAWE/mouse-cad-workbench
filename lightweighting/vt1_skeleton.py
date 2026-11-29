from pathlib import Path

import manifold3d as mf
import numpy as np
from scipy.interpolate import PchipInterpolator
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union
import trimesh as tm

from lighten import plot,to_manifold
from skeleton import CENTER, SHELL_SCREWS, above_surface, ceiling_grid, footprint, milling_boundary, mirror, prism

OUT = Path("outputs/VT1-SKELETON.stl")
DOCK_SCREWS = [(18.54,39.97),(42.07,39.97)]
PCB_SCREWS = [(19.30,64.93),(40.57,98.21),*DOCK_SCREWS]


def profile(x,y,low,pads):
    side_y=np.arange(22,102,2)
    side_x=[]
    for y0 in side_y:
        points=np.flatnonzero(np.isfinite(low[np.abs(y-y0).argmin()]))
        side_x.append(max(x[points[0]], 2*CENTER-x[points[-1]])+2.65)
    stable=(side_y<63)|(side_y>69)
    repeat=np.arange(22,100.01,.25)
    left=list(zip(PchipInterpolator(side_y[stable], np.array(side_x)[stable])(repeat),repeat))
    outline=Polygon([(4.5,17),(CENTER,15),(2*CENTER-4.5,17)]
                    +[(2*CENTER-a,b) for a,b in left]
                    +[(2*CENTER-8,101),(CENTER,103),(8,101)]+list(reversed(left)))
    rail=box(17.65,12,19.65,108)
    rails=[rail,mirror(rail)]
    beams=[box(0,y0-.85,2*CENTER,y0+.85) for y0 in (39.97,69.35,87.2)]
    reserves=[p.buffer(.72) for p in pads]
    reserves += [Point(*xy).buffer(2.0) for xy in PCB_SCREWS]
    reserves += [Point(*xy).buffer(3.0) for xy in SHELL_SCREWS]
    reserves += [box(39.7,97.45,43.1,98.9)]
    reserves += [mirror(p) for p in reserves]
    cut=outline.difference(unary_union(rails+beams+reserves))
    rounded=cut.buffer(-.73,quad_segs=14).buffer(.73,quad_segs=14)
    exact=[]
    for p in rounded.geoms:
        if p.area<10:
            continue
        p=p.simplify(.013,preserve_topology=True)
        if p.bounds[2]<CENTER:
            exact.extend([p,mirror(p)])
        elif p.bounds[0]<CENTER:
            half=p.intersection(box(-1,0,CENTER,114))
            exact.append(half.union(mirror(half)).simplify(.00001))
    assert len(exact)==12 and all(p.is_valid and not p.interiors for p in exact)
    assert unary_union(exact).symmetric_difference(mirror(unary_union(exact))).area<1e-7
    assert min(p.distance(pad) for p in exact for pad in pads)>.63
    return exact, rails, beams


def make():
    source=tm.load_mesh("work/vt1-repaired.stl")
    assert source.is_volume
    original=to_manifold(source)
    data=np.load("work/vt1-heights.npz")
    x,y,low,high=[data[k] for k in ("x","y","low","high")]
    # The VY1 and VT1 use the same outside skate-recess profile. The VT1 hex
    # cells have a mix of blind and open depths, so keep the full pad boundary.
    pads=footprint(tm.load_mesh("work/repaired-source.stl"))
    windows,rails,beams=profile(x,y,low,pads)
    plot(source,windows)
    apertures = [prism(p) for p in windows]
    result=mf.Manifold.batch_boolean([original,*apertures],mf.OpType.Subtract)
    print("After windows",result.volume(),flush=True)

    shell_guards=[Point(*xy).buffer(2.53,quad_segs=24) for xy in SHELL_SCREWS]
    pcb_guards=[Point(*xy).buffer(1.54 if xy in DOCK_SCREWS else 1.38,quad_segs=24)
                for xy in PCB_SCREWS]
    guard=unary_union(shell_guards+pcb_guards)
    pad_keep=unary_union(pads).buffer(.22)
    domain=milling_boundary(x,y,low).difference(guard.union(pad_keep))
    grid_x,grid_y,ceiling=ceiling_grid(x,y,low,high,pads)
    xx,yy=np.meshgrid(grid_x,grid_y)
    taper=np.clip(np.minimum.reduce([xx-17,43.61-xx,yy-48.8,83.8-yy])/1.3,0,1)
    ceiling -= np.maximum(ceiling-.697,0)*taper
    result = result-(above_surface(grid_x,grid_y,ceiling)^prism(domain))
    # The blind hex cells are capped around Z=1.15. Level only the old ribs above them.
    pad_ribs=unary_union(pads).difference(guard)
    result=mf.Manifold.batch_boolean([result,*[prism(p,1.17) for p in pad_ribs.geoms]],mf.OpType.Subtract)

    dock=box(16.72,22.50,43.89,49.08)
    dock_cut=dock.difference(guard)
    result=result-prism(dock_cut,.685)
    backbone=unary_union(rails+[beams[0]]).intersection(box(16.65,21.80,43.96,50.0))
    posts=[prism(Point(*xy).buffer(1.37,quad_segs=28),.35,4.51) for xy in DOCK_SCREWS]
    result=mf.Manifold.batch_boolean([result,prism(backbone,.123,.787),*posts],mf.OpType.Add)
    result=mf.Manifold.batch_boolean([result,*apertures],mf.OpType.Subtract)

    nose=box(16.75,106,24.5,111.85)
    result=result-prism(nose,2)-prism(mirror(nose),2)
    side=box(-1,63.75,6.35,69.3)
    clip=above_surface(np.array([-1.,62.]),np.array([63.73,69.32]),np.array([[4.065,4.065],[3.895,3.895]]))
    result=result-(clip^prism(side))-(clip^prism(mirror(side)))
    assert result.status()==mf.Error.NoError
    components=result.decompose()
    print("Final components",[(p.volume(),p.num_tri()) for p in components],flush=True)
    keep=max(components,key=lambda p:p.volume())
    for p in components:
        assert p is keep or p.volume()<.005
    t=keep.to_mesh64()
    out=tm.Trimesh(t.vert_properties[:,:3],t.tri_verts,process=False)
    assert out.is_volume
    out.export(OUT)
    saved=tm.load_mesh(OUT)
    print("Saved",saved.is_volume,len(saved.split(only_watertight=False)),saved.bounds,
          saved.volume,1-saved.volume/source.volume,flush=True)


if __name__=="__main__":
    make()
