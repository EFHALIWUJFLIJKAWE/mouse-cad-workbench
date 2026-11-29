from pathlib import Path

import manifold3d as mf
import matplotlib.pyplot as plt
import numpy as np
from pymeshfix import MeshFix
from shapely import polygons, union_all
import trimesh as tm

from skeleton_map import raster, X, Y

SOURCE = Path("inputs/VT1-bottom.stl")


def repair():
    raw = tm.load_mesh(SOURCE)
    fixer = MeshFix(raw.vertices, raw.faces)
    fixer.repair(joincomp=False, remove_smallest_components=True)
    clean = tm.Trimesh(fixer.points, fixer.faces, process=False)
    manifold = mf.Manifold(mf.Mesh64(clean.vertices.astype(np.float64), clean.faces.astype(np.uint64)))
    if not clean.is_volume or manifold.status() != mf.Error.NoError or len(clean.split()) != 1:
        raise ValueError("VT1 mesh repair did not produce a single solid")
    print(f"VT1 repaired volume {clean.volume:.6f} mm³")
    return clean


def main():
    repaired = Path("work/vt1-repaired.stl")
    repair().export(repaired)
    src = tm.load_mesh(repaired)
    x,y = X,Y
    low,high = raster(src)
    np.savez("work/vt1-heights.npz",low=low,high=high,x=x,y=y)
    fig, axs = plt.subplots(1,3,figsize=(15,10),layout="constrained")
    for ax,z,name,end in zip(axs,[low,high,high-low],["Outer surface","Inner surface","Z span"],[1.3,5.0,2.4]):
        im=ax.imshow(np.where(np.isfinite(z),z,np.nan),extent=(x.min(),x.max(),y.min(),y.max()),origin="lower",vmin=0,vmax=end)
        ax.set(title=name,xlim=(-1,62),ylim=(-1,114),xticks=np.arange(0,61,5),yticks=np.arange(0,113,5))
        ax.grid(alpha=.3)
        fig.colorbar(im,ax=ax,shrink=.5)
    fig.savefig("work/vt1-height.png",dpi=125)
    tr=src.triangles
    g=(np.max(abs(tr[:,:,2]-.25),axis=1)<.008)&(src.face_normals[:,2]<-.95)
    geom=union_all(polygons(tr[g,:,:2]),grid_size=.0001)
    print("Pads",[(round(p.area,2),p.bounds,len(p.interiors)) for p in geom.geoms if p.area>5])


if __name__ == "__main__":
    main()
