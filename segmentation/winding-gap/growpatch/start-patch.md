# Start a GrowPatch run from a Winding Gap guide

[Prepare a patch](start_patch.py) · [Offline tests](test_start_patch.py) · [Winding Gap release](https://github.com/alexthimonier/villa/tree/cc814e090defd20ae077ee951bac2c6f008fbcf2/segmentation/winding-gap)

A single point supplies a position. A 4 × 4 fragment also supplies a local surface shape. Choose a continuous region that you have inspected in the CT. The helper copies all 16 vertices from the guide, creates a native TIFXYZ fragment, checks it by reading it back and writes a command for a separate GrowPatch run. **Preparing the fragment runs entirely offline and never starts GrowPatch.**

## Try the included w032 guide

Use Python 3, NumPy and the [Winding Gap mesh executable](https://github.com/alexthimonier/villa/tree/cc814e090defd20ae077ee951bac2c6f008fbcf2/segmentation/winding-gap/io). Set `WG` to the directory containing `predict.py`. Set `GRIDS` to your local level-zero m7 normal-grid directory for PHerc. 139 scan `20250728140407`. It must contain `metadata.json` and should have a spiral step of 20. The directory can be a complete local copy or an existing VC3D streaming setup. This example uses the matching public prediction volume.

Run from the directory containing this file.

```sh
base=https://vesuvius-challenge-open-data.s3.us-east-1.amazonaws.com/PHerc0139
volume="$base/representations/predictions/surfaces/20250728140407-surface-20260413222639-surface-m7-L0-th0.2.zarr"
python3 -B start_patch.py "$WG/example/w032-guide.tifxyz" work/w032 \
    --mesh "$WG/io/mesh" --row 104 --col 64 \
    --volume "$volume" --normal-grids "$GRIDS" \
    --microns 9.362 --shape-xyz 6621 6621 20974
```

The example starts at zero-based row 104 and column 64, selecting rows 104–107 and columns 64–67. The selected guide comes from the original combined model. For the optional halfway variant, supply its own `guide.tifxyz` and choose a valid starting window on that guide. This script uses no middle trace or scores. The executable for the generated command defaults to `vc_grow_seg_from_seed` on your PATH. Override it with `--growpatch /path/to/vc_grow_seg_from_seed` if needed.

The output directory must be new. It contains the following files.

| File | Purpose |
|---|---|
| `patch.tifxyz/` | Native fragment with the original level-zero XYZ coordinates and grid spacing. VC Reader gives this new segment its own UUID. |
| `params.json` | GrowPatch settings for a five-step expansion with one solver thread and zero minimum area. |
| `invocation.json` | Exact executable and argument list for later use. |
| `command.sh` | POSIX shell command with thread and range-read settings. It refuses to overwrite an existing result. |
| `report.json` | Input path, top-left index, volume dimensions, step, coordinate SHA-256 and geometry warnings. |

Keep these files in place. The command records absolute paths to the patch and output. Inspect the fragment and the corresponding CT section before continuing. To **start growth yourself**, use the next command. This separate step requires GrowPatch and can read remote volume or normal-grid data.

```sh
sh work/w032/command.sh
```

The command uses `--resume`, `--resume-opt global` and `--rng-seed 42`. The five requested growth steps give a nominal 14 × 14 valid patch if all sides advance. Global optimization can move the 16 starting points. Check the log for read failures, confirm the output in `work/w032/result` and inspect the grown surface in CT.

## Using another scan

Supply all three **volume dimensions in XYZ order**, in level-zero voxels. `--microns` is the isotropic scan resolution in micrometers per voxel. The surface step comes from the reciprocal of the two TIFXYZ scale values. Both axes must agree with each other and with the level-zero normal-grid step. A local Zarr v2 `0/.zarray` is checked in ZYX order when available. Remote metadata and grid coverage are not fetched. Verify the scan, coordinate frame, volume and normal-grid provenance yourself. Use a public URL without credentials or a local directory.

The helper rejects out-of-range windows, missing or masked vertices, nonfinite coordinates, out-of-volume points and degenerate triangles. It warns if a grid edge is shorter than half the expected step or longer than twice the step. It also checks for opposing normals across the top-left to bottom-right diagonal of each quad. These are inspection cues. Passing them cannot establish that the guide follows the intended sheet.

## Check the handoff offline

The basic checks create temporary native grids, exercise invalid inputs and validate the shape, exact coordinates, configuration, argument list and shell syntax. No volume downloads or GrowPatch installation are needed.

```sh
python3 -B test_start_patch.py --mesh "$WG/io/mesh"
```

For the additional ten-site replay, `STARTS` must contain `cases.json` and the previously generated `B-*/half.tifxyz` inputs. Set `GUIDES` to the folder containing `blind-26/guide.tifxyz`, `blind-31/guide.tifxyz`, `blind-41/guide.tifxyz`, `blind-56/guide.tifxyz` and `blind-57/guide.tifxyz` for z [7500,8150).

```sh
python3 -B test_start_patch.py --mesh "$WG/io/mesh" --cases "$STARTS" --guides "$GUIDES"
```

All ten extracted fragments reproduced the original 160 XYZ triples byte for byte as float32 on macOS arm64. This checks the handoff only. The test compares decoded coordinate arrays because a new UUID can change the metadata. Codex prepared and ran these checks using the [public PHerc. 139 data and attribution](https://github.com/alexthimonier/villa/blob/cc814e090defd20ae077ee951bac2c6f008fbcf2/segmentation/winding-gap/CREDITS.md).
