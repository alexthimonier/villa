# How much surface data has to travel with one Inpaint export?

For a recipient who lacks the pre-fill trace, [Villa #3006](https://github.com/ScrollPrize/villa/pull/3006) lets [vc-inpaint-trust v0.1.0](https://github.com/daskaersan/vc-inpaint-trust/tree/v0.1.0) identify the fill directly from a scored export. Across 29 independent handoffs, the ZIP payload fell from **26,817,744 to 13,806,819 bytes**, a reduction of **48.52%**. The filled surfaces gained 6,137 bytes of metadata in total. The difference comes from leaving out 29 pre-fill directories.

If the recipient already has the matching trace, there is no such transfer saving. Sending the filled surface alone costs **2,216 additional ZIP bytes** across these 29 exports. The new summary still lets the model use the tracer's support flags.

These measurements use the December 18 replay. Both variants now carry the fill name and run statistics. The [December 16 package](https://github.com/alexthimonier/villa/tree/8ac7fed30dc85b0ea2ba8adb1bdbc8de82cf8e47/validation/inpaint-export/five-papyri/footprint) retains the earlier measurements.

## Measured payloads

Each row sums independent deliveries in bytes. Percentages use the total before correction as the denominator.

| Papyrus | Runs | Before | After | Fewer bytes | ZIP before | ZIP after | Fewer ZIP bytes |
|---|---:|---:|---:|---:|---:|---:|---:|
| PHerc. 9B | 11 | 15,262,943 | 7,847,893 | 48.58% | 14,865,201 | 7,619,880 | 48.74% |
| PHerc. 139 | 3 | 5,052,402 | 2,628,614 | 47.97% | 4,906,807 | 2,545,340 | 48.13% |
| PHerc. 800 | 8 | 1,401,908 | 721,077 | 48.56% | 1,372,065 | 704,796 | 48.63% |
| PHerc. 814 | 1 | 1,961,026 | 1,044,960 | 46.71% | 1,901,037 | 1,010,099 | 46.87% |
| PHerc. 1447 | 6 | 3,907,838 | 1,983,816 | 49.23% | 3,772,634 | 1,926,704 | 48.93% |
| **Total** | **29** | **27,586,117** | **14,226,360** | **48.43%** | **26,817,744** | **13,806,819** | **48.52%** |

[Per-run CSV](measured/cases.csv) · [Per-papyrus CSV](measured/summary.csv) · [Verification log](verified.log)

The [release data](https://github.com/daskaersan/vc-inpaint-trust/releases/tag/v0.1.0) cover 28 completed archive runs and the PHerc. 814 worked example. There are 21 distinct segments. Different masks of the same segment count separately. The totals include duplicate files, with no cross-run deduplication. No transfer or human work was timed. Real traffic depends on sharing, caching and packaging. CT and prediction volumes, local object stores, executables, network overhead and filesystem allocation are excluded.

## Exactly what was compared

- **Before** includes the base filled export in `fill.tifxyz/` plus the original trace in `original.tifxyz/`. Each original trace here contains exactly `meta.json`, `x.tif`, `y.tif` and `z.tif`. All 29 have no separate mask.
- **After** includes the fixed filled export alone. In both versions the script excludes the four second-opinion outputs `inpaint_trust.tif`, `inpaint_risk.tif`, `inpaint_drift.tif` and `inpaint_drift_status.tif`. It keeps all other files, including `inpaint_support.tif` and any mask. Every retained TIFF pair is byte-identical. Only the support summary changes in the parsed metadata. The file count goes from 346 to 230.
- **Compression** uses a separate in-memory ZIP per delivery, with DEFLATE level 6, sorted file names within each folder, identical folder names across variants, fixed timestamps and permissions, and no directory records. Raw sizes sum actual file lengths. ZIP sizes include entry headers and the central directory.
- **Smaller original metadata** tests a more conservative comparison. The script replaces only the pre-fill metadata in memory with a compact JSON object containing its two original scale values. This lowers the old total to 27,523,448 raw bytes or 26,795,755 ZIP bytes. The reductions are then 48.31% and 48.47%, respectively. This is a sensitivity check on the four-file TIFXYZ input. A custom delta format could have different costs.

## What the consumer can do

The [CLI](https://github.com/daskaersan/vc-inpaint-trust/blob/v0.1.0/src/apps/vc_inpaint_second_opinion.cpp#L96-L150) reads both surfaces through Villa. Its [TIFXYZ reader](https://github.com/ScrollPrize/villa/blob/2546c088cca73607fcbfd2a657177c39524183cf/vc_reader/src/cpp/tifxyz/tifxyz.cpp#L178-L195) reads [metadata with two positive scale values](https://github.com/ScrollPrize/villa/blob/2546c088cca73607fcbfd2a657177c39524183cf/vc_reader/src/cpp/tifxyz/tifxyz.cpp#L438-L465), opens all three coordinate planes and honors any mask. A mask that affects validity must travel with other datasets.

Before correction, omitting `--original` makes the CLI refuse these exports. Supplying the trace lets the CLI locate added vertices, but the missing metadata still causes it to substitute “unsupported” for every filled cell. The CLI warns against treating these classes as comparable to a run with verified flags. After correction, the [consumer](https://github.com/daskaersan/vc-inpaint-trust/blob/v0.1.0/src/lib/InpaintSecondOpinion.cpp#L1180-L1189) can use the flags and derive its comparison grid by marking the filled cells invalid. The footprint test measures the data for those two paths. Reproducing reference scores requires a separate run against the intended prediction and CT volumes.

The optional native probe evaluated all 29 pairs with full and compact pre-fill metadata on private output-free copies. The four combinations per run give 116 probe invocations. It checked the added-cell count, geometric fingerprint and flag status with and without pre-fill validation. The base status was `unverified` and the fixed status was `used` throughout. On the first run, removing each of the four original files in turn made loading fail. The probe does not run the scoring model.

## Reproduce

Use the paired output directory from the export interoperability replay. It contains `paired.csv` and one directory per row, each with `base/{scored,punched}` and `fixed/{scored,punched}`. The [measurement script](footprint.py) uses the Python standard library and reads those exports without modifying them. Use a fresh output directory.

```sh
python3 -B footprint.py "$PAIRED" --out rerun
cmp measured/cases.csv rerun/cases.csv
cmp measured/summary.csv rerun/summary.csv
```

For the additional loader and support checks, use the compiled `probe` from the same interoperability replay.

```sh
python3 -B footprint.py "$PAIRED" --out checked --probe "$PROBE"
cmp measured/summary.csv checked/summary.csv
```

Two runs produced the same CSVs with Python 3.15.2 and zlib 1.2.12. ZIP sizes can vary across compression libraries. The CSV columns prefixed `compact_` refer to the scale-only sensitivity check. The columns prefixed `added_summary_` compare just the filled exports. Codex assisted with the measurement and ran these checks.
