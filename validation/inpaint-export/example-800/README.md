# Recheck PHerc. 800 with vc-inpaint-trust

[Download the inputs (83 KB)](pherc800.zip?raw=1) · [Expected output hashes](../reference-800.sha256) · [Full experiment](../README.md)

Can an existing [vc-inpaint-trust v0.1.0](https://github.com/daskaersan/vc-inpaint-trust/releases/tag/v0.1.0) build reproduce the four published TIFFs for segment `20251028220955` from the [#3006](https://github.com/ScrollPrize/villa/pull/3006) export alone? This is the `runs` case with 197 filled cells. The `runs_r6` case has a different mask.

On December 17, [daskaersan reproduced all four output hashes on Linux](https://github.com/ScrollPrize/villa/pull/3006#issuecomment-7810569468) with and without `--original` using the [first ZIP](https://github.com/alexthimonier/villa/tree/9ff2eed4d3556f6215e950d07743a015668fb3f9/validation/inpaint-export/example-800). That replay also revealed that the example still described the pre-fill trace. The December 18 ZIP below carries the fill name (`fill`), generation count (0) and elapsed time (69.666496079 seconds) in both metadata files. All seven input TIFFs and the expected output hashes are unchanged. The independent check covers the first ZIP only.

The ZIP contains a native surface, the base export’s metadata, provenance and SHA-256 digests. It omits the pre-fill surface and all four output TIFFs. The CLI will read m7 and CT chunks from the public bucket. Use a fresh directory, with `vc_inpaint_second_opinion` on your PATH. On macOS use `shasum -a 256` in place of `sha256sum`.

```sh
echo 'b68fabac527b1d606d0cf16a28d17bbc2c6a9c2e91745e0a576836919fb1bdc4  pherc800.zip' | sha256sum -c -
unzip pherc800.zip
cd pherc800
sha256sum -c inputs.sha256
pred=s3://vesuvius-challenge-open-data/PHerc0800/representations/predictions/surfaces/20250521135224-surface-20260413222639-surface-m7-L0-th0.2.zarr
ct=s3://vesuvius-challenge-open-data/PHerc0800/volumes/20250521135224-8.640um-1.2m-116keV-masked.zarr
OMP_NUM_THREADS=1 vc_inpaint_second_opinion fixed.tifxyz --prediction "$pred" --ct "$ct" --out out
(cd out && sha256sum -c ../expected.sha256)
```

Expected in `out/second_opinion.json` — `tracer_support.status` is `used`, alignment is 0.833, drift was checked on 197 cells, and the counts are **165 trusted, 32 check, 0 do not read**. All four hashes matched on macOS arm64. If a different encoder changes a hash, compare decoded pixels against the release before interpreting the difference.

## Optional control

The seven input TIFFs are byte-identical across the two native exports. The base metadata lack the saved Inpaint summary. Run this once in the same directory to reconstruct the base input.

```sh
cp -R fixed.tifxyz base.tifxyz
cp base-meta.json base.tifxyz/meta.json
OMP_NUM_THREADS=1 vc_inpaint_second_opinion base.tifxyz --prediction "$pred" --ct "$ct" --out before
```

The expected result is a nonzero exit with unverified support flags and a request for `--original`. This checks the handoff of the selected revision. It gives no evidence about anatomical accuracy.

## Source

Giorgio Angelotti et al., [Vesuvius Challenge – CT Scans of Herculaneum Papyri](https://scrollprize.org/data#how-to-cite), PHerc. 800 scan `20250521135224`. Derived data under [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/). The input is daskaersan’s public [held-out release](https://github.com/daskaersan/vc-inpaint-trust/releases/tag/v0.1.0), `data/runs/PHerc0800/20251028220955/fill.tifxyz`, re-exported via the native store. The four reference hashes come from that original release. Codex prepared and tested this example.
