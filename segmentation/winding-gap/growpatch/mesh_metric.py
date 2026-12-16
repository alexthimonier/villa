"""Area-weighted nearest-surface checks for gridded TIFXYZ meshes in level-zero XYZ.

Inputs are H x W x 3 arrays in the same scan frame. A vertex is present only
when every coordinate is finite and nonnegative. Only complete quads define
surface area. Every positive-area patch triangle is retained, including those
outside the reference footprint. Its centroid is compared to the full triangle
union of each reference. This samples the one-sided distance field at one point
per triangle, not the integrated pointwise error or unique newly covered area.
"""
import ctypes as ct
from functools import lru_cache
from pathlib import Path
import sys
import weakref

import numpy as np


@lru_cache(maxsize=1)
def _load():
    path = Path(__file__).with_name("mesh_nearest" + (".dylib" if sys.platform == "darwin" else ".so"))
    if not path.is_file():
        raise FileNotFoundError("Run python3 -B build_metric.py in the metric source directory")
    lib = ct.CDLL(str(path))
    ptr = ct.c_void_p
    lib.nearest_new.argtypes = [ct.c_int, ptr, ptr]
    lib.nearest_new.restype = ptr
    lib.nearest_delete.argtypes = [ptr]
    lib.nearest_delete.restype = None
    lib.nearest_query.argtypes = [ptr, ct.c_size_t, ptr, ptr, ptr]
    lib.nearest_query.restype = None
    return lib


def _quads(mesh, diagonal, max_edge=None, topology=False):
    x = np.asarray(mesh, dtype=np.float64)
    if x.ndim != 3 or x.shape[-1] != 3:
        raise ValueError("Expected H x W x 3 level-zero XYZ")
    if diagonal not in ("ac", "bd"):
        raise ValueError("diagonal must be ac or bd")
    valid = (np.isfinite(x) & (x >= 0)).all(axis=2)
    if (x[valid] > 1e10).any():
        raise ValueError("Implausible XYZ coordinate")
    v = valid.astype("u1")
    n = v[:-1, :-1] + v[:-1, 1:] + v[1:, 1:] + v[1:, :-1]
    full = n == 4
    before = int(full.sum())
    r, c = np.nonzero(full)
    q = np.stack((x[r, c], x[r, c+1], x[r+1, c+1], x[r+1, c]), axis=1)
    lengths = np.linalg.norm(q - np.roll(q, 1, axis=1), axis=2)
    longest = lengths.max(axis=1)
    if max_edge is not None:
        if not (np.isfinite(max_edge) and max_edge > 0):
            raise ValueError("Invalid reference edge cap")
        keep = longest <= max_edge
        full[r[~keep], c[~keep]] = False
        q, r, c = q[keep], r[keep], c[keep]
    stats = dict(vertices=int(valid.sum()), valid_quads=int(len(q)),
                 partial_quads=int(((n > 0) & (n < 4)).sum()),
                 three_vertex_quads=int((n == 3).sum()),
                 filtered_quads=before-len(q), over40_quads=int((longest > 40).sum()))
    triangles = ((0, 1, 2), (0, 2, 3)) if diagonal == "ac" else ((0, 1, 3), (1, 2, 3))
    faces = np.ascontiguousarray(q[:, triangles, :].reshape(-1, 3, 3))
    if not topology:
        return faces, stats
    padded = np.pad(full, 1)
    edge = (~padded[r, c+1], ~padded[r+1, c+2], ~padded[r+2, c+1], ~padded[r+1, c], False)
    incidence = np.zeros_like(v)
    for dy, dx in ((0, 0), (0, 1), (1, 1), (1, 0)):
        incidence[r+dy, c+dx] += 1
    exterior = np.stack((incidence[r,c],incidence[r,c+1],incidence[r+1,c+1],incidence[r+1,c]), axis=1) < 4
    boundary = np.zeros((len(q), 2), dtype="u1")
    sides = ((0, 1, 4), (4, 2, 3)) if diagonal == "ac" else ((0, 4, 3), (1, 2, 4))
    for j in range(2):
        for k in range(3):
            boundary[:, j] |= np.asarray(edge[sides[j][k]], dtype="u1") << k
            boundary[:, j] |= exterior[:, triangles[j][k]].astype("u1") << (k + 3)
    return faces, stats, boundary.ravel()


