## Recheck the PHerc. 814 release example

This follow-up uses daskaersan’s [vc-inpaint-trust v0.1.0 worked example](https://github.com/daskaersan/vc-inpaint-trust/releases/tag/v0.1.0). The trust model was fitted on this papyrus. The question is whether a native export can reproduce the tool’s output including pre-existing gaps. The original holes in the mesh lack a reference for fill accuracy.

Use the [paired replay](https://github.com/alexthimonier/villa/tree/9ff2eed4d3556f6215e950d07743a015668fb3f9/validation/inpaint-export) through the `audit.py reproduce` step. From that directory, with `INPAINT_DATA` set as in the main instructions and `VERIFY` set to the absolute path of `verify814.py`, use the commands below. This check needs NumPy and OpenCV for Python. The m7 and CT reads require network access.

```sh
pair=reproduce/example-PHerc0814-20250925161630
example="$INPAINT_DATA/vc-inpaint-trust-example-PHerc0814"
python3 -B "$VERIFY" "$example" "$pair"
pred=s3://vesuvius-challenge-open-data/PHerc0814/representations/predictions/surfaces/20250804134230-surface-20260413222639-surface-m7-L0-th0.2.zarr
ct=s3://vesuvius-challenge-open-data/PHerc0814/volumes/20250804134230-9.362um-1.2m-113keV-masked.zarr
OMP_NUM_THREADS=2 bin/vc_inpaint_second_opinion "$pair/fixed/scored" --prediction "$pred" --ct "$ct" --out out814
python3 -B "$VERIFY" "$example" "$pair" --result out814 --gaps my-gaps.csv
```

As a separate negative control, the base export should exit with unverified support flags and ask for the original surface.

```sh
OMP_NUM_THREADS=2 bin/vc_inpaint_second_opinion "$pair/base/scored" --prediction "$pred" --ct "$ct" --out before814
```

The check compares all five native input TIFFs between versions, confirms the exact XYZ values and support channel against the release, and checks that previously valid coordinates stayed fixed. Each added cell is either in a simulated hole if present on the unpunched trace, or pre-existing if absent. We independently remove all invalid components touching the grid border and require the remaining four-connected components to match these masks. A diagonal contact joins two gaps if eight-connectivity is used.

The arrays named `support` count supported, weak and unsupported positions. The separate `trust` counts are trusted, check and do not read. The tool can flag a position even if the native support flag is valid. Neither classification establishes the identity of the sheet.

Giorgio Angelotti et al., [Vesuvius Challenge – CT Scans of Herculaneum Papyri](https://scrollprize.org/data#how-to-cite), PHerc. 814 scan `20250804134230`, via daskaersan’s tracer outputs, [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/). Codex prepared and ran the checks.
