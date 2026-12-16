# Prepare a pair of observed windings

The inference inputs are two TIFXYZ grids in the same level-zero XYZ frame and the matching uint8 CT pyramid. An optional m7 surface prediction uses that frame too. The two grids can have different shapes and parameterizations. The first must have enough valid points in the chosen z band and a consistent normal direction. The second must lie within the 56-voxel reach of some rays. The method cannot infer sheet identity from a geometric crossing.

Build `mesh` and `fast` as described in [README.md](README.md). Place them beside [prepare.py](prepare.py). With NumPy, OpenCV for Python and a C++17 compiler available, build [longrays.cpp](longrays.cpp) in that same directory. To use binaries elsewhere, pass `--bin DIR` pointing to all three.

```sh
# macOS
c++ -O3 -std=c++17 -fPIC -shared longrays.cpp -o longrays.dylib
# Linux
c++ -O3 -std=c++17 -fPIC -shared longrays.cpp -o longrays.so
```

For PHerc. 139 set `W052`, `W054` and `CACHE` to the two local TIFXYZ directories and a populated VC Reader cache. The output directory must be new.

```sh
base=https://vesuvius-challenge-open-data.s3.us-east-1.amazonaws.com/PHerc0139
ct="$base/volumes/20250728140407-9.362um-1.2m-113keV-masked.zarr"
m7="$base/representations/predictions/surfaces/20250728140407-surface-20260413222639-surface-m7-L0-th0.2.zarr"
python3 -B prepare.py --first "$W052" --second "$W054" --ct "$ct" --m7 "$m7" \
  --z 4000 4650 --out pair-52 --cache "$CACHE" --offline
```

Omit `--m7` for CT alone. For PHerc. 1667 use the samples mirror that populated the cache.

```sh
ct=https://data.aws.ash2txt.org/samples/PHerc1667/volumes/20231117161658-7.910um-53keV-masked.zarr
python3 -B prepare.py --first "$W011" --second "$W013" --ct "$ct" \
  --z 4700 5350 --out pair-11 --cache "$CACHE" --offline
```

For remote volumes `--offline` makes cache misses fail. To populate an empty cache, omit that option and unset `OFFLINE_CT`. The two grids are always read locally. `--keep-xyz` retains the binary voxel requests for auditing. For training or evaluation supply an additional reference using `--target DIR`. The command reads it only after preparing all model inputs. The target never selects rays, their orientation or their sampling coordinates.

## Files for the default index 0

| File | Meaning |
|---|---|
| `origin.npz` | `x` and `n` float64 arrays of shape H × W × 3 with origins and **already oriented** smoothed normals. Scalar `orientation` gives the sign relative to column tangent crossed with row tangent. Scalar `index` records the file index. |
| `rays-0-sel.npy` | Boolean H × W mask of valid origins in the half-open z interval. N denotes the number selected in row-major order. |
| `rays-0.f32` | Native float32, shape N × 5 × 73. Center and offsets +u, −u, +b, −b by 3 voxels in the tangent plane. Depths −8 through 64 in level-zero voxels, sampled linearly at CT level 1. |
| `0-2.npy` | Signed depth in voxels to the second grid on the full H × W domain. Missing or ambiguous crossings are NaN. |
| `m7-0.out` | Optional native float32, N × 73. Only the central normal, sampled at m7 level 0. |
| `0-1.npy` | Optional signed depth to the evaluation or training target, computed with the same intersection rule. |

With `--index I`, the file labels 0, 1, 2 become I, I+1, I+2. They are model slot numbers, independent of the source directory names. Use a separate output directory for each case. For any compatible prediction mask and depths, reconstruct XYZ as `x[mask] + n[mask] * depths[:, None]`.

A valid origin has a valid 3 × 3 neighborhood and its normal agrees with the smoothed normal. Both triangulations of the other grid must yield one crossing each, with absolute normal agreement above 0.8 and depths within two voxels. By default the sign follows the median signed depth to the second grid in the requested z band. Use `--orientation 1` or `--orientation -1` to supply a known sign. The script keeps negative and missing depths for downstream filtering.

## Checks

On Apple Silicon with NumPy 2.5.4 and OpenCV 5.1.0, all 12 available reference files matched by SHA-256 across the two examples. These included 8,666,560 CT values and 1,203,843 m7 values. Both examples produced the same inference inputs with the reference removed. Reversing the column order on w052 switched the orientation sign. After restoring pixel order and swapping the corresponding tangent offsets, all sampled CT and m7 values matched. Small floating-point differences in intersections are possible across compilers. These tests establish input reproducibility, independent of model accuracy.
