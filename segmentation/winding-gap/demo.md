# Offline integration test

From the directory containing `predict.py`, run the following command with Python, NumPy and OpenCV. No compilation, downloads or native Villa tools are needed.

```sh
python3 -B smoke_test.py
```

The 32 × 32 crop uses rows 104–135 and columns 64–95 of PHerc.139 w031, centered at zero-based row 120 and column 80. The predictor receives a mask, endpoint spacing from w031 at depth zero to w033, and CT and m7 profiles. It runs in a temporary directory without the middle-winding file. The script checks NumPy reads during inference, then loads w032 separately for scoring.

| Method | Mean absolute error in voxels | 95th percentile | Within 3 | Over 8 |
|---|---:|---:|---:|---:|
| m7_smooth | 2.88889 | 8.32673 | 658 | 62 |
| combined | 2.61394 | 7.49039 | 666 | 35 |

All 1,024 rays are scored. The combined estimate resolves 43 deviations over eight voxels and adds 16. The test checks individual depths, a position-weighted checksum and errors with an absolute tolerance of 0.0002 voxel per depth. **This is an integration check only.** Cropping changes the smoothing boundaries, so the scores differ from full-window evaluation.

To regenerate from the prepared final-evaluation pair, including its withheld `31-32.npy`, use a fresh output filename.

```sh
python3 -B smoke_test.py --make work/final/pair-31 --file rebuilt.npz
python3 -B smoke_test.py --file rebuilt.npz
```

Data from Giorgio Angelotti et al., *Vesuvius Challenge – CT Scans of Herculaneum Papyri*, PHerc.139. Cropped and resampled profiles and depths, CC BY-NC 4.0.
