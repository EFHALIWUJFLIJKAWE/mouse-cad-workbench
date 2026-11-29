import sys
from pathlib import Path

import manifold3d as mf
import matplotlib.pyplot as plt
import numpy as np
import trimesh as tm

SRC = Path("inputs/VY1PRO-INTERNET_BAR_BOTTOM_3395.stl")


def edges(mesh):
    counts = np.bincount(mesh.edges_unique_inverse)
    return {int(k): int(v) for k, v in zip(*np.unique(counts, return_counts=True))}, mesh.edges_unique[counts != 2]


def main():
    mesh = tm.load_mesh(SRC)
    print("initial", edges(mesh)[0])
    for tolerance in [1e-8, 1e-7, 1e-6, 1e-5]:
        clean = mesh.copy()
        clean.update_faces(clean.nondegenerate_faces(height=tolerance) & clean.unique_faces())
        clean.remove_unreferenced_vertices()
        stats, invalid = edges(clean)
        print(tolerance, len(clean.faces), stats)
        if len(invalid) < 35:
            print(np.round(clean.vertices[invalid], 7))
        exact = mf.Manifold(mf.Mesh64(vert_properties=clean.vertices.astype(np.float64), tri_verts=clean.faces.astype(np.uint64)))
        print("manifold", exact.status(), exact.num_tri())
    print("v", mesh.volume)
    tr = mesh.triangles
    fig, axs = plt.subplots(1, 2, figsize=(12, 11), layout="constrained")
    for ax, zlow, zhigh in [(axs[0], 0, 30), (axs[1], 1.5, 30)]:
        layer = tr[(tr[:, :, 2].max(axis=1) >= zlow) & (tr[:, :, 2].min(axis=1) < zhigh)]
        meet = np.argsort(layer[:, :, 2].mean(axis=1))
        from matplotlib.collections import PolyCollection
        faces = PolyCollection(layer[meet, :, :2], linewidth=0)
        faces.set_array(layer[meet, :, 2].mean(axis=1))
        faces.set_clim(0, 5)
        ax.add_collection(faces)
        ax.set(xlim=(-1, 62), ylim=(-1, 114), aspect="equal", xticks=np.arange(0, 63, 5), yticks=np.arange(0, 114, 5))
        ax.grid(alpha=0.5)
    fig.savefig("work/source-map.png", dpi=150)


if __name__ == "__main__":
    main()
