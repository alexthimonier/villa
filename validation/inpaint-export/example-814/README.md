# PHerc. 814 checks on 29 pre-existing gaps and 20 punched holes

The [#3006](https://github.com/ScrollPrize/villa/pull/3006) native export reproduced all four published TIFFs of the [vc-inpaint-trust v0.1.0 example](https://github.com/daskaersan/vc-inpaint-trust/releases/tag/v0.1.0) **byte for byte without the pre-fill surface**. The base export without that surface was refused. Both tests used segment `20250925161630` and the public m7 and CT volumes. The corrected export contained only the five input TIFFs and metadata.

| Gap type | Gaps | Filled cells | Trusted | Check | Do not read |
|---|---:|---:|---:|---:|---:|
| Pre-existing | 29 | 3,686 | 448 | 615 | 2,623 |
| Punched | 20 | 8,820 | 3,738 | 3,720 | 1,362 |
| Total | 49 | 12,506 | 4,186 | 4,335 | 3,985 |

The tool used the saved support channel and reported alignment 0.805. It measured drift on 12,505 cells. The one cell without usable signal was classified as do not read in the pre-existing gap at rows 141–172 and columns 600–616. The unpunched trace was used to separate gap types after scoring. It has no reference positions for the 29 pre-existing gaps. This is a compatibility check on an example from the trust model’s training scroll.

[Reproduction steps](steps.md) · [Results and reference matches](comparison.json) · [Gap counts with inclusive zero-based bounds](gaps.csv) · [Verification script](verify814.py) · [Input checks](inputs.json)

Codex ran these checks using the public example by daskaersan. See the [data credits and terms](steps.md).

The new verification script is available under the [MIT license](LICENSE). The derived tables and reports use [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/). The upstream software retains its own license.
