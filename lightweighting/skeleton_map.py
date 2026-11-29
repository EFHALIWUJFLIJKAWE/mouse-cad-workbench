from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import trimesh as tm

from inspect_mesh import SRC


STEP = 0.13
X = np.arange(-STEP/3, 61+STEP, STEP)
Y = np.arange(-STEP/3, 113+STEP, STEP)


def raster(mesh):
    low = np.full((len(Y), len(X)), np.inf)
    high = np.full_like(low, -np.inf)
    for a, b, c in mesh.triangles:
        u, v = b-a, c-a
        det = u[0]*v[1]-u[1]*v[0]
        if abs(det) < 1e-10:
            continue
        clamp = np.array([a,b,c])
        mins = clamp.min(axis=0)
        maxs = clamp.max(axis=0)
        x0, x1 = np.searchsorted(X, [mins[0], maxs[0]])
        y0, y1 = np.searchsorted(Y, [mins[1], maxs[1]])
        if x1 == x0 or y1 == y0:
            continue
        xx, yy = X[None,x0:x1]-a[0], Y[y0:y1,None]-a[1]
        s = (xx*v[1] - yy*v[0])/det
        t = (yy*u[0] - xx*u[1])/det
        mask = (s >= 0) & (t >= 0) & (s+t <= 1)
        z = a[2] + s*u[2] + t*v[2]
        np.minimum(low[y0:y1,x0:x1], np.where(mask,z,np.inf), out=low[y0:y1,x0:x1])
        np.maximum(high[y0:y1,x0:x1], np.where(mask,z,-np.inf), out=high[y0:y1,x0:x1])
    return low, high


if __name__ == "__main__":
    src = tm.load_mesh(SRC)
    low, high = raster(src)
    np.savez("work/source-heights.npz", low=low, high=high, x=X, y=Y)
    fig, axes = plt.subplots(1, 3, figsize=(16, 10), layout="constrained")
    for ax, z, name, end in zip(axes, [low, high, high-low], ["Outer surface", "Inner surface", "Z span"], [1.3,4.5,2.2]):
        im = ax.imshow(np.where(np.isfinite(z),z,np.nan), extent=(X.min(),X.max(),Y.min(),Y.max()), origin="lower", vmin=0, vmax=end)
        ax.set(title=name,xlim=(-1,62),ylim=(-1,114),xticks=np.arange(0,61,5),yticks=np.arange(0,113,5))
        ax.grid(alpha=0.25)
        fig.colorbar(im,ax=ax,shrink=.5)
    fig.savefig("work/skeleton-heights.png", dpi=125)
