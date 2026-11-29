from pathlib import Path

import manifold3d as mf
import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import distance_transform_edt, gaussian_filter, grey_opening
from shapely import polygons as shapely_polygons, union_all
from shapely.affinity import scale
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union
import trimesh as tm

from lighten import plot, repair_source, to_manifold


OUT = Path("outputs/VY1PRO-INTERNET_BAR_BOTTOM_3395_SKELETON.stl")
CENTER = 30.3044
SHELL_SCREWS = [(8.25, 98.2), (52.35, 98.2), (8.25, 26.1), (52.35, 26.1), (30.3044, 10.1)]
PCB_SCREWS = [(19.3, 52.75), (40.0, 64.65), (15.35, 30.2), (46.05, 37.23), (40.57, 98.21)]


def mirror(shape):
    return scale(shape, xfact=-1, origin=(CENTER, 0))


def prism(polygon, z0=-2, z1=25):
    mesh = tm.creation.extrude_polygon(polygon, z1-z0, engine="earcut")
    return to_manifold(mesh.apply_translation([0, 0, z0]))


def footprint(source):
    tri = source.triangles
    base = (np.max(abs(tri[:, :, 2]-.25), axis=1) < .008) & (source.face_normals[:, 2] < -.95)
    geometry = union_all(shapely_polygons(tri[base, :, :2]), grid_size=.0001)
    pads = sorted((p for p in geometry.geoms if p.area > 50), key=lambda p: p.centroid.y)
    assert len(pads) == 2 and [len(p.interiors) for p in pads] == [33, 23]
    return [Polygon(p.exterior).simplify(.012, preserve_topology=True) for p in pads]


def layout(source, x, y, low):
    side_y = np.arange(22, 102, 2)
    side_x = []
    for height in side_y:
        mask = np.flatnonzero(np.isfinite(low[np.abs(y-height).argmin()]))
        side_x.append(max(x[mask[0]], 2*CENTER-x[mask[-1]])+2.65)
    regular = (side_y < 63) | (side_y > 69)
    side_x = PchipInterpolator(side_y[regular], np.array(side_x)[regular])(side_y)
    curved_y = np.arange(22, 100.01, .25)
    left = list(zip(PchipInterpolator(side_y, side_x)(curved_y), curved_y))
    boundary = Polygon([(4.5, 17), (CENTER, 15), (2*CENTER-4.5, 17)]
                       + [(2*CENTER-a, b) for a,b in left]
                       + [(2*CENTER-8, 101), (CENTER, 103), (8, 101)]
                       + list(reversed(left)))
    assert boundary.is_valid
    pads = footprint(source)
    reserved = [p.buffer(.63, quad_segs=8) for p in pads]
    reserved.extend(mirror(p) for p in list(reserved))
    for x0,y0 in SHELL_SCREWS:
        reserved.append(Point(x0,y0).buffer(3.0, quad_segs=16))
    for x0,y0 in PCB_SCREWS:
        reserved.append(Point(x0,y0).buffer(1.92, quad_segs=16))
    reserved.extend(mirror(p) for p in list(reserved)[4:])

    # Two longitudinal rails and three crossbars form the large open bays.
    rail = box(17.9, 12, 19.7, 108)
    beams = [rail, mirror(rail)]
    for y0 in (37.2, 52.75, 83.0):
        beams.append(box(0, y0-.85, 2*CENTER, y0+.85))
    tie = box(14.9, 29.55, 20.0, 30.95)
    beams.extend([tie, mirror(tie)])
    # This upper mount sits just outside the rail near the front adhesive land.
    front_tie = box(39.8, 97.5, 42.5, 98.9)
    beams.extend([front_tie, mirror(front_tie)])
    kept = unary_union(reserved + beams)
    raw = boundary.difference(kept)
    rounded = raw.buffer(-.72, quad_segs=14).buffer(.72, quad_segs=14)
    cuts = [p.simplify(.012, preserve_topology=True) for p in rounded.geoms if p.area > 10]
    # Make the boolean outlines exactly mirrored, including their arc tessellation.
    exact = []
    for p in cuts:
        if p.bounds[2] < CENTER:
            exact.extend([p, mirror(p)])
        elif p.bounds[0] < CENTER:
            half = p.intersection(box(-1, 0, CENTER, 114))
            exact.append(half.union(mirror(half)).simplify(.00001))
    assert len(exact) == len(cuts) and all(not p.interiors and p.is_valid for p in exact)
    assert all(p.distance(pad) > .56 for p in exact for pad in pads)
    assert unary_union(exact).symmetric_difference(mirror(unary_union(exact))).area < 1e-7
    return sorted(exact, key=lambda p: (p.centroid.y, p.centroid.x)), pads


