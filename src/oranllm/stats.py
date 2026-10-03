"""Small statistics helpers shared by the level evaluators."""

import math


def wilson(k, n, z=1.96):
    """Wilson score 95% interval for a binomial proportion k/n."""
    if n == 0:
        return (math.nan, math.nan)
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (max(0.0, (c - h) / d), min(1.0, (c + h) / d))


def mcnemar_p(a, b):
    """Exact two-sided McNemar test on paired boolean correctness vectors.

    Returns (p, b_only_correct, a_only_correct).
    """
    n01 = sum(1 for x, y in zip(a, b) if not x and y)
    n10 = sum(1 for x, y in zip(a, b) if x and not y)
    n = n01 + n10
    if n == 0:
        return 1.0, n01, n10
    k = min(n01, n10)
    p = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * p), n01, n10


def weighted_score(success, w):
    """Sum of w * success over the sum of w (success may be an expected value in [0, 1])."""
    return sum(wi * float(s) for s, wi in zip(success, w)) / sum(w)


def bootstrap_ci(success, w, n_boot=10_000, seed=0):
    """Percentile 95% interval of the weighted score, resampling questions
    (one question per network, so questions are independent)."""
    import random
    rng = random.Random(seed)
    n = len(w)
    vals = []
    for _ in range(n_boot):
        idx = [rng.randrange(n) for _ in range(n)]
        sw = sum(w[i] for i in idx)
        vals.append(sum(w[i] * bool(success[i]) for i in idx) / sw)
    vals.sort()
    return vals[int(0.025 * n_boot)], vals[int(0.975 * n_boot) - 1]


def signflip_p(a, b, w, n_rand=100_000, seed=0):
    """Two-sided paired sign-flip permutation test on d_i = w_i * (b_i - a_i).

    Exact (all 2^m sign patterns of the m discordant questions) when m <= 20,
    otherwise n_rand random flips. With equal weights it equals the exact
    McNemar test. Returns (p, n_b_only, n_a_only).
    """
    import itertools
    import random
    d = [wi * (bool(y) - bool(x)) for x, y, wi in zip(a, b, w) if bool(x) != bool(y)]
    n_b = sum(x > 0 for x in d)
    if not d:
        return 1.0, 0, 0
    obs = abs(sum(d)) - 1e-9
    m = len(d)
    if m <= 20:
        hits = sum(abs(sum(s * x for s, x in zip(signs, d))) >= obs
                   for signs in itertools.product((1, -1), repeat=m))
        return hits / 2 ** m, n_b, m - n_b
    rng = random.Random(seed)
    hits = sum(abs(sum(x if rng.random() < 0.5 else -x for x in d)) >= obs for _ in range(n_rand))
    return (hits + 1) / (n_rand + 1), n_b, m - n_b


def holm(pvals):
    """Holm-adjusted p-values, in the input order."""
    order = sorted(range(len(pvals)), key=lambda i: pvals[i])
    out, run = [0.0] * len(pvals), 0.0
    for r, i in enumerate(order):
        run = max(run, min(1.0, (len(pvals) - r) * pvals[i]))
        out[i] = run
    return out
