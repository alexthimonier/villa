# Method and limits

## Task

The operator starts with two traced windings and a reason to expect one intervening surface. Predict a guide in the coordinates of the first mesh without a seed or a middle reference. Its topology and orientation come from that mesh. This assumes a known gap. Adjacent turns, an incorrect winding number, a gap beyond 56 voxels or a strong fold may violate that assumption. Always inspect the CT. No change to a Villa solver is required.

## Public inputs and split

All final rows use [PHerc. 139](https://scrollprize.org/data_browser/PHerc0139) scan 20250728140407 at 9.362 µm, its team TIFXYZ traces, level 1 raw CT and the public level 0 m7 prediction. [Source manifest](reference/sources.json) · [Evaluation choices](evaluation-plan.md)

- Training uses z in [5300,6200) on w037–039 and w048–050. Positive rays use the middle trace for a depth label. Adjacent pairs w037–038 and w048–049 provide negative examples for the presence head.
- Development included w052–054 at [4000,4650), additional strips at [6550,7450) starting at w036, w038, w047 and w053, and earlier experiments on PHerc. 1667. These informed choices such as smoothing, fusion and the reporting threshold. They are excluded from final accuracy.
- The final comparisons use [3200,5000) on the three triplets in the README. The six small networks never trained on these winding IDs or slices. The underlying m7 predictor is external and may have seen these scrolls. Its pretraining is outside this experiment. Positions within each strip are correlated. There are three strips on one scroll.

## Geometry

On the first mesh, require a valid 3 × 3 neighborhood. Take the normalized cross product of the column and row derivatives, smooth normals with a Gaussian of sigma 0.95 cells, then renormalize. Keep locally consistent directions. For each normal, intersect both possible triangulations of the second surface. Require one hit under each choice, an absolute incidence cosine above 0.8, a depth disagreement of at most two voxels and cell perimeter edges no longer than 40 voxels. Average the two distances. The sign of the median hit in the strip sets the default direction. The final depth interval is 10–56 level-zero voxels. Also require a nonzero CT profile.

The optional middle trace is projected independently using the same two triangulations. It is read after the inference inputs have been prepared. Only unique consistent target depths strictly inside the endpoints contribute to accuracy. The reference is another tracing, with possible mesh errors. No target is used to set the normals, eligibility, smoothing, origin positions or confidence.

## Learning and combining estimates

The [reader](io/prepare.py) samples five parallel CT profiles at distances −8 through +64 level-zero voxels, once per voxel. One ray is central and four are translated by three voxels along the two tangent axes. VC Reader handles level placement and trilinear sampling. The m7 profile uses the central ray at level 0.

Each MLP uses gap width and neighborhood summaries. The CT estimator receives relative intensities, slopes, across-ray variation and neighborhood features. The m7 estimator receives the m7 intensities and their spatial averages. Features are sampled at fractions of the gap. Both use a two-layer ReLU network (96 and 64 units), a binary presence score and a normalized depth distribution over 41 locations from 10% to 90%. The depth target is a Gaussian of width 1.65 voxels around the masked depth. Only positives contribute to the depth loss. [Training loop](network.py) · [Training data construction](data.py)

For each feature set, average three networks trained for 22 epochs with seeds 3008, 3009 and 3010. Spatial smoothing divides by blurred validity weights. For the combined estimate, average the two depth distributions, then apply 45% raw and 55% Gaussian-smoothed values (sigma 1.15 cells). Multiply by the similarly smoothed m7 intensity divided by 255 plus 0.05, normalize and take the expected depth. The learned m7 comparison uses the same calculation with only the m7 distribution. The CT-only comparison uses the CT distribution without m7 weighting.

The simple m7 baseline chooses the largest response within the central 80% of the interval, breaking ties by proximity to the midpoint. The smoothed baseline mixes 10% of that fractional depth with 90% Gaussian smoothing at sigma 1.15. The CT peak uses the mean of the five profiles within four voxels of the midpoint, excluding points within two voxels of either endpoint. All estimates are scored on the same rays. These are local baselines. This is not a comparison with an entire GrowPatch or spiral fitting workflow.

## Evaluation

[Scores](reference/scores.csv) give absolute depth error in level-zero voxels. `fixed_by_proposal` counts locations above eight for that row's method and at or below eight for the combined estimate. `added_by_proposal` reverses that condition. `lower_blocks` counts fixed 32-column blocks with lower mean error for the combined estimate, including partial blocks where present. No threshold on confidence was used in these rows.

The area diagnostic sums the two triangles of each fully scored reference quad whose four errors are at most three. `largest3_mm2` uses edge-connected components of that quad mask. This reference is resampled on the first grid. The area is neither unique newly unwrapped papyrus nor a reading measurement. `flips` checks both triangle orientations against the first mesh and against one another for the upper-left to lower-right diagonal. No local flips occurred in the combined guides. A global self-intersection or a jump to another layer remains possible.

[Controls](reference/controls.csv) report the fraction above the CT presence threshold of 0.9. Among nominally adjacent pairs the counts are 390/16,678, 23/20,902 and 112/3,782. Only 2,637 of 25,645 eligible rays across w041–043 passed. A prior [independent observation](https://github.com/ScrollPrize/villa/issues/1547#issuecomment-6294166000) indicates that w042 may substantially coincide with w041. A high score is not a depth-accuracy certificate. An earlier PHerc. 1667 control passed 732/3,780 adjacent rays. Avoid extrapolating these settings across scans.

## Failure case

The [previously reported overlap of w045 and w046](https://github.com/ScrollPrize/villa/issues/1547) motivated an exploratory check between w045 and w047. Another agent had previously marked 36 material intervals in one registered fine-CT window at roughly XYZ (3035, 2335, 4099) on the 9.362 µm frame. The annotations came from the 2.399 µm scan 20260102150214. They are neither expert ground truth nor independent windows. The [per-ray record](reference/annotation-check.csv) is a supplementary historical check. The original annotation workflow is separate from the reproducible three-triplet evaluation.

The combined guide lay in just one interval, outside 34, with one missing intersection. CT alone hit none. This prototype does not establish a recovered w046. We have no evidence of new readable text.
