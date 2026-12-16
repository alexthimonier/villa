# Testing the Winding Gap guide on additional traces

[Original prototype](https://github.com/alexthimonier/villa/tree/9faa9eb573552badd173ccc8eb310143ba5d60f2/segmentation/winding-gap) · [Evaluation protocol](plan-extension.md) · [Extra input hashes](extra-sources.json)

## The published guide can add large deviations

The original model produced slightly lower mean errors in two additional windows on PHerc. 139. On **w057** it also moved **551** positions from an error of at most eight voxels to above eight. Only **372** went the other way. A surface can agree with a trace more closely on average while creating new local errors that need attention.

For both extra windows, we used the original weights and settings, grid step 20 and the original z interval [3200,5000). We used these meshes in separate hole repair experiments. Neither of the two guide predictions used its own middle mesh as an input. All input arrays and exported guides were frozen before adding the evaluation references. w057 and w058 occur as inputs in the other test, so the two tests are correlated.

| Hidden mesh | Matched / eligible | Mean error | Above 8 | Removed / added | Largest connected area within 3, mm² |
|---|---:|---:|---:|---:|---:|
| w057 | 36,224 / 36,734 | 2.153 → 2.116 | 1,239 → 1,418 | 372 / 551 | 703 → 779 |
| w058 | 33,913 / 34,744 | 2.050 → 1.983 | 1,230 → 1,202 | 458 / 430 | 649 → 761 |

Arrows compare smoothed m7 peaks with the original combined estimate. Across the two new windows, errors above eight increased from **2,469 to 2,620**. Limiting the scores to the existing 0.9 CT presence cutoff left 57,385 matched positions and still increased that count from 1,638 to 1,806. Nominally adjacent meshes also produced false positives at that cutoff, including 3,091/29,754 on w056–057.

Across all five windows in this band, including the disputed w042, the combined estimate had 7,257 deviations above eight versus 8,782 for smoothed peaks and 7,000 for the learned m7 estimator. **Excluding w042**, the original combined method improved the smoothed baseline from 3,631 to 3,503 on 111,938 matched positions. It removed 1,292 deviations and added 1,164. The mean absolute depth error went from 1.985 to 1.903 voxels. These are geometric comparisons on one scroll. The size of the connected area is measured on the reference, with all four corners of each quad within three voxels.

[All seven methods on the two extra windows](extension.csv) · [CT presence controls](adjacent.csv) · [Full and filtered comparisons on five windows](coverage.csv)

## A fixed alternative tested in another band

The [optional guide](propose.py) places each vertex halfway between the original combined estimate and the smoothed m7 peak along the same ray. This limits how far the combined estimate moves a tracer away from the simple reference method. The average can still land in a gap. It can also disrupt a good estimate. This option leaves the published default unchanged.

We explored clipping, smoothing and averaging on the five earlier windows. We then selected just this one alternative for a [new comparison](plan-followup.md) in z [7500,8150). We used the same five winding IDs on the same scan, with no change to the six trained networks. We exported all five guides and recorded their hashes before projecting the evaluation traces. Of 54,693 eligible positions, 50,625 had a usable reference. Scores use every such position without confidence filtering.

| Hidden mesh | Matched | Smoothed m7 above 8 | Learned m7 above 8 | Original combined above 8 | Halfway above 8 | Mean error, smoothed → halfway |
|---|---:|---:|---:|---:|---:|---:|
| w027 | 8,352 | 436 | 409 | 338 | 319 | 2.512 → 2.310 |
| w032 | 8,914 | 583 | 732 | 551 | 491 | 2.816 → 2.664 |
| w042 | 6,349 | 829 | 718 | 643 | 735 | 3.624 → 3.469 |
| w057 | 14,966 | 787 | 1,057 | 948 | 794 | 2.493 → 2.485 |
| w058 | 12,044 | 550 | 372 | 359 | 398 | 2.358 → 2.089 |
| All | 50,625 | 3,185 | 3,288 | 2,839 | 2,737 | 2.663 → 2.517 |
| Excluding w042 | 44,276 | 2,356 | 2,570 | 2,196 | 2,002 | 2.525 → 2.380 |

- Relative to the smoothed m7 peak, the halfway guide removed 788 large deviations and introduced 340. This reduces the count by **14.1%** across the band, or **15.0%** excluding w042. On w057 it removed 145 and added 152. A small reduction in mean error still hides this regression.
- Relative to the original combined guide, the halfway guide removed 535 and introduced 433. It performed worse on w042 and w058. On w032 the largest connected well-matched area fell from 92.9 mm² for the smoothed peak to 88.4 mm² for the halfway guide.
- [Five local orientation warnings](inspect.csv) remain among 50,146 complete quads. Inspect these in the CT. In each, the two triangle normals form an angle of at least 90 degrees. One triangle also reverses relative to the first input. These checks cannot rule out a transition to a different sheet elsewhere.
- Results measure agreement with existing meshes. Positions share local structure, the winding identities are reused in disjoint bands, and m7's own training data are outside this experiment. This is a local reproducibility check. No independent adoption, reading gain or previously missing sheet has been established.

[Reproduce and export a guide](usage.md) · [Per-window results](followup.csv) · [Weighted totals](totals.csv) · [Orientation check](inspect_quads.py)

In the new comparison, `fixed_by_proposal` and `added_by_proposal` refer to the halfway estimate relative to each row. In the first two additional windows, these columns refer to the original combined method. The offline replay reproduced all three primary tables byte for byte on the same Mac. See [credits and reuse](usage.md).
