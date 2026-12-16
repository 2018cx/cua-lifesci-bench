"""Pure-stdlib statistics helpers shared by LifeSci-CUA bioinformatics tasks.

No third-party dependencies: the canonical cua-bench Linux image has only the
Python 3.12 standard library.
"""
from __future__ import annotations

import csv
import io
import math
from typing import Dict, Iterable, List, Sequence, Tuple


def parse_csv(text: str) -> List[Dict[str, str]]:
    return list(csv.DictReader(io.StringIO(text)))


def to_csv(rows: Sequence[Dict[str, object]], fields: Sequence[str] | None = None) -> str:
    if not rows:
        return (",".join(fields) + "\n") if fields else ""
    if fields is None:
        fields = list(rows[0].keys())
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(fields))
    w.writeheader()
    for r in rows:
        w.writerow({k: r.get(k, "") for k in fields})
    return buf.getvalue()


def mean(xs: Sequence[float]) -> float:
    return sum(xs) / len(xs) if xs else 0.0


def sample_var(xs: Sequence[float]) -> float:
    n = len(xs)
    if n < 2:
        return 0.0
    m = mean(xs)
    return sum((x - m) ** 2 for x in xs) / (n - 1)


def percentile(xs: Sequence[float], p: float) -> float:
    """Linear-interpolation percentile (numpy default)."""
    if not xs:
        return 0.0
    s = sorted(xs)
    if len(s) == 1:
        return s[0]
    k = (len(s) - 1) * p
    lo, hi = int(math.floor(k)), int(math.ceil(k))
    if lo == hi:
        return s[lo]
    return s[lo] + (s[hi] - s[lo]) * (k - lo)


def _betacf(a: float, b: float, x: float) -> float:
    MAXIT, EPS, FPMIN = 200, 3e-14, 1e-300
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < FPMIN:
        d = FPMIN
    d = 1.0 / d
    h = d
    for m in range(1, MAXIT + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < FPMIN:
            d = FPMIN
        c = 1.0 + aa / c
        if abs(c) < FPMIN:
            c = FPMIN
        d = 1.0 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < FPMIN:
            d = FPMIN
        c = 1.0 + aa / c
        if abs(c) < FPMIN:
            c = FPMIN
        d = 1.0 / d
        de = d * c
        h *= de
        if abs(de - 1.0) < EPS:
            break
    return h


def betainc(a: float, b: float, x: float) -> float:
    """Regularized incomplete beta I_x(a, b)."""
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    bt = math.exp(
        math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
        + a * math.log(x) + b * math.log(1.0 - x)
    )
    if x < (a + 1.0) / (a + b + 2.0):
        return bt * _betacf(a, b, x) / a
    return 1.0 - bt * _betacf(b, a, 1.0 - x) / b


def welch_ttest(a: Sequence[float], b: Sequence[float]) -> Tuple[float, float]:
    """Return (t_statistic, two_sided_p) for Welch's unequal-variance t-test."""
    ma, mb = mean(a), mean(b)
    va, vb = sample_var(a), sample_var(b)
    na, nb = len(a), len(b)
    se2 = va / na + vb / nb
    if se2 == 0:
        return 0.0, 1.0
    t = (ma - mb) / math.sqrt(se2)
    df = se2 ** 2 / ((va / na) ** 2 / (na - 1) + (vb / nb) ** 2 / (nb - 1))
    x = df / (df + t * t)
    p = betainc(df / 2.0, 0.5, x)
    return t, min(1.0, max(0.0, p))


def bh_fdr(pvals: Sequence[float]) -> List[float]:
    """Benjamini-Hochberg adjusted p-values (same order as input)."""
    m = len(pvals)
    order = sorted(range(m), key=lambda i: pvals[i])
    q = [0.0] * m
    prev = 1.0
    for rank in range(m, 0, -1):
        idx = order[rank - 1]
        val = min(prev, pvals[idx] * m / rank)
        q[idx] = min(1.0, val)
        prev = q[idx]
    return q


def hypergeom_sf(k: int, N: int, K: int, n: int) -> float:
    """P(X >= k) for X ~ Hypergeometric(N population, K successes, n draws)."""
    if k <= 0:
        return 1.0
    lo = max(k, 0)
    hi = min(K, n)
    if lo > hi:
        return 0.0
    denom = math.comb(N, n)
    num = 0
    for i in range(lo, hi + 1):
        num += math.comb(K, i) * math.comb(N - K, n - i)
    return min(1.0, num / denom) if denom else 0.0


def tau_specificity(values: Sequence[float]) -> float:
    """Tau tissue-specificity index: sum(1 - x/xmax)/(n-1), in [0,1]."""
    if not values:
        return 0.0
    xmax = max(values)
    if xmax <= 0:
        return 0.0
    if len(values) == 1:
        return 1.0
    return sum(1.0 - (v / xmax) for v in values) / (len(values) - 1)
