# Local CT comparisons on PHerc. 800 and 139

Each figure shows CT intensities on three meshes and a shared XY section underneath. These are small examples for reviewing local edits. No winding assignments or anatomical labels were used. A single section cannot establish continuity across a patch.

## Inpaint · [PR 3008](https://github.com/ScrollPrize/villa/pull/3008) · 2c2f983

| Trace | XY centre and slice in voxels | Mean absolute normal error, default → option | Cells over 8 voxels |
|---|---|---:|---:|
| [PHerc. 800](section-ph800.png) | 5134, 5116, 8630 | 4.095 → 3.785 | 23 → 18 |
| [PHerc. 139 w045](section-w045.png) | 3034, 2363, 4070 | 0.390 → 0.390 | 0 → 0 |
| [PHerc. 139 w047](section-w047.png) | 3033, 2319, 4084 | 1.885 → 1.880 | 0 → 0 |

All three panels use the largest common square mask, 13 × 13 vertices. PHerc. 800 is a development example. A dark band crossing the lower half of both fills still differs from the original trace. On w045 the sampled intensities for the two fills are identical. On w047 the maximum movement is 0.131 voxel. These examples do not establish an improvement on a different scroll.

[Eight PHerc. 139 comparisons](../PHerc0139-inpaint.png) · [All 28 local comparisons](../PHerc0800-0139.png) · [Study inputs, saved results and scripts](../PHerc0139-validation.zip)

## Protected corrections · [PR 3009](https://github.com/ScrollPrize/villa/pull/3009) · 0397e69

| Trace | XY centre and slice | Maximum selected drift, free → protected | Distance to target, input → free → protected |
|---|---|---:|---:|
| [PHerc. 800](section-hold800.png) | 5236, 5087, 8551 | 29.880 → 0 | 21.800 → 0.063 → 2.826 |
| [PHerc. 139](section-hold139.png) | 3025, 2332, 4079 | 2.074 → 0 | 2.085 → 0.003 → 0.099 |

The circles mark mesh indices. Their fixed positions in the rendering alone tell us nothing about 3D motion. Compare stored XYZ after removing the free correction's two-cell padding. The target comes from a second trace. Distances measure proximity to its requested point. Both targets remain farther away under protection.

**Check for sharp local folds.** In the 19 × 19 PHerc. 800 crop, the two triangle normals within a quad have a negative dot product in 3 of 324 input quads, 9 after free correction and 11 with protection. This flags bends over 90 degrees for the chosen diagonal. It cannot diagnose a sheet jump or a self-intersection. The count was zero in all three PHerc. 139 correction panels. This diagnostic was added after looking at the CT. Check the result in section before accepting a correction.

[Six store checks](../protect-verified.txt) · [Two corrections with growth](../protect-followup.md)

## Reproduce the figures

Each view uses a 19 × 19 grid centred on the original hole or correction anchor. The surface grid is sampled at 20 intervals per edge. Each quad is split along its top-left to bottom-right diagonal, both for the surface coordinates and for the XY intersection. The XY window is 361 × 361 level-0 voxels centred on the original middle vertex rounded to integer XYZ. All intensities use trilinear sampling at level 0. The display has one linear window per scroll and no normal offset, smoothing or per-panel contrast adjustment. The inputs here cover only the local regions.

Run these commands in this directory on an Apple Silicon Mac with Python, NumPy, OpenCV, an existing Ninja build of Volume Cartographer and its dependencies. Use the same checkout and build for the reader. The commands download CT chunks from the public S3 dataset. The reference checksums cover the float32 coordinates and sampled intensities. Floating-point changes between toolchains are possible.

```sh
cp ../PHerc0139-validation.zip .
python3 -B from_archive.py
python3 -B geometry.py
export VILLA=/path/to/villa BUILD=/path/to/volume-cartographer-build
bash build-sampler.sh
bash sample.sh
shasum -a 256 -c samples.sha256
python3 -B sections.py
```

The sampler was built against the VC reader in 47ab324. The published coordinate archive reproduced the sample locations from the original TIFFs exactly. The five figures reproduced byte for byte from the saved intensities. The separate seven-ray check in the validation archive uses another, registered fine scan. These five visualizations use the native 2025 scan of each scroll.

## Sources and attribution

[PHerc. 800](https://scrollprize.org/data_browser/PHerc0800), scan 20250521135224, 8.640 µm. [PHerc. 139](https://scrollprize.org/data_browser/PHerc0139), scan 20250728140407, 9.362 µm. The registered trace sources for w045 and w047 are listed in the [data manifest](https://github.com/nerln/vesuvius-ladder/blob/7ae4dff/data_manifest.json) and in the validation archive.

Giorgio Angelotti, Stephen Parsons, Sean Johnson, Elian Rafael Dal Prà, Johannes Rudolph, Paul Tafforeau, Alessandro Mirone, Paul Henderson, Hendrik Schilling, Forrest McDonald, David Josey, Youssef Nader, C. Seth Parker, W. Brent Seales. [*Vesuvius Challenge – CT Scans of Herculaneum Papyri*](https://scrollprize.org/data#how-to-cite). Vesuvius Challenge. [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/). The crops, derived grids, sampled sections, overlays and comparative figures here are adaptations under the same license. Codex assisted with the tests, plots and notes.
