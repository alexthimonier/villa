"""One fixed follow-up to the Winding Gap release. No access to a middle trace."""
import sys
import argparse
from pathlib import Path
import numpy as np


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('code', type=Path)
    parser.add_argument('pair', type=Path)
    parser.add_argument('out', type=Path)
    parser.add_argument('--mesh', type=Path, required=True)
    parser.add_argument('--step', type=float, required=True)
    args = parser.parse_args()
    if args.out.exists() or not (args.step > 0 and np.isfinite(args.step)):
        parser.error('Choose a fresh output directory and a positive grid step')
    sys.path.insert(0, str(args.code.resolve()))
    from predict import grid, export, estimate
    inputs = np.load(args.pair / 'origin.npz')
    i = int(inputs['index'])
    if (args.pair / f'{i}-{i + 1}.npy').exists():
        parser.error('Use the two-mesh inputs before adding the evaluation reference')
    sel, width, presence, predictors = estimate(args.pair, i, i + 2)
    depth = 0.5 * (predictors['m7_smooth'] + predictors['combined'])
    if not ((depth > 0) & (depth < width)).all():
        raise ValueError('Out-of-range depth')
    xyz = grid(inputs['x'], inputs['n'], sel, depth, np.ones_like(depth, dtype=bool))
    args.out.mkdir(parents=True)
    export(args.mesh.resolve(), args.out / 'guide.tifxyz', xyz, args.step)
    np.savez_compressed(args.out / 'rays.npz', sel=sel, width=width, presence=presence,
                        **predictors, halfway=depth)
    print('First winding', i, 'positions', len(depth), flush=True)


if __name__ == '__main__':
    main()
