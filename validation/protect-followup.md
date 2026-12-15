# Protected corrections across two PHerc. 800 growth runs

Codex ran these checks on a 21 × 20 crop of the PHerc. 800 m7 example from [PR #3009](https://github.com/ScrollPrize/villa/pull/3009). The same point correction ran twice, with three generations of growth to the left and then three upward. Each run closed the store and reopened the new surface. The correction target comes from a second trace. Its anatomical accuracy is unknown.

| After | Visible vertices | Grid offset for this run | Largest displacement of the four witnesses, free / protected | Target distance, free / protected |
|---|---:|---|---:|---:|
| Input | 419 | — | 0 / 0 | 21.800 / 21.800 |
| Left | 479 | [5, 2] | 48.183 / 0 | 0.007 / 1.035 |
| Up | 551 | [2, 3] | 46.893 / 0 | 0.011 / 1.035 |

Distances are in voxels. Displacements compare stored XYZ against the input after adding the cumulative offsets to the indices. Target distance is the minimum over visible surface triangles, splitting each quad from top left to bottom right. Both runs grew the same number of vertices. Protecting the four witnesses limited the fit to the target.

A separate excluded cell remained masked and marked throughout. Its hidden position shifted by 0.247 voxel during the protected corrections. [Restoring the pre-edit revision](restore-correction.cpp) reproduced all six input arrays, including hidden XYZ. Exporting the retained edited revision reproduced all six edited arrays.

## Reproduce

Use the [PHerc. 800 dataset](https://scrollprize.org/data_browser/PHerc0800), with `volume` and `normals` pointing to the matching `.zarr` and `.normal-grids` directories named `20250521135224-surface-20260413222639-surface-m7-L0-th0.2`. Start in an empty directory.

```sh
export OMP_NUM_THREADS=1
printf '{"mode":"seed","generations":18,"min_area_cm":0.002,"step_size":20,"thread_limit":1,"voxelsize":8.64,"normal_grid_path":"%s"}\n' "$normals" > source.json
vc_grow_seg_from_seed -v "$volume" -p source.json --rng-seed 42 --seed 5144 5123 8632 -t grid --segment-name initial
```

This produced a 38 × 38 grid on macOS arm64. Crop its coordinate and generation arrays with Python, NumPy and OpenCV.

```python
import cv2, json, numpy as np
from pathlib import Path
out = Path("masked")
out.mkdir()
for name in ("x", "y", "z", "generations"):
    a = cv2.imread(f"grid/{name}.tif", -1)[10:30, 10:31]
    assert cv2.imwrite(str(out / f"{name}.tif"), a)
m = json.loads(Path("grid/meta.json").read_text())
for key in ("area_cm2", "area_vx2", "bbox", "elapsed_time_s", "max_gen"):
    m.pop(key, None)
(out / "meta.json").write_text(json.dumps(m))
exclusions = np.zeros((20, 21), np.uint8)
exclusions[5, 5] = 255
assert cv2.imwrite("masked/growth_exclusions.tif", exclusions)
assert cv2.imwrite("masked/mask.tif", 255 - exclusions)
```

Use a fresh store per trial. Set `uuid` to the input surface UUID from `masked/meta.json`. Start `params.json` from `source.json`, change `generations` to 8 and `min_area_cm` to 0, and set `grow_steps` to 3 and `growth_directions` to `["left"]`. The relative step count takes precedence. For the protected trial only, add `"protected_vertices":[[13,7],[17,7],[15,5],[15,9]]`.

```sh
vc_object_ingest --db case.vcobj --author test --surface masked --volume-uuid 20250521135224 --scale-factor 1 --no-progress
echo '{"vc_pointcollections_json_version":"1","collections":{"1":{"name":"restore seed","anchor2d":[15,7],"points":{"1":{"p":[5222.23876953125,5102.52197265625,8542.8173828125]}}}}}' > corr.json
vc_grow_seg_from_seed -v "$volume" --volume-uuid 20250521135224 --store case.vcobj --surface "$uuid" --resume-opt skip --rng-seed 42 -p params.json --correct corr.json
```

Set `uuid` to the printed `surface_uuid`. Read `grid_offset` from that object's metadata and add it to `anchor2d` and each protected pair. Here the anchor became `[20,9]`. Change `growth_directions` to `["up"]` and repeat only the final command. Use the exporter from [PR #3006](https://github.com/ScrollPrize/villa/pull/3006) to inspect each output with `vc_object_export --db case.vcobj --uuid "$uuid" --output "$out"`.

## Checks without growth

Four additional tests applied a correction beside each edge of the crop with zero growth steps. Each edge vertex stayed fixed. The adjacent vertices moved 6.26 to 7.92 voxels. Comparing against a padded run with the same generation limit gave identical XYZ, masks, exclusions and generations after removing the padding. The original 38 × 38 protected example also matched its previous XYZ exactly.

A local harness ran the VC3D correction worker twice on the crop, with a zero offset each time, then restored both snapshots through the editor's undo history. All six arrays matched the input. A masked selection failed without changing XYZ. The interactive keyboard shortcut and the full GUI save sequence remain untested.
