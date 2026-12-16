"""Recompute the native output geometry scores from local data only."""
import csv
import hashlib
import json
import math
from pathlib import Path
import numpy as np
from mesh_metric import Reference
from fixed_rays import fixed

HERE = Path(__file__).resolve().parent
ARMS = ('peak_point', 'half_point', 'smooth_patch', 'half_patch')


def digest(data):
    return hashlib.sha256(data).hexdigest()


def verify_files():
    for line in (HERE / 'SHA256SUMS').read_text().splitlines():
        expected, path = line.split('  ', 1)
        if digest((HERE / path).read_bytes()) != expected:
            raise ValueError(f'File changed: {path}')


def read_table(name):
    with (HERE / 'measures' / (name + '.csv')).open() as stream:
        return list(csv.DictReader(stream))


def compare(rows, name, keys):
    def group(records):
        index = {tuple(r[k] for k in keys): r for r in records}
        assert len(index) == len(records), name
        return index
    actual, expected = group(rows), group(read_table(name))
    assert actual.keys() == expected.keys(), name
    for key, row in actual.items():
        ref = expected[key]
        assert row.keys() == ref.keys(), (name, key)
        for k, v in row.items():
            if k in keys:
                continue
            if v is None:
                assert ref[k] == '', (name, key, k)
            elif isinstance(v, int):
                assert int(ref[k]) == v, (name, key, k, v, ref[k])
            else:
                assert math.isclose(v, float(ref[k]), rel_tol=1e-8, abs_tol=1e-8), (
                    name, key, k, v, ref[k])
    print(f'{name}: {len(actual)} rows match')


def summarize(rows, rays):
    for group in ('all', 'without42', 'only42', 'bandA', 'bandB'):
        def accept(record):
            tag = record['site']
            if group.startswith('band'):
                return tag[0] == group[-1]
            return group == 'all' or (('w042' in tag) == (group == 'only42'))
        for diag in ('ac', 'bd'):
            block = [r for r in rows[diag] if accept(r)]
            for arm in ARMS:
                by = {r['site']:r for r in block if r['arm'] == arm}
                half = {r['site']:r for r in block if r['arm'] == 'half_patch'}
                assert by.keys() == half.keys()
                delta = np.array([half[k]['target3_mm2'] - v['target3_mm2']
                                  for k,v in by.items()])
                def total(column):
                    return math.fsum(r[column] for r in by.values())
                area = total('area_mm2')
                match = total('target3_mm2')
                yield 'summary', dict(group=group, diagonal=diag, arm=arm, n=len(by),
                    area=area, match=match, interior_match=total('interior_target3_mm2'),
                    match_pct=100*match/area, over8=total('far8_mm2'),
                    large_cases=sum(r['far8_fraction'] > .10 for r in by.values()),
                    wrong=total('wrong_mm2'), edge=total('boundary_mm2'),
                    opposing=int(total('opposing_quads')),
                    weighted_error=math.fsum(r['mae']*r['area_mm2'] for r in by.values())/area,
                    half_wins=int((delta>1e-8).sum()), ties=int((abs(delta)<=1e-8).sum()),
                    half_losses=int((delta< -1e-8).sum()), median_change=float(np.median(delta)))
        for region in ('all', 'outer'):
            for arm in ARMS:
                by = [r for r in rays if accept(r) and r['group']==region and r['arm']==arm]
                sums = {k:sum(r[k] for r in by) for k in by[0] if k not in ('arm','site','group')}
                yield 'ray-summary', dict(group=group, region=region, arm=arm, **sums,
                    mae=(sums['sum_shared']/sums['shared'] if sums['shared'] else None))


def main():
    if not __debug__:
        raise RuntimeError('Run without -O')
    verify_files()
    cases = json.loads((HERE / 'starts/cases.json').read_text())
    native = read_table('native')
    saved = {(r['site'], r['arm']):r for r in native}
    assert len(cases)==20 and len(saved)==len(native)==80
    rows, rays = {'ac':[], 'bd':[]}, []
    for case in cases:
        tag = case['tag']
        with np.load(HERE / 'sites' / (tag+'.npz'), allow_pickle=False) as data:
            patches = {arm:data[arm] for arm in ARMS}
            for arm, patch in patches.items():
                m = saved[tag, arm]
                gens = data[arm+'_generations']
                assert digest(patch.tobytes()) == m['geometry']
                assert digest(gens.tobytes()) == m['generations']
                assert np.array_equal((patch >= 0).all(-1), gens>0)
                assert (gens>0).sum()==int(m['count'])==196
                assert int(m['source'])==(gens==1).sum()==(4 if arm.endswith('point') else 16)
                assert int(m['last'])==gens.max()==(7 if arm.endswith('point') else 6)
                assert list(gens.shape)==json.loads(m['shape'])
            refs = [data[k] for k in ('target','first','second')]
            for diagonal in rows:
                ref = Reference(*refs, diagonal)
                for arm, patch in patches.items():
                    stats = ref.score(patch, um=9.362)
                    rows[diagonal].append(dict(site=tag, arm=arm, **stats))
            rays += fixed(tag, patches, refs[0], data['origins'], data['directions'],
                          data['width'], data['central'])
    print('80 original XYZ and generation arrays match the recorded native digests.')
    compare(rows['ac'],'area',('site','arm'))
    compare(rows['bd'],'diagonal',('site','arm'))
    compare(rays,'rays',('site','arm','group'))
    summary = list(summarize(rows,rays))
    for name, axis in [('summary','diagonal'),('ray-summary','region')]:
        compare([row for table,row in summary if table==name], name, ('group',axis,'arm'))
    print('group,method,area_mm2,matched_mm2,matched_pct,far8_mm2,large_cases')
    for table,r in summary:
        if table=='summary' and r['diagonal']=='ac' and r['group'] in ('all','without42'):
            print('{group},{arm},{area:.4f},{match:.4f},{match_pct:.2f},{over8:.4f},{large_cases}'.format(**r))


if __name__ == '__main__':
    main()
