# Summarize one PHerc. 139 review export

Use [summarize_reviews.py](summarize_reviews.py) after the reviewer has finished comparing the two fragment initializers. **The summary reveals method names**, even if the reviewer exported before revealing the methods in the page. The command reads the complete generated HTML and exactly one JSON export from that page. It uses Python 3 and the standard library, performs no network requests and writes the result to standard output. It does not execute the page, generate observations or reproduce the notes.

```sh
python3 -B summarize_reviews.py revue-pherc139.html "$EXPORT"
```

Set `EXPORT` to the path of a single actual export. Use one snapshot from a review session. A snapshot taken before reveal and another taken after reveal belong to the same comparison. Keep the final agreed snapshot and never add the two. The tool rejects multiple filenames, arrays of exports, concatenated objects, duplicate JSON properties, missing sites and repeated rows. Invalid input exits with status 2 and no summary.

## Reading the result

- `locked` records the reveal state declared by the export. Both states use the original fragment comparison. The point views available after reveal never receive votes.
- `all_sites` covers the 20 presented zones. `without_w042` is the overlapping subset of 16 zones excluding a disputed reference. Do not sum those groups.
- Each answered zone contributes to exactly one category. `smooth_patch_only` and `half_patch_only` are exclusive choices mapped from A or B. `both`, `neither` and `uncertain` stay separate. A tie does not give a vote to both methods.
- `unanswered_zones` uses the one-based zone numbers shown on the page. A note without a selection stays unanswered and contributes to `unanswered_with_notes`. A file containing only notes can therefore have zero answered zones.
- `choice_fingerprint` hashes the page digest and the ordered choice vector, omitting notes, reveal state and the optional method names. It is unchanged when revealing the same answers. Equal fingerprints can also arise from different people choosing the same answers. Edits to choices change the fingerprint. The export format contains no person or session identifiers, so the script cannot identify repeat reviewers or deduplicate separate invocations. It has no cross-file aggregation mode.

## Scope of verification

The validator checks the embedded dataset's SHA-256 digest and the export's matching digest. It also checks the fixed 20-site assignment independently of the embedded checksum. The assignment commitment covers presentation order, site ID, XYZ center and A/B view indices. It is the SHA-256 of compact JSON rows `[id, xyz, order]` in presentation order. The expected rows come from the frozen starting fragments, the rounded center used by the CT sampler, and the two fixed PCG64 permutations in the page generator. Each site must have the four original method names in their original positions. Each numbered export row must match that site and center exactly. An export after reveal must include both matching method names. An export before reveal omits them.

A changed protocol or a partial preview is outside this version's scope. The assignment commitment is not a signature. Keep the trusted original HTML and verify its release checksum separately when available. Structural checks cannot establish who selected an answer, whether methods remained concealed during selection, whether any person reviewed a site or which sheet the surface follows. Nearby views may be correlated. A single file supports descriptive counts only.

## Tests

```sh
python3 -B test_summarize_reviews.py -v
```

The [test suite](test_summarize_reviews.py) uses a separate synthetic assignment and artificial inputs in memory or a temporary directory. If the full `revue-pherc139.html` sits alongside the tests, one additional check verifies its assignment without creating any corresponding answers. The test output reports software checks only.
