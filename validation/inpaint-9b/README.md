# Repairing small Inpaint holes from an overlapping trace

[Code at 543eec5](https://github.com/alexthimonier/villa/commit/543eec5a23f2c71c16084ab1e886020b45d3a538) · [Usage](https://github.com/alexthimonier/villa/blob/543eec5a23f2c71c16084ab1e886020b45d3a538/volume-cartographer/docs/extending_and_modifying_segmentations.md) · [Download the replay package](3008-evidence.zip?raw=true) · [SHA-256](3008-evidence.sha256)

When a second tifxyz trace crosses a gap on the same sheet, GrowPatch can use it to refine the depth of a standard Inpaint fill. If the overlap is ambiguous, incomplete or too far away, the standard fill stays in place. The output lists the grid rectangles that need review. The option is off by default.

## Fourteen new windows on PHerc. 9B

The comparison uses all 1,786 removed vertices, including the six holes where the final rule kept the standard fill. Error is the absolute distance to the removed automatic trace along its original normal, in level-2 voxels of 9.604 µm. Each method starts from the same punched input. Both projections use the same second trace and the same accepted holes.

| Method | Mean error | 95th percentile | Over 4 voxels | Newly over 4 |
|---|---:|---:|---:|---:|
| Standard Inpaint | 1.249 | 4.046 | 94 | — |
| Rim consensus | 1.228 | 3.879 | 86 | 1 |
| Full projection | 0.915 | 3.722 | 81 | 10 |
| Damped transfer | 0.940 | 3.512 | 76 | 5 |

Mean error decreased by 24.8% with damped transfer. All eight transferred holes improved on average. Of 94 positions above four voxels, 23 returned below or to that threshold. Five new ones crossed it in holes 04 and 05. Full projection gave the lowest mean. Damping reduced the number of new crossings and the largest rotation of adjacent triangles from 24.5° to 18.9°.

![Standard Inpaint and transferred depth at each vertex of the fourteen replication windows. Red marks new errors above four voxels.](replication.png)

[Scores for each hole](repeat-holes.csv) · [Review rectangles](repeat-review.json) · [Support on saved coordinates](repeat-cli.csv)

## Read the CT alongside the surface

The first two examples come from the earlier 24-window series. Each upper panel samples CT on the indicated surface. The lower panels show intersections with one XY slice at the same location. Blue dashes follow the withheld trace in masked examples. Scale bars are 20 voxels, about 192 µm.

- [9B-01, radius 10](9B-01-r10.png) has 317 hidden vertices. The mean changes from 2.018 to 0.742 and all 43 deviations over four voxels disappear.
- [9B-02, radius 6](9B-02-r6.png) improves on average, but the deviation at the ring rises from 0.45 to 3.55.
- [9B-05, earlier version](9B-05-r10.png) shows an adverse case. The final rule retains standard Inpaint here.
- [Existing gap 5](gap5.png) is the only one of five pre-existing gaps changed by the final rule. There is no withheld target. The figures report displacement only.

![Surface CT and matching XY cross-sections on the first PHerc. 9B window](9B-01-r10.png)

## Limits and reproduction

The first version increased deviations above eight voxels from 120 to 126 in the [first 24 windows](new-holes.csv). After inspecting 22 of those windows, a stricter rule was fixed for the replication. If either triangulation puts any interior intersection farther than eight voxels away, the whole hole keeps the standard fill. On retrospective replay, all 120 large deviations remained in the six deferred holes. No baseline error exceeded eight in the 14 new windows.

The seven source meshes share a scan and may share tracing errors. Ten of the 14 new windows use one pair of traces, and 13 are radius six. Positions within one voxel of the m7 prediction fell from 1,179 to 1,135. The study measures agreement with a withheld trace. It cannot confirm sheet identity, readable ink or effectiveness on another scroll.

The ZIP contains the patch against `2c2f983`, raw arrays, selection records, a CLI example, C++ replay code, eight CT panels and the map above. The patch reproduces the eight changed files at `543eec5`. Extract the ZIP and run the following from the extracted directory with Python and NumPy.

```sh
python3 -B verify.py
```

See the packaged README for native replay. Removing all 38 masked regions from all seven possible references at once gave identical coordinates. Across 76 CLI runs, all original vertices stayed fixed and a separate reader verified all 13,892 support flags. Three targeted C++ suites passed on macOS, with 31 test cases. The full CLI example needs the external m7 prediction volume and matching normal grids.

Data adapted from Giorgio Angelotti et al., [Vesuvius Challenge – CT Scans of Herculaneum Papyri](https://scrollprize.org/data#how-to-cite), [PHerc. 9B](https://scrollprize.org/data_browser/PHerc0009B), [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/). The seven level-2 meshes come from daskaersan’s [vc-inpaint-trust v0.1.0](https://github.com/daskaersan/vc-inpaint-trust/releases/tag/v0.1.0). Changes include cropped surfaces, artificial gaps, fills, measurements and CT overlays.
