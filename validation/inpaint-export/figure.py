"""Reproduce the PHerc. 800 label comparison from the three trust rasters."""
import sys
from pathlib import Path
import cv2 as cv
import numpy as np

def load(folder):
    raster = cv.imread(str(folder / 'inpaint_trust.tif'), cv.IMREAD_UNCHANGED)
    if raster is None or raster.shape != (90, 84) or raster.dtype != np.uint8:
        raise ValueError(f'Unexpected PHerc. 800 raster in {folder}')
    if (raster > 2).any() or np.count_nonzero(raster) != 197:
        raise ValueError('This figure is specific to the 197-cell example')
    return raster

def main(folder, reference):
    before = load(folder / 'before-original')
    after = load(folder / 'after-original')
    published = load(reference)
    if not (np.array_equal(after, published) and np.array_equal(after, load(folder / 'after'))):
        raise ValueError('Reference mismatch')
    changed = (before != after)
    if not (changed.sum() == 61 and (before[changed] == 2).all() and (after[changed] == 1).all()):
        raise ValueError('Unexpected label transitions')
    svg = ['<svg width="1120" height="576" viewBox="0 0 1120 576" xmlns="http://www.w3.org/2000/svg" role="img">',
           '<title>PHerc. 800. Corrected export reproduces all 197 published labels.</title>',
           '<rect width="1120" height="576" fill="#ffffff"/>',
           '<g font-family="Arial, Helvetica, sans-serif">']
    def caption(x, y, text, size, weight=400, color='#17334b', anchor='start'):
        svg.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{size}" fill="{color}" font-weight="{weight}">{text}</text>')
    caption(36, 44, 'The corrected export reproduces the published trust map', 29, 700)
    caption(36, 78, 'PHerc. 800   /   20251028220955      ·      vc-inpaint-trust v0.1.0      ·      Same 197 filled positions', 19)
    teal, gold, dark = '#08796e', '#e7a236', '#344d67'
    titles = ['Base export', 'Corrected export', 'Published reference']
    for index, raster in enumerate([before, after, published]):
        x = 200 + 360 * index
        caption(x, 130, titles[index], 23, 700, anchor='middle')
        caption(x, 157, f'{(raster==1).sum()} trusted    /    {(raster==2).sum()} check', 18, anchor='middle')
        for r, c in zip(*np.where(raster > 0)):
            xx, yy = x - 136 + (c - 54) * 16, 177 + (r - 60) * 16
            fill = teal if raster[r,c] == 1 else gold
            svg.append(f'<rect x="{xx}" y="{yy}" width="15" height="15" rx="1" fill="{fill}"/>')
    for x, label, fill in [(36, 'Trusted', teal), (155, 'Check', gold)]:
        svg.append(f'<rect x="{x}" y="475" width="17" height="17" fill="{fill}"/>')
        caption(x+26, 490, label, 18)
    caption(278, 490, 'Both exports use the pre-fill trace here. Without it, the base run stops.', 18)
    caption(36, 528, '61 labels change from check to trusted when support flags are usable. The surface geometry is unchanged.', 18, 600)
    caption(36, 558, 'Grid rows 60–76, columns 54–70   ·   Vesuvius Challenge / daskaersan   ·   CC BY-NC 4.0', 16, color=dark)
    Path('labels.svg').write_text('\n'.join([*svg, '</g></svg>','']), encoding='utf-8')

if __name__ == '__main__':
    main(Path(sys.argv[1]), Path(sys.argv[2]))
