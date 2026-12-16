# Reproduce the additional comparisons

Use the [original Winding Gap release](https://github.com/alexthimonier/villa/tree/9faa9eb573552badd173ccc8eb310143ba5d60f2/segmentation/winding-gap) and its six weights. Build the original readers as in [the IO notes](https://github.com/alexthimonier/villa/tree/9faa9eb573552badd173ccc8eb310143ba5d60f2/segmentation/winding-gap/io). Set `WG` to the directory containing `predict.py`. Run the following in the directory containing this file. Python, OpenCV, NumPy, the reader binaries and sufficient local disk space are required. The commands read public m7 and CT chunks and may transfer several GB.

```sh
export VECLIB_MAXIMUM_THREADS=1 OPENBLAS_NUM_THREADS=1
mkdir -p work/cache
python3 -B reproduce.py extension work/extra --code "$WG" --data work/data --cache work/cache --download
python3 -B reproduce.py followup work/next --code "$WG" --data work/data --cache work/cache --download
```

With populated caches, omit `--download` for offline use. Each output directory must be new. Pass `--bin DIR` to specify another folder containing `mesh`, `fast` and `longrays`. The two stages are separate. Each uses the frozen reader, predictions and scoring routines. The script first exports all guides, then prepares a second copy of each pair offline and checks that adding the middle reference leaves every original input byte unchanged. The score comparison prints whether the CSVs are byte-identical. Floating-point kernels can vary by platform.

The experimental halfway guide also works with a new pair that was prepared by the original `io/prepare.py` without `--target`. Adjust the last argument to the spacing of the first surface.

```sh
python3 -B propose.py "$WG" MY_PREPARED_PAIR MY_NEW_OUTPUT --mesh "$WG/io/mesh" --step 20
```

The guide has no ink channel. Inspect the fibres and XY cross-sections before using any proposed coordinates. A plausible average of two depths can lie in empty space or follow the wrong sheet. For licensing and attribution see the [original code license](https://github.com/alexthimonier/villa/blob/9faa9eb573552badd173ccc8eb310143ba5d60f2/segmentation/winding-gap/LICENSE) and [data credits](https://github.com/alexthimonier/villa/blob/9faa9eb573552badd173ccc8eb310143ba5d60f2/segmentation/winding-gap/CREDITS.md). New scripts use MIT. Derived data use CC BY-NC 4.0. Codex prepared and ran the experiments.

To locate orientation warnings after the second stage, run the following command. Each row gives the top-left grid index and the center of the quad in level-zero XYZ voxels. The diagonal is top-left to bottom-right. The script reads the float32 TIFXYZ back with VC Reader. The score routine uses the pre-export coordinates. The counts agreed here.

```sh
python3 -B inspect_quads.py work/next --code "$WG" > local-warnings.csv
```
