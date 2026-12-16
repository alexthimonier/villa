# PHerc. 139 · Inspecting three withheld windings in CT

How closely can a surface predicted between two windings follow an existing trace? Each row below shows the same patch of level 0 CT sampled on three surfaces. Compare the direction and continuity of the fibres, then open the [w027](w027-preview.png), [w032](w032-preview.png) and [w042](w042-preview.png) plates to see where each surface crosses the scan.

**The w042 crop shows why the full test matters.** The combined model has no errors above eight voxels in this square. The square covers only 361 of 15,092 scored vertices. Across the test window, 3,754 combined estimates exceed eight voxels.

![Three matched CT details per winding, from smoothed m7 through combined CT and m7 to the reprojected withheld trace.](fibres.png)

Each detail uses the central 16 × 16 grid intervals, with one displayed pixel per CT sample in the source PNG. The reference mesh is withheld during prediction and reprojected onto the same rays for comparison. The smoothed baseline uses peak locations in the m7 surface prediction. The combined method uses depth distributions from CT and m7 models together with local m7 evidence. All images show the original CT intensity at the resulting positions.

## Local results and full test coverage

Every arrow compares smoothed m7 with the combined method on matched vertices. The mean is the 3D distance in voxels to the reference at the same grid location. “New” counts vertices where only the combined error exceeded eight voxels.

| Withheld trace | Scored vertices in crop / full test | Crop mean | Crop errors >8 | New in crop | Full test errors >8 |
|---|---:|---:|---:|---:|---:|
| [w027](w027-preview.png) | 1,849 / 16,912 | 2.27 → 1.79 | 23 → 4 | 3 | 668 → 476 |
| [w032](w032-preview.png) | 5,329 / 24,889 | 1.94 → 1.80 | 146 → 100 | 35 | 494 → 407 |
| [w042](w042-preview.png) | 361 / 15,092 | 1.58 → 1.30 | 6 → 0 | 0 | 5,151 → 3,754 |

The [full test results](../reference/scores.csv) include a separate learned m7-only comparator. On w042 it has a lower mean error than the combined model (5.52 versus 6.19 voxels) and fewer errors above eight voxels (3,047 versus 3,754). The comparison with a smoothed peak alone would miss this result. The three tests were held out from fitting the new models. The m7 predictor may have seen these data. Agreement with a trace does not verify the anatomical surface, sheet side or ink.

## Matched surface views and XY sections

Each plate repeats the same 341 × 341 voxel XY section below all three surface views. Cyan marks the first input mesh and amber the second boundary reprojected onto the first mesh's rays. The magenta line follows the surface directly above it. The lines are intersections between triangles and the XY plane. The scale bar applies only to the XY row. Open a preview to compare the three methods. To retain every native sample, regenerate the full plates below.

### w027 between w026 and w028

[![CT and XY comparisons of w027 at z 4574.](w027-preview.png)](w027-preview.png)

### w032 between w031 and w033

[![CT and XY comparisons of w032 at z 4082.](w032-preview.png)](w032-preview.png)

### w042 between w041 and w043

[![CT and XY comparisons of w042 at z 4022.](w042-preview.png)](w042-preview.png)

## Selection and sampling

For each test, the crop is the largest odd square of grid vertices with a usable reference strictly between the two input boundaries. The centre is the first maximum of the chessboard distance transform on that mask. The procedure uses no model error, confidence score or image intensity. The XY centre is the rounded midpoint between the input boundaries at this grid position. The flat views can extend beyond the XY section.

The grid uses the upper-left to lower-right diagonal in each cell. The flat images use 20 linearly spaced samples per grid interval on each axis, including the first endpoint and excluding the last. Within each triangle, the 3D sampling position is linearly interpolated. The CT reader sampled the level 0 scan trilinearly at those positions. Intensities are rounded to the nearest integer on a common 0–255 scale. The full plates retain every sample, using integer pixel replication for enlargement. The previews use area averaging. Physical scale varies with the mesh.

## Regenerate full-resolution plates

From the package root, after the [full evaluation](../README.md#reproduce-training-and-evaluation), run the commands below. Omit the remote sampling step if the six input files already exist. Append `--offline` to the collection command to require a populated native cache.

```sh
python3 -B collect_plates.py --final work/final --cache work/cache --out work/plates-data
python3 -B plates/combined_views.py --inputs work/plates-data --out work/full-plates
```

The [script](combined_views.py) reads the six regenerated files (see [reference hashes](../reference/plates.sha256)) and adds the whole-window comparison from [scores.csv](../reference/scores.csv) when available. Specify `--inputs DIR`, `--out DIR` or `--scores FILE` to change those paths. The [JSON report](combined-views.json) gives the per-crop counts, XYZ centres, panel coordinates and SHA-256 digests. The script draws from stored measurements and requires no inference or volume access. Rendering and compression can differ across OpenCV versions.

Each `native-*.npz` contains five XYZ grids in order of first boundary, smoothed m7, combined, reprojected reference and second boundary. It also stores the centre indices `r,c`, centre voxel `xyz`, XY radius `R` and flat image size `n`. The corresponding `.f32` stores little-endian float32 intensities in row-major order. The first (2R+1)² samples form the XY image. The next three sets of n² samples correspond to grids 1, 2 and 3 using zero-based indices.

[Source volume and mesh identifiers](../reference/sources.json) · [PHerc. 139](https://scrollprize.org/data_browser/PHerc0139) · volume 20250728140407, 9.362 µm. Giorgio Angelotti et al., [Vesuvius Challenge – CT Scans of Herculaneum Papyri](https://scrollprize.org/data#how-to-cite), [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/). The crops, samples, derived grids and plates are adaptations under the same license. Codex prepared these figures and ran the checks.
