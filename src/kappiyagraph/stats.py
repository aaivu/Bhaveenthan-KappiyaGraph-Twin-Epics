"""Resampling statistics that respect canto structure."""
from __future__ import annotations

import math
import random
from collections import defaultdict
from collections.abc import Callable

from .schema import EPICS

SEED = 20261022


def by_canto(events: list[dict]) -> dict[tuple, list[dict]]:
    blocks = defaultdict(list)
    for e in events:
        blocks[(e["epic"], e["section_no"])].append(e)
    return blocks


def percentile_ci(values: list[float], digits: int = 4) -> list:
    if not values:
        return [None, None]
    v = sorted(values)
    return [round(v[int(0.025 * len(v))], digits), round(v[int(0.975 * len(v)) - 1], digits)]


def block_bootstrap(events: list[dict], stat: Callable, n: int = 2000, seed: int = SEED) -> list:
    """95% interval for stat(events), resampling whole cantos with replacement."""
    blocks = list(by_canto(events).values())
    rng = random.Random(seed)
    values = []
    for _ in range(n):
        sample = [e for _ in blocks for e in rng.choice(blocks)]
        v = stat(sample)
        if v is not None and not (isinstance(v, float) and math.isnan(v)):
            values.append(v)
    return percentile_ci(values)


def permutation_test(events: list[dict], stat: Callable, n: int = 5000, seed: int = SEED):
    """Difference stat(SIL) - stat(MAN) and its p-value under shuffled canto-to-epic labels."""
    blocks = by_canto(events)
    keys = list(blocks)
    labels = [k[0] for k in keys]

    def diff(lab):
        a = [e for k, lb in zip(keys, lab, strict=True) if lb == EPICS[0] for e in blocks[k]]
        b = [e for k, lb in zip(keys, lab, strict=True) if lb == EPICS[1] for e in blocks[k]]
        sa, sb = stat(a), stat(b)
        return None if sa is None or sb is None else sa - sb

    observed = diff(labels)
    rng = random.Random(seed)
    extreme = valid = 0
    for _ in range(n):
        shuffled = labels[:]
        rng.shuffle(shuffled)
        d = diff(shuffled)
        if d is None:
            continue
        valid += 1
        extreme += abs(d) >= abs(observed) - 1e-12
    return round(observed, 4), round((extreme + 1) / (valid + 1), 4)


def _ranks(v: list[float]) -> list[float]:
    order = sorted(range(len(v)), key=lambda i: v[i])
    ranks = [0.0] * len(v)
    i = 0
    while i < len(v):
        j = i
        while j + 1 < len(v) and v[order[j + 1]] == v[order[i]]:
            j += 1
        for k in range(i, j + 1):
            ranks[order[k]] = (i + j) / 2
        i = j + 1
    return ranks


def spearman(x: list[float], y: list[float]):
    if len(x) < 3:
        return None
    rx, ry = _ranks(x), _ranks(y)
    mx, my = sum(rx) / len(rx), sum(ry) / len(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry, strict=True))
    den = math.sqrt(sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry))
    return round(num / den, 3) if den else None
