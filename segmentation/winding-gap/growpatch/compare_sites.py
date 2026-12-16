"""Descriptive paired changes and concentration by location. No hypothesis tests."""
from pathlib import Path
import csv
import numpy as np

HERE=Path(__file__).resolve().parent
ARMS=['peak_point','half_point','smooth_patch','half_patch']


def read(name,region=None):
    with (HERE/'measures'/name).open() as stream:
        return {(r['site'],r['arm']):r for r in csv.DictReader(stream)
                if region is None or r['group']==region}


def main():
    a=read('area.csv')
    b=read('diagonal.csv')
    rays=read('rays.csv','outer')
    sites=sorted(set(k for k,_ in a))
    assert len(sites)==20 and len(a)==len(b)==len(rays)==80
    fields=[]
    for base,new in [('smooth_patch','half_patch'),('peak_point','half_patch'),
                     ('peak_point','half_point'),('peak_point','smooth_patch')]:
        changes=[]
        for tag in sites:
            def diff(table,key):
                return float(table[tag,new][key])-float(table[tag,base][key])
            def measure(arm):
                return float(a[tag,arm]['target3_mm2'])
            def flag(arm):
                return float(a[tag,arm]['far8_fraction'])>.1
            r=dict(site=tag,base=base,new=new,base_match=measure(base),new_match=measure(new),
                   match_change=diff(a,'target3_mm2'),other_diagonal_change=diff(b,'target3_mm2'),
                   over8_change=diff(a,'far8_mm2'),wrong_change=diff(a,'wrong_mm2'),
                   large_before=int(flag(base)),large_after=int(flag(new)),
                   outer_hits_change=int(diff(rays,'hits')),outer_within3_change=int(diff(rays,'within3')))
            changes.append(r)
            fields.append(r)
        for group in ('all','without42'):
            v=[r for r in changes if group=='all' or 'w042' not in r['site']]
            d=np.array([r['match_change'] for r in v])
            wm=np.array([r['other_diagonal_change'] for r in v])
            print(group,base,new,'match, median, wins/ties/losses, alternate, worst, best, range leaving out one site')
            print(round(sum(d),5),round(float(np.median(d)),5),int((d>1e-8).sum()),int((abs(d)<=1e-8).sum()),int((d< -1e-8).sum()),round(sum(wm),5),
                  v[d.argmin()]['site'],v[d.argmax()]['site'],[round(sum(d)-d.max(),5),round(sum(d)-d.min(),5)])
            print('large to small:',[r['site'] for r in v if r['large_before']>r['large_after']],
                  'small to large:',[r['site'] for r in v if r['large_before']<r['large_after']])
    with (HERE/'paired-changes.csv').open('w') as stream:
        writer=csv.DictWriter(stream,fieldnames=fields[0],lineterminator='\n')
        writer.writeheader()
        writer.writerows(fields)

if __name__=='__main__':main()
