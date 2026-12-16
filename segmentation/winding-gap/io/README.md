# Native surface and CT data for winding-gap

Both commands use the C++ [VC Reader API](https://github.com/ScrollPrize/villa/tree/main/vc_reader). They stream native-endian data in row-major order. Diagnostics go to stderr. Only the test and build scripts need Python 3, with no external Python packages.

## Build and test

For an existing Volume Cartographer build with shared VC Reader, set `VILLA_BUILD` to the directory containing `CMakeCache.txt` and `reader/`. This path was tested on macOS arm64 with LLVM and Homebrew dependencies. The script reuses the configured compiler, source and library paths. It builds `mesh` and `fast` beside the sources.

```sh
python3 -B build.py "$VILLA_BUILD"
python3 -B test_io.py
```

With a separately installed VC Reader CMake package, use `cmake -S . -B build -DCMAKE_PREFIX_PATH="$VC_READER_PREFIX"`, then `cmake --build build` and `ctest --test-dir build`. This alternative links the public `vc_reader::reader` target. Use `build/mesh` and `build/fast` in the examples. The installed-package variant was not tested here.

## TIFXYZ

```sh
./mesh read grid.tifxyz > grid.bin
```

The first eight bytes are two signed int32 values, rows then columns. They are followed by rows × columns interleaved XYZ triples of float32 in level-zero voxel coordinates. A missing or masked vertex reads as (-1, -1, -1). Writing consumes only the triples on stdin, with no shape header. For a grid sampled every 20 voxels, the following creates a new TIFXYZ directory with scale 0.05 on both axes.

```python
import struct, subprocess
from pathlib import Path

grid = Path("grid.bin").read_bytes()
rows, cols = struct.unpack_from("=ii", grid)
subprocess.run(
    ["./mesh", "write", "copy.tifxyz", str(rows), str(cols), "20"],
    input=grid[8:],
    check=True,
)
assert subprocess.check_output(["./mesh", "read", "copy.tifxyz"]) == grid
```

The geometry stream carries coordinates and validity only. The writer sets the scale from the step, generates new metadata and marks the guide as experimental. It rejects existing outputs, malformed lengths and invalid dimensions.

## CT profiles

```sh
printf '%s\n' "$PWD/rays-52" > jobs.txt
OFFLINE_CT=1 ./fast "$URL" 1 "$CACHE" jobs.txt .replayed
```

Use one prefix per line, without the `.xyz` extension. Each input file contains only finite, valid XYZ float32 triples in level-zero voxel coordinates. The sampler converts XYZ to the selected level's ZYX frame, samples the uint8 CT linearly, and writes one float32 intensity per point to the prefix plus the suffix. Choose a fresh suffix distinct from `.xyz` because output files are opened for writing. Discard partial files if the program exits with an error. When `OFFLINE_CT` is set, even to zero, VC Reader uses cached data only. Unset the variable to permit remote reads and cache writes.

To test a real local TIFXYZ and a cached volume against existing `rays-52.xyz` and `rays-52.f32` files, run the command below. It uses a temporary output prefix and forces offline mode.

```sh
python3 -B test_io.py --mesh "$W052" --step 20 --ct "$URL" 1 "$CACHE" "$PWD/rays-52"
```

On PHerc. 139 segment 20260227000000, the 385 × 488 grid survived a binary round trip. All 6,019,215 profile samples at level 1 matched the reference bytes. The empty-cache test failed as expected. These checks cover serialization and sampling only.
