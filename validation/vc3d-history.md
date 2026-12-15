# PHerc. 814 — clearing one Inpaint flag in VC3D

The [worked example](https://github.com/daskaersan/vc-inpaint-trust/releases/tag/v0.1.0) for segment `20250925161630` contains 12,506 scored cells. After clearing one support flag and saving through VC3D, the control exported 12,505 flags alongside a summary that still claimed 12,506. The fix removes that stale summary from the edited export and preserves it on the imported revision.

| Export | Flags | Summary in meta.json | Max XYZ / generation difference |
|---|---:|---|---:|
| Imported v1 | 12,506 | Original | 0 / 0 |
| Edited v2, control | 12,505 | Original, stale | 0 / 0 |
| Edited v2, fixed | 12,505 | Absent | 0 / 0 |
| v1 selected after edit | 12,506 | Original | 0 / 0 |
| Undo saved as v3 | 12,506 | Absent | 0 / 0 |
| v2 selected after undo | 12,505 | Absent | 0 / 0 |
| v1 selected after undo | 12,506 | Original | 0 / 0 |

The edited exports differ in just one JSON field, `inpaint_support`. The first save writes a mask matching all 94,277 valid vertices. The geometry and generations match the input in every export. Undo restores the original raster without rescoring the fill.

## Reproduce

Use `fill.tifxyz` from `vc-inpaint-trust-example-PHerc0814.tar.gz` (SHA-256 `4b88a2d5a272a60a7d8cd9cf95e5596e53985d345cc73349ad1f0de8304e5ebc`). With an existing CMake/Ninja build of Volume Cartographer, set `BUILD` to its build directory and `FILL` to the input TIFXYZ directory. Run beside the probe files, using a fresh output directory.

```sh
ninja -C "$BUILD" test_surface_catalog
python3 vc3d-history-build.py "$BUILD"
./vc3d-history "$FILL" 20250804134230 result
python3 vc3d-history-verify.py "$FILL" result
```

The [C++ probe](vc3d-history.cpp) uses the VC3D objects linked into `test_surface_catalog`. It imports the 258 × 950 grid with history enabled, opens it in `SurfaceCatalog`, clears the flag at zero-based row 30, column 140, and saves a 1 × 1 edit through `SurfaceStoreEdit::snapshotForSave` and `save`. It opens each saved revision in a fresh session. The process retains the undo delta in memory. The test isolates the support channel and leaves XYZ untouched.

The independent decoder uses NumPy and OpenCV. To compare a control run that stops at the expected v2 assertion, pass its output directory as the last argument. The SHA-256 digest of the decoded X, Y, Z and generations arrays concatenated in that order was `93bd3abc1ac7b2ddfaf1bc72fd0aca331b8939f633e69cea9b1c8c20012a6aba` throughout (row-major, little-endian float32 for XYZ and uint16 for generations).

Tested on macOS Apple Silicon. The control used `0397e69567d04ecada77bc806131b6d2afdeccea`, with the tested store and VC3D edit paths identical to `2546c08`. The fixed build used `47ab3243d65e2e990d373038f1d1e10776461c74`. This is a headless persistence test. It does not evaluate the accuracy of the fill. Codex assisted with the probe and this note.
