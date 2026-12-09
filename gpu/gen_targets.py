#!/usr/bin/env python3
"""Generate deterministic target keys for the CPU/GPU race.

For each requested bit size b, pick d uniformly in [2^(b-1), 2^b) with a
fixed seed, compute Q = d*G in Python big integers, and write targets.json.
Both solvers read the same targets, so both race on identical keys.
"""
import json
import random
import sys

from verify_curve import P_FIELD as p, Q_ORDER as q, GX, GY, mul

SEED = 20261209


def main():
    sizes = [int(x) for x in sys.argv[1:]] or [24, 28, 32, 36]
    rng = random.Random(SEED)
    targets = []
    for b in sizes:
        lo, hi = 2 ** (b - 1), min(2 ** b, q)
        assert lo < hi, f"size {b} does not fit under subgroup order q"
        d = rng.randrange(lo, hi)
        Q = mul(d, (GX, GY))
        assert mul(d, (GX, GY)) == Q
        targets.append({"bits": b, "d": d, "Qx": Q[0], "Qy": Q[1]})
        print(f"bits={b} d={d} Q=({Q[0]},{Q[1]})")
    with open("targets.json", "w") as f:
        json.dump(targets, f, indent=2)
    print("wrote targets.json")


if __name__ == "__main__":
    main()
