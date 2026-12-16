# A guide surface between two traced windings

Given two TIFXYZ surfaces with one turn missing between them, this prototype estimates a third surface in the same scan coordinates. Open the resulting TIFXYZ in VC3D and check the proposed trace against the CT before editing. A separate input score helps flag regions where the premise of a missing turn is doubtful.

**[Inspect the three CT comparisons](plates/README.md) · [Try 1,024 rays offline](demo.md) · [Example TIFXYZ](example/w032-guide.tifxyz) · [All measured errors](reference/scores.csv)**

In this PHerc. 139 example, the middle mesh w032 was hidden. The same CT section is repeated under all three surface views. The magenta line marks the surface above it. The comparison uses the largest fully scoreable square in this window. It covers 5,329 of the 24,889 positions used in the full score.

![PHerc. 139, w032. Smoothed m7, the combined proposal and the reprojected withheld trace, with their corresponding XY sections.](plates/w032-preview.png)

**[Additional tests and an optional guide](supplement/README.md)**. The original model added large deviations on w057. A follow-up evaluates one alternative in another band on the same scan.

**[Try a native GrowPatch start and inspect all 80 runs](growpatch/README.md)**. At 20 sites, the smoothed m7 fragment gave 66.57 mm² of agreement after growth, compared with 63.03 for the halfway fragment and 60.16 for a single m7 peak. Gains came from a few large differences. The point did better at 11 sites. Inspect both the successes and failures with the offline CT and XY viewer.

## Where does it help?

On three withheld traces the combined model reduced the number of deviations over eight voxels relative to a smoothed m7 peak. It resolved **2,439** such deviations and introduced **763** across **56,893** matched rays. Of the 1,676 net reduction, 1,397 came from a disputed reference, w042. A second model using m7 and geometry alone had the best pooled mean, so both estimators are included.

| Hidden mesh | Scored / eligible | Mean error, smoothed peak → combined | Over 8, smoothed peak → combined | New over 8 | Within 3, combined | Over 8, learned m7 |
|---|---:|---:|---:|---:|---:|---:|
| [w027](plates/w027-preview.png) | 16,912 / 18,460 | 2.12 → 1.99 | 668 → 476 | 96 | 80.0% | 526 |
| [w032](plates/w032-preview.png) | 24,889 / 25,611 | 1.56 → 1.43 | 494 → 407 | 87 | 88.5% | 561 |
| [w042](plates/w042-preview.png) | 15,092 / 25,645 | 6.69 → 6.19 | 5,151 → 3,754 | 580 | 30.6% | 3,047 |

- **w027 and w032.** Across both, the combined estimate resolves 462 large deviations and introduces 183 relative to the smoothed peak. On w032 the largest connected reference area within three voxels at all four corners increases from 686 to 707 mm². This area measures agreement with an existing mesh.
- **w042.** [A previous report by damsolanke](https://github.com/ScrollPrize/villa/issues/1547#issuecomment-6294166000) describes overlap with w041. In our band, 65.4% of 34,046 valid intersections of w041 rays with w042 lie within three voxels of the origin. Only 10.3% of rays between w041 and w043 reach a presence score of 0.9. We kept the entire planned comparison. The reference cannot establish which anatomical sheet a prediction follows.
- **The model can confidently miss the intended layer.** In a separate exploratory w045–047 window, the combined surface hit only one of 36 previously annotated material intervals. See [the failure analysis](METHOD.md#failure-case). Do not use the output as evidence of a recovered winding, the recto or ink.

[Download the interactive comparison](compare.html) and open it locally to inspect every eligible point. Switch between the midpoint, m7 peak, smoothed m7 peak, learned m7 and CT alone. The maps preserve points excluded from the error metrics. GitHub displays the source for HTML files, so use **Download raw file**.

## Try it without a Villa build

Use a Python environment with NumPy and OpenCV. The offline test reads a small real crop, estimates the surface without access to the middle mesh, then checks the result against recorded depths. No network or GPU is needed for this test.

```sh
git clone --filter=blob:none --sparse --single-branch --branch feature/winding-gap https://github.com/alexthimonier/villa.git
cd villa
git sparse-checkout set segmentation/winding-gap
cd segmentation/winding-gap
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 -B smoke_test.py
```

The [example guide](example/w032-guide.tifxyz) is a native mesh for volume 20250728140407, PHerc. 139, 9.362 µm. Load it as a separate segment. It has 25,611 predicted positions, including 722 without a usable reference. The mesh contains no ink channel. Its unfiltered boundary regions should be checked carefully.

## Make a guide on your own pair

Use the [VC Reader build instructions](io/README.md) and [sampling instructions](io/pipeline.md). The two grids and both pyramids must share level-zero coordinates. The first mesh sets the topology. Use its actual step size. With a matching built Villa checkout and a C++17 compiler on macOS, the full sequence is

```sh
python3 -B io/build.py "$VILLA_BUILD"
c++ -O3 -std=c++17 -fPIC -shared io/longrays.cpp -o io/longrays.dylib
python3 -B io/test_io.py
mkdir -p work/cache
python3 -B io/prepare.py --first "$FIRST" --second "$SECOND" --ct "$CT" --m7 "$M7" \
    --z 3200 5000 --cache work/cache --out work/pair
python3 -B predict.py work/pair work/result --step 20
```

Use a new output directory per run. Set `FIRST` and `SECOND` to local TIFXYZ directories. Set `CT` and `M7` to local uint8 Zarr pyramids or corresponding URLs. The [manifest](reference/sources.json) lists the exact public inputs. For CT alone omit `--m7` from preparation and use `--method ct`. To inspect the learned m7 estimate, use `--method m7_learned` after preparing both profiles. The optional `--threshold 0.9` filters by CT presence, independently of the depth method. This score is uncalibrated. Inspect the retained coverage, especially in breaks and folds.

The output directory contains `guide.tifxyz`, `summary.json` and `rays.npz` with grid masks, alternative depths, gap widths and presence scores. The writer reads the mesh back and compares every float32 coordinate. The command never overwrites an input surface.

## Reproduce training and evaluation

The commands below retrieve [public meshes with SHA-256 checks](reference/sources.json) plus the required CT and m7 chunks. Allow several GB of temporary storage and bandwidth for all runs. Build the readers as above. The demo needs no middle winding. The final evaluation and training stages use references only for scoring and fitting, respectively.

```sh
export VECLIB_MAXIMUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python3 -B replay.py demo work/demo --data work/data --cache work/cache --download
python3 -B replay.py training work/training --data work/data --cache work/cache --download
python3 -B replay.py final work/final --data work/data --cache work/cache --download
python3 -B map.py work/final work/compare.html
```

Omit `--download` for a strict offline replay with local meshes and a populated cache. Evaluation uses the six bundled weights. Training prints the maximum difference from those weights. All six differences were zero in a second run on the same Mac. The two evaluation CSVs and all three CT plates also reproduced byte for byte with the same environment. Floating-point kernels and TIFF encoders may vary by platform. [Regenerate the full-resolution figures](plates/README.md#regenerate-full-resolution-plates).

Tested on macOS arm64 with Python 3.15, NumPy 2.5.4, OpenCV 5.1 and a shared VC Reader build. Linux installation and other scanners remain unverified. [Method, limitations and provenance](METHOD.md) · [Evaluation protocol](evaluation-plan.md) · [Code license](LICENSE) · [Data and model credits](CREDITS.md).