class _Index:
    def __init__(self, mesh, diagonal, max_edge):
        faces, self.stats, flags = _quads(mesh, diagonal, max_edge, True)
        if not 0 < len(faces) < 2**31:
            raise ValueError("Reference must contain at least one complete quad and fit int32")
        self.lib = _load()
        self.id = self.lib.nearest_new(len(faces), faces.ctypes.data, flags.ctypes.data)
        if not self.id:
            raise MemoryError("Could not index reference triangles")
        self.finalizer = weakref.finalize(self, self.lib.nearest_delete, self.id)

    def query(self, xyz):
        d = np.empty(len(xyz), dtype="f8")
        edge = np.empty(len(xyz), dtype="u1")
        self.lib.nearest_query(self.id, len(xyz), xyz.ctypes.data, d.ctypes.data, edge.ctypes.data)
        return d, edge.astype(bool)


class Reference:
    """Reusable index. The input order is (hidden target, first boundary, second boundary)."""
    def __init__(self, target, first, second, diagonal="ac", max_ref_edge=None):
        self.diagonal = diagonal
        self._indices = tuple(_Index(m, diagonal, max_ref_edge) for m in (target, first, second))
        self.reference_stats = tuple(i.stats.copy() for i in self._indices)

    def query(self, points):
        """Return Nx3 distances and Nx3 exterior masks in target, first, second order."""
        xyz = np.ascontiguousarray(points, dtype="f8")
        if xyz.ndim != 2 or xyz.shape[1] != 3 or not np.isfinite(xyz).all() or (abs(xyz)>1e10).any():
            raise ValueError("Expected N x 3 finite scan coordinates")
        results = [i.query(xyz) for i in self._indices]
        return tuple(np.column_stack(parts) for parts in zip(*results))

    def distances(self, points):
        return self.query(points)[0]

    def score(self, patch, um=9.362):
        """Score every positive-area complete triangle. Areas are in mm², distances in voxels.

        near3 includes target ties, target3 requires the target to be the strict nearest.
        wrong is a geometric proxy meaning at least one neighboring mesh is closer.
        Flags can overlap. A zero-area patch has zero area and null distance/fraction fields.
        """
        if not (np.isfinite(um) and um > 0):
            raise ValueError("um must be positive and finite")
        faces, stats = _quads(patch, self.diagonal)
        a,b,c = np.moveaxis(faces, 1, 0)
        normals = np.cross(b-a, c-a)
        n = normals.reshape(-1,2,3)
        stats["opposing_quads"] = int(((n[:,0] * n[:,1]).sum(axis=1) <= 0).sum())
        areas = 0.5 * np.linalg.norm(normals, axis=1) * (um/1000.)**2
        keep = areas > 0
        xyz = faces[keep].mean(axis=1)
        w = areas[keep]
        stats["triangles"] = int(len(w))
        stats["degenerate_triangles"] = int((~keep).sum())
        dist, exterior = self.query(xyz)
        d = dist[:,0]
        dn = dist[:,1:].min(axis=1)
        win = d < dn - 1.e-9
        lose = dn < d - 1.e-9
        near = d <= 3. + 1.e-9
        far = d > 8. + 1.e-9
        boundary = exterior[:,0]
        tests = dict(near3=near, far8=far, wrong=lose, tie=~(win|lose),
                     target=win, target3=near & win, boundary=boundary,
                     interior_target3=near & win & ~boundary,
                     near_neighbor3=lose & (dn <= 3.+1.e-9),
                     far8_and_wrong=lose & far)
        area = float(w.sum())
        stats["area_mm2"] = area
        for key, mask in tests.items():
            value = float(w[mask].sum())
            stats[key+"_mm2"] = value
            stats[key+"_fraction"] = value/area if area else None
        stats["mae"] = stats["p95"] = stats["max_distance"] = None
        if area:
            stats["mae"] = float(np.dot(d, w)/area)
            order = np.argsort(d)
            index = np.searchsorted(np.cumsum(w[order]), 0.95 * area)
            stats["p95"] = float(d[order[min(index, len(w)-1)]])
            stats["max_distance"] = float(d.max())
        return stats
