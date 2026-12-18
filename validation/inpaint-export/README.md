# Using native Inpaint exports with vc-inpaint-trust

On five papyri, the [#3006 exporter](https://github.com/ScrollPrize/villa/pull/3006) let the input checker in [vc-inpaint-trust v0.1.0](https://github.com/daskaersan/vc-inpaint-trust/tree/v0.1.0) use the saved support flags in **29 of 29** scored exports. With the base exporter the checker could use them in **0 of 29**. The pre-fill surface was also provided in a separate check. All 29 results were the same with and without it.

On the complete PHerc. 800 test, the corrected export reproduced **all four published output TIFFs byte for byte** without the pre-fill trace. The base export required that trace and produced different risk values and trust labels. [See the four runs and limitations below](#full-scoring-on-one-public-pherc-800-hole).

**[Full PHerc. 814 follow-up](example-814/README.md)**. The corrected export alone also reproduced the four published TIFFs across 12,506 cells on this training-scroll example. Of these, 3,686 were in 29 pre-existing gaps with no reference geometry. This training-scroll example and the earlier PHerc. 800 test are included in the six cases below.

**[Download and check six exports across five papyri](five-papyri/README.md)**. The corrected exports regenerated 24 out of 24 reference TIFFs byte for byte on 18,715 positions without the pre-fill surfaces or reference outputs. The low-alignment PHerc. 1447 case still rejected all 3,940 positions. The other 23 exports have input checks only. When the pre-fill trace must otherwise travel with each export, [the total ZIP size fell by 48.52%](five-papyri/footprint/README.md).

The paired exports contained 313 matching pairs of TIFF files, compared by SHA-256. Only the Inpaint summary changed in each pair of scored metadata files. After explicitly clearing that summary, the checker refused all 29 flag sets. Selecting the retained scored revision brought the 29 usable flag sets back.

| Data | Paired exports | Filled positions across runs | Base accepted | Fixed accepted |
|---|---:|---:|---:|---:|
| PHerc. 9B | 11 | 39,880 | 0 | 11 |
| PHerc. 139 | 3 | 18,963 | 0 | 3 |
| PHerc. 800 | 8 | 2,530 | 0 | 8 |
| PHerc. 1447 | 6 | 8,800 | 0 | 6 |
| PHerc. 814 worked example | 1 | 12,506 | 0 | 1 |
| Total | 29 | 82,679 | 0 | 29 |

[Individual results](paired.csv) · [Native store replay](save.cpp) · [External input check](probe.cpp) · [Assertions](audit.py)

## December 18 metadata correction

The [independent replay](https://github.com/ScrollPrize/villa/pull/3006#issuecomment-7810569468) of the [original PHerc. 800 ZIP](https://github.com/alexthimonier/villa/tree/9ff2eed4d3556f6215e950d07743a015668fb3f9/validation/inpaint-export/example-800) reproduced all four reference hashes and identified stale pre-fill metadata. The replay now exports `fill`, `max_gen=0` and `elapsed_time_s=69.666496079` for the scored version of that example. The initial version still exports `punched`, 44 and 2.236143317 seconds. The 29 paired checks now verify both versions. The [earlier package](https://github.com/alexthimonier/villa/tree/8ac7fed30dc85b0ea2ba8adb1bdbc8de82cf8e47/validation/inpaint-export) remains available.

## What was measured

The inputs are the [two public release archives](https://github.com/daskaersan/vc-inpaint-trust/releases/tag/v0.1.0) by daskaersan. All 28 completed rows of the archive manifest are included. Two entries without holes have no fill to test. The additional PHerc. 814 example is a training-scroll example. There are 21 distinct segment IDs overall. Some runs use different masks on the same segment. Counts include pre-existing gaps handled by the tracer and should not be read as unique new surface area.

For each pair the native store imported the punched trace without a prior summary. The second import keeps the same UUID and writes the archived fill geometry, name, generation count, elapsed time and original Inpaint summary together. It takes only the two run values from the fill's source metadata and keeps the existing identity and coordinate information. It excludes pre-fill run details, local paths and embedded assessment results. Both exporters see the same imported fields. The separate native GrowPatch regression test exercises run values stored directly on the selected object. The replay exported that revision, cleared its summary, then exported the two retained versions by their original native references. Coordinates were left unchanged. PHerc. 9B uses the archive's level-2 coordinates at 0.25 of the original volume scale.

The external library's own [checkSupportFlags](https://github.com/daskaersan/vc-inpaint-trust/blob/v0.1.0/src/lib/InpaintSecondOpinion.cpp#L1312) returned `unverified` before and `used` after. The reported counts and support flags were also checked against the exact cells added since the punched trace. All 28 geometric fingerprints matched the archived second-opinion reports. Each fingerprint covers the cells under review and their local rim.

These are interoperability tests of the selected revision. They reuse stored tracer outputs. They do not measure ink quality, establish sheet identity or show actual third-party adoption. The original PHerc. 800 example recomputed the prediction and CT drift scores on one of the 28 archived runs. The five-papyrus check above expands this to five archived runs and the separate PHerc. 814 example. One deliberately misaligned PHerc. 1447 control is included. Even when its metadata are usable, its archived alignment check rejects the geometry. An initial local attempt using an incomplete prediction cache was excluded. The separate 81-cell control below used public remote data.

## Full scoring on one public PHerc. 800 hole

[Try the 83 KB input on an existing vc-inpaint-trust build](example-800/README.md). The example omits all four output TIFFs.

On segment 20251028220955, without the pre-fill trace, the original CLI refused the base export. On the fixed export the same executable reproduced all four public reference TIFFs **byte for byte**, including the CT drift outputs. Providing the pre-fill trace again gave the same four TIFFs. The measured alignment was 0.833 and all 197 cells had a drift measurement.

| Export | Pre-fill trace | Flags used | Trusted | Check | Do not read |
|---|---|---|---:|---:|---:|
| Base | No | Refused | — | — | — |
| Base | Yes | No, model fallback | 104 | 93 | 0 |
| Fixed | No | Yes | 165 | 32 | 0 |
| Fixed | Yes | Yes | 165 | 32 | 0 |

![Trust maps from the two exports and the public reference. All 61 changes are from check to trusted.](labels.svg)

When given the pre-fill trace the base run defaulted all support features to “unsupported”. The tool warns that model outputs with and without these features are not comparable as a quality benchmark. The restored flags changed 197 risk values and 61 labels, all from check to trusted. The two drift rasters were unchanged. This recovers the author's published result from a native export.

The independent [geometry check](truth.py) verifies the 197 positions against the released punched-hole mask and computes the absolute displacement along the original trace normal, using the archive scorer's convention. The largest displacement was 3.714 voxels. This hole contains no positions above 4 or 8 voxels and cannot test detection of large errors. A separate 81-cell GrowPatch crop on PHerc. 800 gave an alignment of 0.212 in a prediction-only trial. The CLI marked all 81 cells do not read despite valid support metadata.

[Four runs](reference-800.json) · [Output SHA-256](reference-800.sha256) · [Reference pixels](archive-vs-fixed.json) · [Label transitions](before-vs-after.json) · [Geometry check](truth-800.json)

## Reproduce the paired checks on macOS arm64

Start in a fresh copy of the proof directory. You need Python 3.9+, Ninja, LLVM and an existing static [Villa / Volume Cartographer](https://github.com/ScrollPrize/villa) build with the `test_json_boundaries` and `test_inpaint_surface` targets built. This protocol was tested on macOS arm64 with Homebrew OpenCV 4 and Eigen. A compatible build with the same object-store API is required. Other platforms and versions are untested. The tool's own Linux instructions use another Villa revision.

The four Villa files in [base](base/) are the unchanged exporter inputs from [`2546c08`](https://github.com/ScrollPrize/villa/commit/2546c088cca73607fcbfd2a657177c39524183cf) under the [Villa MIT license](VILLA-LICENSE). [delta.json](delta.json) reconstructs their #3006 counterparts from [`0a6cb9e`](https://github.com/ScrollPrize/villa/commit/0a6cb9e9b210e76f1ca165d0acd2f3281523e35d) and records both sets of SHA-256 digests. The build recompiles `SurfaceCreate.cpp` and `SourceMetadata.cpp` for each variant, with the corresponding two headers. The remaining static libraries, replay object and consumer are shared. This isolates export behavior. It does not rebuild all of Villa or test every change in the PR. No Git revision, prebuilt baseline archive or original author's directory layout is needed. The script reads Ninja flags and builds in this directory.

Set `VILLA_BUILD` to the configured build directory, `TRUST_SRC` to the root of [vc-inpaint-trust v0.1.0](https://github.com/daskaersan/vc-inpaint-trust/tree/v0.1.0), and `INPAINT_DATA` to the parent directory of the two extracted [release archives](https://github.com/daskaersan/vc-inpaint-trust/releases/tag/v0.1.0). If dependency detection fails, set `OPENCV_INCLUDE`, `OPENCV_IMGCODECS` (library file) or `EIGEN_INCLUDE` explicitly. The source and data directories can be outside this folder.

```sh
export VILLA_BUILD TRUST_SRC INPAINT_DATA
python3 -B build.py
OMP_NUM_THREADS=1 TMPDIR="$PWD/tmp" HOME="$PWD/tmp" bin/test_inpaint_second_opinion
python3 -B audit.py reproduce
cmp paired.csv reproduce/paired.csv
python3 -B score.py reproduce "$INPAINT_DATA" full
```

The last command checks the inputs offline. For a separate run of the full consumer with the public m7 and CT volumes, use the commands below. This optional step needs S3 read access and downloads volume chunks. A complete pair of local Zarr stores can instead be supplied with `--local PREDICTION_DIR CT_DIR`. Partially cached stores may silently return zeros for missing chunks. Use a new output directory for each run.

```sh
python3 -B score.py reproduce "$INPAINT_DATA" full --s3
bin/rasters "$INPAINT_DATA/vc-inpaint-trust-heldout-2026-12/data/runs/PHerc0800/20251028220955/fill.tifxyz" full/after
bin/rasters full/before-original full/after-original
python3 -B truth.py "$INPAINT_DATA" full/after full/before-original
```

This chooses the smallest completed case by filled cells, then grid area, among cases with archived alignment ≥ 0.5 and a complete CT drift check. PHerc. 800 segment 20251028220955 has 197 cells on a 90 × 84 grid. The published reference has alignment 0.833 and counts of 165 trusted, 32 check and 0 do not read. No alignment override is used. Without the pre-fill surface the base CLI should reject the export and the corrected CLI should score it. Both variants are also run with the pre-fill surface. The command compares the corrected run to the published counts and checks that providing the pre-fill surface gives identical output TIFFs. To regenerate the figure after the full run, use NumPy and OpenCV for Python.

```sh
python3 -B figure.py full "$INPAINT_DATA/vc-inpaint-trust-heldout-2026-12/data/runs/PHerc0800/20251028220955/fill.tifxyz"
```

The optional pixel comparison reports label transitions where 1 is trusted, 2 is check and 3 is do not read. A class change alone says nothing about anatomical accuracy.

All 24 upstream unit tests passed here. The intentional file-size-limit test can emit TIFF write errors. The audit checks 569 release files against the archive's own manifest. [Source hashes](sources.sha) are the upstream Git blob IDs. Release SHA-256 digests follow.

```text
5ac277013b2e20124ee30f7a2b2e6388d40bde7d816340d125aa9c8052230428  vc-inpaint-trust-heldout-2026-12.tar.gz
4b88a2d5a272a60a7d8cd9cf95e5596e53985d345cc73349ad1f0de8304e5ebc  vc-inpaint-trust-example-PHerc0814.tar.gz
```

Data from Giorgio Angelotti et al., [Vesuvius Challenge – CT Scans of Herculaneum Papyri](https://scrollprize.org/data#how-to-cite), via the tracer outputs released by daskaersan. [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/). Codex assisted with the replay and ran these tests.
