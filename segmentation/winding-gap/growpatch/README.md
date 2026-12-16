# Starting GrowPatch with a 4 × 4 guide

**[Download the viewer, native surfaces, 40 starting fragments and offline scoring kit](growpatch-pherc139.zip?raw=1)** · [SHA-256](growpatch-pherc139.zip.sha256) · 12.82 MB. Unzip and open `revue-pherc139.html` in your browser. The commands below run in the extracted directory.

If two known boundaries leave room for one missing turn, a tracer can use [Winding Gap](https://github.com/alexthimonier/villa/tree/cc814e090defd20ae077ee951bac2c6f008fbcf2/segmentation/winding-gap) to propose a local fragment. The [new helper](start-patch.md) turns a selected 4 × 4 square into a native starting surface, checks the coordinates and prepares a GrowPatch command. The scan and correct sheet still need inspection.

**For this task, try the simple smoothed m7 fragment first.** On PHerc. 139 it gave the most total agreement with the hidden traces after growth. The learned halfway variant improved a previous depth test but lost to the smoothed fragment here. A single automatically chosen m7 peak still did better at many individual sites.

**Inspect the results** with the offline comparison in the ZIP. The blinded portion compares the two kinds of fragments. To compare a point to the smoothed fragment without recording any opinion, click English, Reveal methods, then Lock and reveal. Choose *m7 peak seed / smoothed m7 patch* and a site from the list. All 20 sites, including failures, are available.

## Native results

We selected 20 sites on five previously studied turns in two z bands of the same scroll. We used the same solver at each site and obtained 196 valid vertices in each of 80 trials. An agreement sample is a triangle centroid within three voxels of the hidden trace and closer to it than to either boundary. We sum the areas of those triangles. A large-deviation case has more than 10% of its area farther than eight voxels from the hidden trace. The rightmost column counts outer rays within three voxels in depth out of 1,344 scorable rays, including missed intersections in the denominator.

| Start | Total area, mm² | Agreement, mm² | Agreement | Above 8, mm² | Large cases | Outer rays within 3 |
|---|---:|---:|---:|---:|---:|---:|
| m7 peak point | 119.09 | 60.16 | 50.51% | 34.48 | 9/20 | 703 |
| Halfway point | 119.38 | 51.85 | 43.43% | 41.23 | 11/20 | 616 |
| Smoothed m7 fragment | 119.24 | 66.57 | 55.83% | 26.00 | 7/20 | 846 |
| Halfway fragment | 119.31 | 63.03 | 52.83% | 28.64 | 8/20 | 809 |

The smoothed fragment gained 6.41 mm² over the m7 point in total. It gained area at 7 sites, tied at 2 and lost at 11. Median change was −0.072 mm². The biggest gains came from avoiding a few substantial errors. Three large-deviation cases cleared the threshold and one new case appeared. Starting from a fragment changes position, orientation, prior geometry and initial optimization together. A single automatic point is a limited baseline and cannot stand in for a human-selected seed.

The two fragment runs isolate the change in starting geometry. The halfway fragment lost 3.54 mm² in total to smoothed m7, with 5 wins, 3 ties and 12 losses. B-w027-L alone accounted for 3.15 mm² of that difference. Seven pairs of rounded point starts coincided and had exactly equal XYZ outputs. They remain in all comparisons.

### Excluding disputed w042

| Start | Agreement, mm² | Agreement | Above 8, mm² | Large cases | Outer rays within 3 of 1,239 |
|---|---:|---:|---:|---:|---:|
| m7 peak point | 56.40 | 59.29% | 18.87 | 6/16 | 682 |
| Halfway point | 51.16 | 53.80% | 23.24 | 7/16 | 614 |
| Smoothed m7 fragment | 65.00 | 68.33% | 10.60 | 4/16 | 826 |
| Halfway fragment | 61.72 | 64.90% | 13.77 | 5/16 | 781 |

The order holds on the other triangulation. The smoothed fragment reached 65.16 mm² versus 56.61 for the m7 point outside w042. Gains remained concentrated. At 6 of these 16 sites it beat the m7 point, at 1 it tied and at 9 it lost. The comparison with a point is exploratory. The [original comparison](plan.md) focused on the halfway method. These are geometric measurements on correlated patches. Summed triangle areas can include overlaps. They do not establish recovered papyrus or ink.

### Check the difficult cases

- **Zone 12 · A-w057-L**. An identical point in both point runs gave 1.16 mm². The smoothed and halfway fragments yielded 5.52 and 5.54 mm² respectively.
- **Zone 02 · B-w027-L**. The m7 peak point had no matching area, smoothed m7 reached 3.29 mm² and the halfway fragment only 0.14 mm². This is also the worked example for reproducing the native command. Parts of its surface view have little visible structure, even for the best geometric match. Do not equate agreement with a trace that can be read.
- **Zone 13 · A-w042-R**. The peak point matched 2.85 mm². None of the other starts matched the disputed target. **Zone 07 · A-w027-R** had zero matched area with all four methods.

The outer-ray coverage was 1,209, 1,299, 1,341 and 1,341 in table order. On the 1,201 rays intersecting all four outputs, the corresponding mean absolute depth errors were 6.20, 4.75, 3.25 and 3.33 voxels. Depth agreement alone can count a point outside the bounding pair. This happened on 7, 1, 0 and 7 outer hits within three, respectively. All four counts fell to zero outside w042. No boundary projection contributed to the primary matched area. The halfway fragment had one opposing-triangle warning on the primary diagonal. The three other methods had none.

[Paired changes at each site](paired-changes.csv) · [Full ray checks](measures/ray-summary.csv) · [Weights, selection and training context](https://github.com/alexthimonier/villa/blob/cc814e090defd20ae077ee951bac2c6f008fbcf2/segmentation/winding-gap/METHOD.md)

## Use a fragment in GrowPatch

The [preparation command](start-patch.md) makes a native 4 × 4 TIFXYZ fragment from a guide and prepares a separate shell command to run the solver. It checks bounds, masks, grid spacing and local geometry. Select the location in CT. There is no automatic check of sheet identity. Global optimization can move every starting vertex.

For a smoothed m7 guide use the released command on a prepared pair without the hidden mesh. With the released command, CT inputs are still needed to determine valid locations. The smoothed depths themselves use m7 peaks and spatial smoothing. The published command reproduced the 320 XYZ triples of all 20 smoothed starting fragments byte for byte as float32. Supply a new directory for the output and the correct sampling step. Set `WG` to the Winding Gap code directory and `PREPARED` to the prepared input pair.

```sh
python3 -B "$WG/predict.py" "$PREPARED" work/smoothed --method m7_smooth --step 20 --mesh "$WG/io/mesh"
```

For an exact example with the halfway method, reproduce the [second-band guides](https://github.com/alexthimonier/villa/tree/cc814e090defd20ae077ee951bac2c6f008fbcf2/segmentation/winding-gap/supplement) and use `blind-26/guide.tifxyz` at row 324 and column 123. As a minimal alternative, use `starts/B-w027-L/half.tifxyz` from this archive at row 0 and column 0. Both select the same 16 XYZ triples. Set `WG` to the Winding Gap code directory and `GRIDS` to the matching m7 normal-grid directory. This step needs Python, NumPy and the [mesh reader](https://github.com/alexthimonier/villa/tree/cc814e090defd20ae077ee951bac2c6f008fbcf2/segmentation/winding-gap/io).

```sh
base=https://vesuvius-challenge-open-data.s3.us-east-1.amazonaws.com/PHerc0139
volume="$base/representations/predictions/surfaces/20250728140407-surface-20260413222639-surface-m7-L0-th0.2.zarr"
python3 -B start_patch.py starts/B-w027-L/half.tifxyz work/check \
    --mesh "$WG/io/mesh" --row 0 --col 0 --volume "$volume" \
    --normal-grids "$GRIDS" --microns 9.362 --shape-xyz 6621 6621 20974
```

Inspect the patch and run `sh work/check/command.sh` to actually grow it. This requires `vc_grow_seg_from_seed` on PATH and may download remote volume and grid chunks. The command records absolute paths. On the local build the full-guide and batch routes produced the same six output TIFFs byte for byte on B-w027-L. On the ten second-band sites all 160 starting XYZ triples matched. File identity on other platforms is untested.

## Inspect without a build

Open **revue-pherc139.html** locally in a modern browser. Choose English or French. Each trial presents the two native fragment runs in shuffled order. The surface views show level-zero CT intensities sampled on each mesh. The paired XY cuts use one common center, the rounded mean of the four central vertices of the halfway start. Move through five depths, toggle the overlay, and inspect fiber continuity and possible changes of layer. The scale bar applies only to the XY cuts. The surface sampling grid is not an isometric flattening.

You can skip, choose one, both or neither, or record uncertainty. Revealing the methods locks the choices and enables the other comparisons involving point starts. Export before closing the page. Nothing is uploaded or saved automatically. The assignment is in the page source. This supports a visually masked review, without authentication. [Check one export](summarize-reviews.md) only after a reviewer has finished. No human ratings accompany this package.

## Recheck the measurements without the scan

Use Python 3.10 or later with NumPy and a C++17 compiler on macOS or Linux. The following commands run locally. No GPU, Villa installation, OpenCV, network or full scan is needed to recompute the measurements from the recorded outputs. Local testing used macOS arm64. Other platforms may differ in floating-point details.

```sh
python3 -B build_replay.py
python3 -B test_mesh_metric.py -v
python3 -B test_summarize_reviews.py -v
python3 -B replay_check.py
```

The check uses SHA-256 for the recorded geometry and generation arrays. It recomputes 80 rows for each diagonal, 160 fixed-ray rows and the two summary tables. Counts must match exactly. Floating-point comparisons use a tolerance of 1e-8 absolute or relative. The original measurements used the full reference meshes. The [subset check](supplementary-checks.md) uses local references with a halo.

- `starts/` contains the [20 selected sites](starts/cases.json), paired positions and 40 initial TIFXYZ fragments. The [selection plan](plan.md), [secondary checks](additional-control.md) and input hashes record the choices. The selection used only a valid prediction mask. The two bands and five target IDs had already been used for guide evaluation.
- `surfaces/SITE/METHOD.tifxyz` contains all 80 native outputs with local paths and timing removed from metadata. The 14 × 14 valid vertices are inside padded TIFFs. The [native record](measures/native.csv) includes generations, the first-generation top-left coordinates after optimization, and solver-reported range-read bytes. Those bytes include cache effects.
- `sites/SITE.npz` contains the full padded output arrays and generations, the three local reference grids and their top-left row and column offsets, plus the reference-independent input rays and mask. All XYZ coordinates are level-zero voxels. `central` marks the initial 4 × 4 region. `rowcol` records indices in the first guide grid.
- [Geometry definitions](metric.md) · [Primary measurements](measures/area.csv) · [Other diagonal](measures/diagonal.csv) · [Area totals](measures/summary.csv) · [All rays and outer rays](measures/rays.csv) · [Ray totals](measures/ray-summary.csv). The wins and losses columns describe the halfway fragment relative to the method on that row. The outer rays exclude the starting square. All eligible rays meeting the hidden-reference rule remain in the denominator even if the output has no usable intersection.

## What a replay establishes

The offline commands recalculate the scores and do not rerun native growth. For a fresh native run the point arms use `--seed X Y Z` at the recorded coordinates with `generations=8`. Fragment arms instead use `--resume FRAGMENT --resume-opt global` and `grow_steps=5`. All use RNG seed 42, mode seed, step 20, zero minimum area, one thread and the same m7 data. XYZ indices are zero-based. The single points use the upper left vertex of the central 2 × 2 rounded to the nearest integer. The [source manifest](sources.json) gives the volume and grid locations.

The original collection scripts record the experiment and expect the original research folder layout and local caches. Use the commands above for independent checks in this archive. Tests on these small regions cannot establish new text, a newly reconstructed turn, independent adoption or the performance of larger runs.

[Credits, licenses and data](CREDITS.md)
