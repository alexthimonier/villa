# GrowPatch replay on PHerc. 800

At `a5bbe04e06e04bd8721a169796f761de71f63591` on Apple Silicon, three VC3D runs from XYZ (5144, 5123, 8632) with random seed 42 reproduced all 196 valid vertices and every generation value of the matching CLI run. This lets a tracer repeat a patch while holding the random choices fixed.

An earlier revision of this PR, `6ecbee5`, accepted `--rng-seed -1` and saved 4294967295. Its four output TIFFs matched the maximum seed byte for byte. FastMCP also converted booleans and numeric strings into integers. Both entry points now reject those inputs.

| Check | Result |
|---|---|
| FastMCP → offscreen VC3D, 42 × 3, 0 × 1, 4294967295 × 1 | Each seed persisted. Maximum XYZ and generation differences against the corresponding CLI output were zero. |
| Two automatic VC3D runs | Both omitted `vc_gsfs_rng_seed`. |
| Invalid inputs | CLI rejected −1, 4294967296 and 3.5. RPC rejected five invalid inputs. FastMCP rejected six, including both booleans and `"7"`. |
| Neighbor copy from the seed-42 surface | Projection stored 0. Projection with refinement stored 4294967295 or omitted the field when unspecified. All three outputs had 121 valid vertices. |
| Regression tests | 5 Qt dialog checks, 10 store cases and 33 MCP tests passed. |

## Reproduce

Use the [PHerc. 800](https://scrollprize.org/data_browser/PHerc0800) prediction `20250521135224-surface-20260413222639-surface-m7-L0-th0.2.zarr` and matching normal grids. Set `PREDICTION` and `NORMALS` to those local paths. The standalone Zarr had no usable voxel size in VC3D, so both paths used a zero area cutoff.

Open the prediction in VC3D, attach the grids and call `vc3d_grow_surface_from_seed` with these arguments. Change or omit `rng_seed` for the other runs.

```json
{"seed":{"x":5144,"y":5123,"z":8632},"iterations":8,"min_area_cm":0,"rng_seed":42,"wait":true}
```

Compare with the CLI from the same build. Use a fresh directory per run.

```sh
cat > params.json <<EOF
{"mode":"seed","generations":8,"min_area_cm":0,"step_size":20,"thread_limit":1,"normal_grid_path":"$NORMALS"}
EOF
vc_grow_seg_from_seed -v "$PREDICTION" -p params.json -s 5144 5123 8632 \
  --rng-seed 42 --target-dir replay --segment-name replay
```

After VC3D closed, the comparison read the native store directly and normalized missing vertices to the TIFXYZ sentinel. These SHA-256 digests cover the four decoded 18 × 18 CLI arrays concatenated in row-major order, X, Y, Z as little-endian float32 followed by generations as little-endian uint16.

| Seed | SHA-256 |
|---:|---|
| 0 | `27063ff2c58d21e17691775ac453cce60fc5ce384cba0d2f90ee7bbc6db9baa1` |
| 42 | `af144810ffa6c54702b421aaffee704af75f0ee9b2223d3fd062d40de4596ab2` |
| 4294967295 | `e4b145666e7fb4b9b501577ceb43c898ae369b77a81aa195f12d5cfaefa57618` |

This checks repeatability on one build with one thread. Surface accuracy and cross-platform reproducibility remain untested. Codex assisted with the tests and this note.
