"""Small deterministic tests, including a brute-force NumPy reference implementation."""
from pathlib import Path
import json
import unittest

import numpy as np

from mesh_metric import Reference


def plane(z, x=(2.,12.), y=(2.,12.)):
    X, Y = np.meshgrid(np.array(x, dtype=float), np.array(y, dtype=float))
    return np.stack((X,Y,np.full_like(X,z)),axis=2)


def brute(mesh, points, diagonal):
    """Enumerate all triangle vertices, projected segments and interior projections."""
    candidates=[]
    for r in range(mesh.shape[0]-1):
        for c in range(mesh.shape[1]-1):
            q=mesh[(r,r,r+1,r+1),(c,c+1,c+1,c)]
            if not ((q>=0) & np.isfinite(q)).all():
                continue
            faces=[[0,1,2],[0,2,3]] if diagonal=="ac" else [[0,1,3],[1,2,3]]
            for a,b,c0 in q[faces]:
                mat=np.array([b-a,c0-a]).T
                uv,_,rank,_=np.linalg.lstsq(mat,(points-a).T,rcond=None)
                if rank==2:
                    inside=(uv>=0).all(axis=0)&(uv.sum(axis=0)<=1.)
                    errors=np.linalg.norm(points-a-uv.T@mat.T,axis=1)
                    candidates.append(np.where(inside,errors,np.inf))
                for u,v in [(a,b),(b,c0),(c0,a)]:
                    candidates.append(np.linalg.norm(points-u,axis=1))
                    d=v-u
                    if d@d>0:
                        t=(points-u)@d/(d@d)
                        valid=(0.<=t)&(t<=1.)
                        candidates.append(np.where(valid,np.linalg.norm(points-u-t[:,None]*d,axis=1),np.inf))
    return np.min(candidates,axis=0)