def ceiling_grid(x, y, low, high, pads):
    valid = np.isfinite(high)
    nearest = distance_transform_edt(~valid, return_distances=False, return_indices=True)
    high = high[tuple(nearest)]
    low = low[tuple(nearest)]
    j,i = np.mgrid[-14:15,-14:15]
    disk = i*i+j*j <= 14*14
    baseline = grey_opening(high, footprint=disk)
    smooth = gaussian_filter(baseline, sigma=1.3)
    ceiling = smooth+.027
    xx,yy = np.meshgrid(x,y)
    taper = np.clip(np.minimum.reduce([xx-17.0, 43.61-xx, yy-24.3, 83.8-yy])/1.5, 0, 1)
    ceiling -= np.maximum(ceiling-.897,0)*taper
    from shapely import contains_xy
    at_skate = contains_xy(unary_union(pads).buffer(.15),xx,yy)
    ceiling[at_skate] = np.minimum(ceiling[at_skate], 1.148)
    ceiling = np.maximum(ceiling, low+.60)
    return x[::3], y[::3], ceiling[::3,::3]


def above_surface(x, y, z):
    xx, yy = np.meshgrid(x,y)
    lower = np.column_stack((xx.ravel(), yy.ravel(), z.ravel()))
    nx, ny = len(x), len(y)
    index = np.arange(len(lower)).reshape(ny,nx)
    a = index[:-1,:-1].ravel()
    b = index[:-1,1:].ravel()
    c = index[1:,:-1].ravel()
    d = index[1:,1:].ravel()
    floor = np.r_[np.c_[a,c,b], np.c_[b,c,d]]
    rim = np.r_[index[0,:-1], index[:-1,-1], index[-1,:0:-1], index[:0:-1,0]]
    top = lower[rim].copy()
    top[:,2] = 25
    roof = np.arange(len(lower),len(lower)+len(rim))
    center = roof[-1]+1
    next_rim = np.roll(rim,-1)
    next_roof = np.roll(roof,-1)
    sides = np.r_[np.c_[rim,next_rim,roof], np.c_[next_rim,next_roof,roof]]
    cap = np.c_[roof,next_roof,np.full(len(roof),center)]
    verts = np.r_[lower, top, [[x.mean(),y.mean(),25]]]
    return to_manifold(tm.Trimesh(verts, np.r_[floor,sides,cap], process=False))


def milling_boundary(x, y, low):
    limits = []
    for height in np.arange(1,112.01,.5):
        mask = np.flatnonzero(np.isfinite(low[np.abs(y-height).argmin()]))
        if len(mask) > 4:
            limits.append((x[mask[0]], height, x[mask[-1]]))
    outline = Polygon([(a,b) for a,b,_ in limits] + [(c,b) for _,b,c in reversed(limits)])
    return outline.buffer(-1.85, quad_segs=12).simplify(.06)


def model():
    source = repair_source()
    original = to_manifold(source)
    data = np.load("work/source-heights.npz")
    x,y,low,high = [data[key] for key in ("x","y","low","high")]
    cut_polys, pads = layout(source,x,y,low)
    plot(source,cut_polys)
    windows = [prism(p) for p in cut_polys]
    result = mf.Manifold.batch_boolean([original,*windows], mf.OpType.Subtract)
    print("Cut-only volume", result.volume(), "windows", len(windows), "area", sum(p.area for p in cut_polys), flush=True)

    guards = [Point(a,b).buffer(2.52,quad_segs=20) for a,b in SHELL_SCREWS]
    guards.extend(Point(a,b).buffer(1.36,quad_segs=20) for a,b in PCB_SCREWS)
    domain = milling_boundary(x,y,low).difference(unary_union(guards))
    trim = above_surface(*ceiling_grid(x,y,low,high,pads)) ^ prism(domain)
    result = result - trim
    # Flatten integral side clips to the adjoining outer lip height.
    clip_mask = box(-1,63.75,6.35,69.3)
    clip = above_surface(np.array([-1.,62.]), np.array([63.73,69.32]),
                         np.array([[4.065,4.065],[3.895,3.895]]))
    result = result - (clip ^ prism(clip_mask)) - (clip ^ prism(mirror(clip_mask)))
    nose_tab = box(16.75, 106.0, 24.5, 111.85)
    result = result - prism(nose_tab, 2.0) - prism(mirror(nose_tab), 2.0)
    assert result.status() == mf.Error.NoError, result.status()
    pieces = result.decompose()
    print("Pieces", [(round(p.volume(),8),p.num_tri()) for p in pieces], flush=True)
    assert len(pieces) == 1
    mesh_data = result.to_mesh64()
    mesh = tm.Trimesh(mesh_data.vert_properties[:,:3], mesh_data.tri_verts, process=False)
    assert mesh.is_volume
    mesh.export(OUT)
    return source, cut_polys, pads, guards


if __name__ == "__main__":
    source, cuts, pads, guards = model()
    saved = tm.load_mesh(OUT)
    print(f"Output {saved.volume:.4f} mm³, removed {(1-saved.volume/source.volume)*100:.3f}%, bounds {saved.bounds}, Euler {saved.euler_number}", flush=True)
    print("Export", saved.is_volume, "components", len(saved.split(only_watertight=False)), flush=True)
