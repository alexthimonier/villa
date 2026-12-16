"""Audit the PHerc. 814 release example before or after a full vc-inpaint-trust run."""
from pathlib import Path
import argparse
import csv
import hashlib
import json

import cv2 as cv
import numpy as np


def read(folder, channel):
    image = cv.imread(str(folder / (channel + '.tif')), cv.IMREAD_UNCHANGED)
    if image is None or image.shape != (258, 950):
        raise ValueError(f'Unexpected dimensions in {folder} for {channel}')
    return image


def surface(folder):
    xyz = np.stack([read(folder, c) for c in 'xyz'], axis=2)
    assert np.isfinite(xyz).all() and xyz.dtype == np.float32
    assert np.all((xyz == -1).all(axis=2) | (xyz >= 0).all(axis=2))
    return xyz


def enclosed(valid):
    _, regions = cv.connectedComponents((~valid).astype('u1'), connectivity=4)
    boundary = np.concatenate((regions[0], regions[-1], regions[:, 0], regions[:, -1]))
    return ~valid & ~np.isin(regions, np.unique(boundary))


def counts(raster, mask):
    result = np.bincount(raster[mask], minlength=4)
    assert len(result) == 4 and result[0] == 0
    return result[1:].tolist()


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def main():
    if not __debug__:
        raise RuntimeError('Run without -O')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('example', type=Path, help='vc-inpaint-trust-example-PHerc0814')
    parser.add_argument('pair', type=Path, help='example-PHerc0814-20250925161630')
    parser.add_argument('--result', type=Path, help='New output of vc_inpaint_second_opinion')
    parser.add_argument('--gaps', type=Path, help='New CSV with one row per gap')
    args = parser.parse_args()
    if args.gaps and not args.result:
        parser.error('--gaps requires --result')
    base = args.pair / 'base' / 'scored'
    fixed = args.pair / 'fixed' / 'scored'
    first = json.loads((base / 'meta.json').read_text())
    second = json.loads((fixed / 'meta.json').read_text())
    summary = second.pop('inpaint_support')
    assert first == second and 'inpaint_support' not in first
    assert summary['filled_cells'] == 12506
    assert not list(fixed.glob('inpaint_trust*'))
    hashes = {p.name: digest(p) for p in fixed.glob('*.tif')}
    assert len(hashes) == 5
    assert hashes == {p.name: digest(p) for p in base.glob('*.tif')}
    u, p, f = [surface(args.example / (s + '.tifxyz')) for s in ('unpunched', 'punched', 'fill')]
    assert np.array_equal(f, surface(fixed))
    was, punched, filled = [a[:, :, 0] != -1 for a in (u, p, f)]
    assert np.all(~punched | was) and np.all(~was | filled)
    assert np.array_equal(u[punched], p[punched]) and np.array_equal(p[punched], f[punched])
    added = filled & ~punched
    flags = read(fixed, 'inpaint_support')
    assert np.array_equal(flags, read(args.example / 'fill.tifxyz', 'inpaint_support'))
    assert np.array_equal(added, flags > 0) and added.sum() == 12506
    assert counts(flags, added) == [summary[k + '_cells'] for k in ('supported', 'weak', 'unsupported')]
    masks = {'punched': added & was, 'pre_existing': added & ~was}
    assert np.array_equal(enclosed(was), masks['pre_existing'])
    assert np.array_equal(enclosed(punched), added) and not enclosed(filled).any()
    num, labels = cv.connectedComponents(added.astype('u1'), connectivity=4)
    assert num - 1 == 49
    report = {}
    trust = None
    if args.result:
        d = json.loads((args.result / 'second_opinion.json').read_text())
        assert d['tracer_support']['status'] == 'used' and d['filled_cells'] == 12506
        assert d['fingerprint']['hash'] == 'fnv1a64:1d4adc30cb55bfa9'
        trust = read(args.result, 'inpaint_trust')
        assert np.array_equal(trust > 0, added)
        assert counts(trust, added) == [d[k] for k in ('trusted', 'check', 'do_not_read')]
        checks = {}
        for row in (args.example / 'expected' / 'SHA256SUMS').read_text().splitlines():
            expected, name = row.split()
            assert Path(name).name == name and name.endswith('.tif')
            checks[name] = digest(args.result / name) == expected
        assert len(checks) == 4
        drift = d['drift']
        assert len(drift['holes']) == 49
        assert drift['checked_cells'] == 12505 and drift['unmeasured_do_not_read'] == 1
        report['drift'] = {k: drift[k] for k in ('checked_cells', 'not_measured_cells',
                           'unmeasured_do_not_read', 'drifted_cells', 'threshold', 'cells_by_status')}
        report['comparison'] = dict(alignment=d['alignment'], status=d['tracer_support']['status'],
                                    filled_cells=d['filled_cells'],
                                    trust=counts(trust, added), reference_sha256_match=checks)
    for name, mask in masks.items():
        ids, sizes = np.unique(labels[mask], return_counts=True)
        assert np.array_equal(mask, np.isin(labels, ids))
        n = len(ids)
        if name == 'punched':
            assert n == 20 and (sizes == 441).all()
        else:
            assert n == 29 and mask.sum() == 3686
        row = dict(gaps=n, cells=int(mask.sum()), min_cells=int(sizes.min()),
                   max_cells=int(sizes.max()), support=counts(flags, mask))
        if trust is not None:
            row['trust'] = counts(trust, mask)
        report[name] = row
    if args.gaps and all(checks.values()):
        rows = []
        for label in range(1, num):
            selection = labels == label
            y, x = np.where(selection)
            kind = 'punched' if was[y[0], x[0]] else 'pre_existing'
            a, b, c = counts(trust, selection)
            rows.append([kind, int(y.min()), int(y.max()), int(x.min()), int(x.max()), len(y), a, b, c])
        assert sum(r[5] for r in rows) == 12506
        assert np.array_equal(np.sum([r[6:] for r in rows], axis=0), report['comparison']['trust'])
        with args.gaps.open('x', newline='') as stream:
            writer = csv.writer(stream, lineterminator='\n')
            writer.writerow(['kind', 'first_row', 'last_row', 'first_col', 'last_col', 'cells',
                             'trusted', 'check', 'do_not_read'])
            writer.writerows(sorted(rows))
    print(json.dumps(report, indent=2))
    if args.result and not all(checks.values()):
        raise SystemExit('Some TIFFs differ from the published checksums')


if __name__ == '__main__':
    main()
