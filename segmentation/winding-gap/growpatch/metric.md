# Distances from a grown patch to three traced surfaces

The module compares a small TIFXYZ patch to a withheld target and two nearby reference meshes. The grids may have different orientations, shapes, origin indices and sampling densities. All XYZ coordinates must refer to the same level-zero volume with isotropic voxels. Read the meshes separately as NumPy arrays of shape H × W × 3.

## Use

Run the following in this directory with Python 3, NumPy and a C++17 compiler. The build uses no external C++ library. The local tests used Apple clang 21 on macOS arm64 with NumPy 2.5.4.

```sh
python3 -B build_metric.py
python3 -B test_mesh_metric.py -v
```

```python
from mesh_metric import Reference

ref = Reference(hidden_xyz, first_xyz, second_xyz, diagonal="ac")
stats = ref.score(grown_xyz, um=9.362)
other = Reference(hidden_xyz, first_xyz, second_xyz, diagonal="bd")
alternative = other.score(grown_xyz, um=9.362)
```

Build one reference index per group and diagonal, then reuse it for every growth arm on the same scan. `ref.distances(points)` returns one row per XYZ point, with three columns ordered as the constructor arguments. `ref.query(points)` also returns a Boolean array of the same dimensions marking closest points on an exterior mesh edge or vertex. `ref.reference_stats` records the size and exclusions for each reference.

## Geometry

1. A vertex is present when the three coordinates are finite and nonnegative. Only quads with four present corners enter the mesh. The counts of present vertices, incomplete quads, three-corner quads and quads with a side longer than 40 voxels are available for inspection. By default the reference includes every complete quad. The optional `max_ref_edge` excludes reference quads whose perimeter contains an edge beyond that bound. The grown patch is always unfiltered.
2. Enumerate the four corners clockwise from the top left as a, b, c and d. Triangulate every complete quad along ac, or along bd in the sensitivity check. Apply the same rule to the grown patch and all three references.
3. For each positive-area triangle on the patch, calculate the Euclidean distance from its centroid to the nearest point of each full reference. The native index uses a hierarchy of bounding boxes and a closed-triangle projection, including the edges and vertices. There is no search radius or maximum distance. Even centroids far beyond the footprint of a trace count. A projection to an exterior edge, including an edge next to a hole, is separately flagged. A reference with no complete quads raises an error.
4. Multiply each triangle's area in voxel² by `(um/1000)²` to obtain mm². The distances are in level-zero voxels. The area-weighted 95th percentile is the smallest observed distance for which the cumulative area reaches 95% of the total. For ties and comparisons with 3 and 8, absolute tolerance is 1e-9 voxel. Zero-area outputs have zero area and null means, percentiles and fractions. Include failed outputs explicitly when aggregating sites.

| Output | Condition at each centroid |
|---|---|
| `area_mm2` | All positive-area complete triangles |
| `near3_mm2` | Target distance at most 3 |
| `target3_mm2` | Target distance at most 3 and strictly less than both neighbor distances |
| `interior_target3_mm2` | Same as target3, excluding projections to the target boundary |
| `far8_mm2` | Target distance above 8 |
| `wrong_mm2` | At least one neighboring reference is strictly closer than the target |
| `near_neighbor3_mm2` | A closer neighbor is also within 3 |
| `boundary_mm2` | Nearest target point on an exterior edge or vertex |
| `tie_mm2` | Target and closest neighbor equidistant within tolerance |
| `mae`, `p95` | Area-weighted mean and 95th percentile of target distance |

Fractions ending in `_fraction` divide by total area, including outlying and boundary samples. The listed flags can overlap. A nearby neighbor is a geometric warning. The closest recorded mesh may be incomplete, disputed or correspond to an adjacent location of a folded sheet. Distances alone cannot establish sheet identity.

The exact calculation is the **point-to-triangle distance at each centroid**. The resulting area estimates use one sample per patch triangle, so an outlying vertex or subtriangle variation can escape the centroid check. The metric is one-sided and sums the area of the estimated patch. Folds, stretching or repeated coverage can inflate the sum. Report the total area and the count of quads with opposed or degenerate triangle normals alongside the area of close agreement. Do not equate this measure with new unique papyrus, readable text or trace quality outside the evaluated sites.

## Checks

The synthetic suite covers an oblique plane with different indices, edges and corners, disconnected components with unequal areas, threshold ties, missing vertices and holes, zero-area output, collapsed and warped triangles, a point 1,000 voxels beyond the reference, and exact comparison with an exhaustive NumPy least-squares search on 200 random points for both diagonals. A separate local self-check on PHerc. 139 w032 rows 110–129, columns 60–79 against w032, w031 and w033 produced 722 triangles, all closest to w032, with a mean distance under 1e-9 voxel. A self-check only verifies indexing and numerical consistency.
