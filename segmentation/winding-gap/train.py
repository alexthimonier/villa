"""Fit models on the prespecified z=5300..6199 portions of PHerc. 139."""

import argparse
from pathlib import Path

import numpy as np

from data import examples
from network import train


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "inputs", type=Path, help="directory holding prepared pairs 37 and 48"
    )
    parser.add_argument(
        "output", type=Path, help="new directory for the requested model weights"
    )
    parser.add_argument(
        "--modes", nargs="+", choices=["ct", "surface"], default=["ct", "surface"]
    )
    opts = parser.parse_args()
    opts.output.mkdir(parents=True, exist_ok=False)
    for mode in opts.modes:
        data = [examples(opts.inputs, i, mode) for i in (37, 48)]
        for seed in [3008, 3009, 3010]:
            net = train(data, 22, seed)
            if not all(np.isfinite(v).all() for v in net.values()):
                raise FloatingPointError(mode)
            path = opts.output / f"{mode}-{seed}.npz"
            np.savez(path, **net)
            print(path.name, flush=True)


if __name__ == "__main__":
    main()