class MetricTests(unittest.TestCase):
    def setUp(self):
        self.ref = Reference(plane(10),plane(0),plane(20))

    def test_exact_plane_edges_and_corner(self):
        d, edge = self.ref.query([[7,7,10], [4,6,11.5], [15,8,14], [15,16,10], [2,2,10]])
        np.testing.assert_allclose(d[:,0],[0.,1.5,5.,5.,0.],atol=1.e-12)
        np.testing.assert_array_equal(edge[:,0],[False,False,True,True,True])

    def test_no_false_boundary_on_internal_edges(self):
        g=plane(10,[0,10,20],[0,10,20])
        ref=Reference(g,g,g)
        _,edges=ref.query([[10,10,12],[10,12,10],[3,10,11],[10,20,10]])
        np.testing.assert_array_equal(edges[:,0],[False,False,False,True])

    def test_area_weights_and_thresholds(self):
        # Two disconnected quads with area 10 and 90. Missing intervening
        # vertices cannot be used to fabricate triangles across the gap.
        patch=np.concatenate([plane(10,[2,3]),np.full((2,1,3),-1.),plane(19,[3,12])],axis=1)
        s=self.ref.score(patch,um=100.)
        self.assertEqual(s["vertices"],8)
        self.assertEqual(s["valid_quads"],2)
        self.assertEqual(s["partial_quads"],2)
        self.assertEqual(s["triangles"],4)
        self.assertAlmostEqual(s["area_mm2"],1.)
        self.assertAlmostEqual(s["near3_mm2"],.1)
        self.assertAlmostEqual(s["target3_fraction"],.1)
        self.assertAlmostEqual(s["far8_fraction"],.9)
        self.assertAlmostEqual(s["wrong_fraction"],.9)
        self.assertAlmostEqual(s["near_neighbor3_fraction"],.9)
        self.assertAlmostEqual(s["mae"],8.1)
        self.assertAlmostEqual(s["p95"],9.)
        self.assertEqual(self.ref.score(plane(13))["near3_fraction"],1.)
        self.assertEqual(self.ref.score(plane(18))["far8_fraction"],0.)
        self.assertEqual(self.ref.score(plane(15))["tie_fraction"],1.)
        self.assertEqual(self.ref.score(plane(15))["wrong_fraction"],0.)

    def test_outside_footprint_retained(self):
        # Mirror a hole or boundary miss with distances well above the ray length.
        s=self.ref.score(plane(10,x=(1012,1022)))
        self.assertEqual(s["far8_fraction"],1.)
        self.assertEqual(s["target_fraction"],1.)
        self.assertEqual(s["interior_target3_fraction"],0.)
        self.assertEqual(s["boundary_fraction"],1.)
        self.assertAlmostEqual(s["mae"],1005.)
        self.assertEqual(s["triangles"],2)
        self.assertAlmostEqual(s["area_mm2"],100*.009362**2)

    def test_rotation_and_unrelated_indexing(self):
        rng=np.random.default_rng(42)
        Q,_=np.linalg.qr(rng.normal(size=(3,3)))
        move=lambda x: x@Q + [300,200,600]
        patch=move(plane(11.25,x=(3,6,7,8,9),y=(8,4,3))).transpose(1,0,2)
        for diagonal in ("ac","bd"):
            r=Reference(move(plane(10)),move(plane(0)),move(plane(20)),diagonal)
            s=r.score(patch,um=10.)
            self.assertEqual(s["triangles"],16)
            self.assertAlmostEqual(s["mae"],1.25)
            self.assertAlmostEqual(s["p95"],1.25)
            self.assertAlmostEqual(s["target3_mm2"],30*.01**2)

    def test_branch_and_bound_matches_brute_force(self):
        rng=np.random.default_rng(718)
        x=plane(30,np.arange(7,84,7),np.arange(10,90,10))
        x+=rng.normal(0,4,x.shape)
        x[2,3]=-1.
        x[5,9]=np.nan
        x[1,8]=x[1,7]  # coincident vertices
        points=rng.uniform([0,0,0],[90,90,60],size=(200,3))
        for diagonal in ("ac","bd"):
            ref=Reference(x,x,x,diagonal)
            ref_d=brute(x,points,diagonal)
            got=ref.distances(points)
            np.testing.assert_allclose(got,np.tile(ref_d[:,None],(1,3)),atol=1e-10,rtol=1e-11)

    def test_diagonal_change_on_warped_quad(self):
        g=plane(10)
        g[1,1,2]=16
        d=[Reference(g,g,g,diag).distances([[7.,7.,13.]])[0,0] for diag in ("ac","bd")]
        self.assertAlmostEqual(d[0],0.)
        self.assertGreater(d[1],1.)

    def test_empty_and_malformed(self):
        for patch in (np.full((2,2,3),-1.),np.empty((0,0,3)),np.zeros((2,2,3))):
            s=self.ref.score(patch)
            self.assertEqual(s["area_mm2"],0.)
            self.assertEqual(s["target3_mm2"],0.)
            self.assertIsNone(s["near3_fraction"])
            self.assertIsNone(s["mae"])
            json.dumps(s,allow_nan=False)
        with self.assertRaises(ValueError):
            Reference(plane(10),plane(5),np.full((2,2,3),np.nan))
        with self.assertRaises(ValueError):
            self.ref.distances([[1,np.nan,3]])
        with self.assertRaises(ValueError):
            self.ref.score(np.zeros((12,3)))
        with self.assertRaises(ValueError):
            self.ref.score(plane(10),um=-1)

    def test_mask_and_long_edges(self):
        g=plane(10,x=(1,3,200),y=(2,12))
        alt=Reference(g,g,g,max_ref_edge=40)
        self.assertEqual(alt.reference_stats[0]["filtered_quads"],1)
        self.assertEqual(alt.distances([[100,6,10]])[0,0],97)
        self.assertEqual(alt.score(g)["over40_quads"],1)
        self.assertEqual(alt.score(g)["valid_quads"],2)
        g[0,1]=-1
        self.assertEqual(self.ref.score(g)["three_vertex_quads"],2)

    def test_missing_interior_quad(self):
        g=plane(10,x=range(5),y=range(5))
        g[2,2]=-1.
        for diagonal in ("ac","bd"):
            ref=Reference(g,g,g,diagonal)
            d,edge=ref.query([[2,2,10]])
            self.assertAlmostEqual(d[0,0],1.)
            self.assertTrue(edge[0,0])

    def test_duplicate_vertices_no_triangle_area(self):
        g=plane(10)
        g[1,0]=g[0,0]
        self.assertEqual(self.ref.score(g)["degenerate_triangles"],1)
        self.assertEqual(self.ref.score(g)["triangles"],1)
        point_mesh=np.full((2,2,3),10.)
        self.assertEqual(Reference(point_mesh,point_mesh,point_mesh).distances([[13,14,10]])[0,0],5.)


if __name__=="__main__":
    unittest.main()
