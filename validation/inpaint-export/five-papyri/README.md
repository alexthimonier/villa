# Reproduce Inpaint checks from one exported surface

**[Download the six clean inputs and verification scripts](inpaint-export-check.zip?raw=1)** · [SHA-256](inpaint-export-check.zip.sha256) · 2.92 MB. Unzip before following the commands below. The checker executable and public volumes are separate.

With the [VC3D export fix](https://github.com/ScrollPrize/villa/pull/3006), a recipient can ask [vc-inpaint-trust v0.1.0](https://github.com/daskaersan/vc-inpaint-trust/releases/tag/v0.1.0) to review a repair without also receiving the pre-fill geometry. The summary ties the support channel to the selected revision. The prediction and CT volumes are still needed.

We regenerated **24 of 24 reference TIFFs byte for byte** on six exports from five papyri, covering 18,715 positions. The old export alone was refused in every case. The four answer rasters and the pre-fill geometry were excluded from every clean input. The public volumes were read at scoring time.

**What changes for a tracer?** In a separate measurement of 29 separately packaged exports covering 21 segment IDs, the corrected export alone occupied 14.27 MB versus 27.63 MB for the earlier export plus the pre-fill surface. That is 48.35% fewer bytes under this delivery scenario. Providing the original trace to the old workflow still leaves the support flags unverified. If the recipient already has the exact pre-fill surfaces, sending only the corrected exports adds 6,137 bytes overall. These are [measured package sizes](footprint/README.md). No user time or network savings were observed directly.

## Quick check

Use Python 3.10+ and the standard library in the unzipped directory. The first command checks the input files offline. The second runs the existing `vc_inpaint_second_opinion` executable on the smallest example. It reads public Zarr chunks over the network and requires a new output directory. Set `--cli /path/to/vc_inpaint_second_opinion` if needed.

```sh
python3 -B check_export.py all
python3 -B check_export.py 800 --run check800
```

The program reconstructs the base version by replacing only metadata. It tests refusal, runs the restored export and checks the reported counts, measured drift coverage and output digests. To check a previous result without network access, use `python3 -B check_export.py 800 --check check800/after`. The inputs include public file locations, metadata and expected hashes. No executables or score rasters are bundled. The base and corrected exports keep the same UUID. Compare them in separate directories.

## Reference outcomes

Use any key below instead of `800`. The two 1447 cases deliberately cover different alignment outcomes. The earlier 800 example appears once in these totals.

| Key | Segment | Alignment | Filled | Trusted | Check | Do not read | Measured drift |
|---|---|---:|---:|---:|---:|---:|---:|
| 9B | 20250919131642 | 0.644 | 441 | 27 | 350 | 64 | 441 |
| 139 | 20260302000001 | 0.761 | 1,323 | 538 | 589 | 196 | 1,323 |
| 800 | 20251028220955 | 0.833 | 197 | 165 | 32 | 0 | 197 |
| 1447 | 20250702235910 | 0.845 | 308 | 222 | 67 | 19 | 308 |
| 1447-low | 20260928183143 | 0.323 | 3,940 | 0 | 0 | 3,940 | 3,850 |
| 814 | 20250925161630 | 0.805 | 12,506 | 4,186 | 4,335 | 3,985 | 12,505 |

- The five held-out runs use the smallest aligned case with complete drift measurements on each papyrus plus the only misaligned case. The latter must keep all 3,940 positions in “do not read”. Restoring a support summary leaves the independent alignment decision in place. The archive reports were already known before selection.
- PHerc. 814 is a separate worked example on a training scroll. Its older support summary lacks a `status` field. The checker used it. Among its 12,506 positions, 3,686 lie in 29 pre-existing holes with no reference geometry. [Gap analysis and original check](https://github.com/alexthimonier/villa/tree/ca5e25a0bfb0c61bfd82eb800fd22e8fcd5badbe/validation/inpaint-export/example-814).
- The six cases have 18,624 measured drift values. The full check covers six of the 29 scored exports. The other 23 have input checks only. All six result sets were checked against the public reference hashes. A byte difference on another build warrants a decoded pixel comparison before drawing a conclusion. These tests establish interoperability and reproducibility on the tested build. They do not measure ink quality or demonstrate use by a separate tracer.

## Rebuild from the archive

Run the [native paired export procedure](https://github.com/alexthimonier/villa/tree/ca5e25a0bfb0c61bfd82eb800fd22e8fcd5badbe/validation/inpaint-export) through `audit.py reproduce`. Set `HELDOUT` to the extracted `vc-inpaint-trust-heldout-2026-12` directory, `PAIRED` to `reproduce`, and `CLI` to the v0.1.0 executable. The first command reads public data. The second checks the five held-out results locally. Use the separate linked PHerc. 814 procedure for the sixth.

```sh
python3 -B clean_replay.py "$HELDOUT" "$PAIRED" new-run --execute "$CLI"
python3 -B clean_replay.py "$HELDOUT" "$PAIRED" new-run --check
```

[Selection](plan.md) · [Five new comparisons](results.csv) · [Expected and actual digests](output-hashes.json) · [Transfer assumptions](footprint/README.md)

## Credits

Giorgio Angelotti et al., [Vesuvius Challenge – CT Scans of Herculaneum Papyri](https://scrollprize.org/data#how-to-cite). Daskaersan provided the [external checker, filled traces and reference results](https://github.com/daskaersan/vc-inpaint-trust/releases/tag/v0.1.0). Each case identifies its source. Adaptations include native store exports, exclusion of output channels, repackaging, transfer calculations and verification. Derived data use [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/). New code uses [MIT](LICENSE). Upstream software retains its own terms. Codex assisted Alexandre Thimonier with implementation, local testing on macOS arm64 and documentation.
