"""Validate one PHerc. 139 review export and summarize the original A/B choices.

Use the generated twenty-site HTML as the assignment reference. Never run its
JavaScript. This command does not collect votes, identify people or pool files.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys


# SHA-256 of compact JSON [[id, xyz, order], ...] in presentation order.
# Computed independently of the HTML from the frozen starts, scan.py's center
# definition and make_review.py's PCG64(20261216) permutations.
ASSIGNMENT_SHA256 = "439366a2ed026c92c24743026e290858d4166b51d599ff6a3e8d19448bc0a92b"
VIEWS = ("peak_point", "half_point", "smooth_patch", "half_patch")
CHOICES = ("A", "B", "both", "neither", "uncertain", None)
IDS = {f"{band}-{w}-{side}" for band in "AB" for side in "LR"
       for w in ("w027", "w032", "w042", "w057", "w058")}
# ECMAScript String.trim() characters, including U+FEFF.
SPACE = "\t\n\v\f\r \xa0\u1680\u2028\u2029\u202f\u205f\u3000\ufeff" + "".join(
    chr(c) for c in range(0x2000, 0x200b)
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def strict_json(text):
    def as_object(pairs):
        obj = dict(pairs)
        require(len(obj) == len(pairs), "Duplicate JSON property")
        return obj

    def reject(_):
        raise ValueError("Invalid non-finite JSON number")

    return json.loads(text, object_pairs_hook=as_object, parse_constant=reject)


def fingerprint(value):
    raw = json.dumps(value, separators=(",", ":"), ensure_ascii=True, allow_nan=False)
    return hashlib.sha256(raw.encode("ascii")).hexdigest()


def valid_xyz(point):
    return (isinstance(point, list) and len(point) == 3 and
            all(type(x) is int and x >= 0 for x in point))


def read_assignment(html):
    """Check both the embedded data and the precomputed assignment commitment."""
    payload = re.findall(r"^const sites=(.*);\r?$", html, re.MULTILINE)
    digests = re.findall(r"^const digest='([0-9a-f]{64})';\r?$", html, re.MULTILINE)
    require(len(payload) == len(digests) == 1, "Expected one generated review page")
    raw, digest = payload[0], digests[0]
    require(hashlib.sha256(raw.encode("utf-8")).hexdigest() == digest,
            "Embedded page data differ from their digest")
    sites = strict_json(raw)
    require(isinstance(sites, list) and len(sites) == len(IDS),
            "Use the full twenty-site review, not a partial preview")
    assignments = []
    for site in sites:
        require(isinstance(site, dict), "Invalid site")
        key, xyz, order = site.get("id"), site.get("xyz"), site.get("order")
        require(isinstance(key, str) and key in IDS and valid_xyz(xyz),
                "Unknown site or invalid coordinates")
        views = site.get("views")
        require(isinstance(views, list) and all(isinstance(v, dict) for v in views) and
                tuple(v.get("name") for v in views) == VIEWS, "Unexpected view identities")
        require(order in ([2, 3], [3, 2]) and all(type(i) is int for i in order),
                "Only the two initial fragment methods can receive choices")
        assignments.append([key, xyz, order])
    require({a[0] for a in assignments} == IDS, "Missing or duplicate site")
    require(fingerprint(assignments) == ASSIGNMENT_SHA256,
            "Page assignments differ from the frozen twenty-site comparison")
    return digest, assignments


def tally(records):
    counts = dict(smooth_patch_only=0, half_patch_only=0, both=0, neither=0, uncertain=0)
    missing = []
    note_only = 0
    for zone, key, answer, has_note in records:
        if answer is None:
            missing.append(zone)
            note_only += int(has_note)
        else:
            counts[answer] += 1
    return dict(sites=len(records), answered=sum(counts.values()), unanswered=len(missing),
                unanswered_zones=missing, unanswered_with_notes=note_only, **counts)


def summarize(html, export_text):
    """Return mutually exclusive counts for a single valid export. No free text is included."""
    digest, sites = read_assignment(html)
    obj = strict_json(export_text)
    require(isinstance(obj, dict) and set(obj) == {"format", "digest", "locked", "rows"},
            "Expected one review export object")
    require(obj["format"] == "pherc139-review-1", "Unexpected export version")
    require(obj["digest"] == digest, "Export and review page have different digests")
    locked, rows = obj["locked"], obj["rows"]
    require(type(locked) is bool, "Invalid reveal state")
    require(isinstance(rows, list) and len(rows) == len(sites),
            "Expected one row per site, including unanswered sites")
    fields = {"zone", "id", "xyz", "choice", "note"}
    if locked:
        fields.update(("A", "B"))
    records = []
    choices = []
    for zone, (row, (key, xyz, order)) in enumerate(zip(rows, sites), 1):
        require(isinstance(row, dict) and set(row) == fields,
                f"Zone {zone} has missing or unexpected fields for its reveal state")
        require(type(row["zone"]) is int and row["zone"] == zone and row["id"] == key and
                valid_xyz(row["xyz"]) and row["xyz"] == xyz,
                f"Zone {zone} is missing, duplicated, reordered or has changed coordinates")
        methods = [VIEWS[i] for i in order]
        if locked:
            require([row["A"], row["B"]] == methods,
                    f"Zone {zone} has altered A/B assignment")
        choice, note = row["choice"], row["note"]
        require(choice in CHOICES, f"Zone {zone} has an invalid choice")
        require(isinstance(note, str) and len(note.encode("utf-16-le")) <= 3200,
                f"Zone {zone} has an invalid note")
        answer = methods[choice == "B"] + "_only" if choice in ("A", "B") else choice
        records.append((zone, key, answer, bool(note.strip(SPACE))))
        choices.append(choice)
    require(any(answer is not None or note for _, _, answer, note in records),
            "Empty response. The page requires at least one choice or nonblank note")
    return dict(format="pherc139-review-summary-1", digest=digest, locked=locked,
                choice_fingerprint=fingerprint([digest, choices]),
                all_sites=tally(records),
                without_w042=tally([r for r in records if r[1].split("-")[1] != "w042"]))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("html", type=Path, help="Complete HTML produced by make_review.py")
    parser.add_argument("export", type=Path, help="One JSON export, before OR after reveal")
    args = parser.parse_args(argv)
    try:
        summary = summarize(args.html.read_text(encoding="utf-8"),
                            args.export.read_text(encoding="utf-8"))
    except (ValueError, OSError, RecursionError) as error:
        parser.error(str(error))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
