"""Small statistics helpers shared by the level evaluators."""

import math


def wilson(k, n, z=1.96):
    """Wilson score 95% interval for a binomial proportion k/n."""
    if n < 0 or k < 0 or k > n:
        raise ValueError("require 0 <= k <= n")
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
    if len(a) != len(b):
        raise ValueError("paired vectors must have equal lengths")
    n01 = sum(1 for x, y in zip(a, b) if not x and y)
    n10 = sum(1 for x, y in zip(a, b) if x and not y)
    n = n01 + n10
    if n == 0:
        return 1.0, n01, n10
    k = min(n01, n10)
    p = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * p), n01, n10


def holm(pvals):
    """Holm-adjusted p-values, in the input order."""
    if any(not math.isfinite(p) or not 0 <= p <= 1 for p in pvals):
        raise ValueError("finite p-values in [0,1] required")
    order = sorted(range(len(pvals)), key=lambda i: pvals[i])
    out, run = [0.0] * len(pvals), 0.0
    for r, i in enumerate(order):
        run = max(run, min(1.0, (len(pvals) - r) * pvals[i]))
        out[i] = run
    return out


def paired_bayes(a, b, seed=1234, draws=100000):
    """Equal-tail 95% paired multinomial posterior interval, Jeffreys prior.

    Delta is b minus a; the four joint outcomes have Dirichlet(1/2) prior.
    This is a Bayesian credible interval, not an unpaired confidence interval.
    """
    import numpy as np
    if len(a) != len(b) or not len(a):
        raise ValueError('nonempty aligned pairs required')
    counts = [sum(bool(x) == u and bool(y) == v for x, y in zip(a, b))
              for u, v in [(False, False), (False, True), (True, False), (True, True)]]
    p = np.random.default_rng(seed).dirichlet(np.array(counts) + .5, draws)
    return tuple(np.quantile(p[:, 1] - p[:, 2], [.025, .975]).tolist())


def stratified_bootstrap(values, strata, seed=1234, replicates=10000):
    """Paired differences resampled within strata, retaining empirical weights."""
    import numpy as np
    x = np.asarray(values, dtype=float)
    if len(x) != len(strata) or not len(x) or not np.isfinite(x).all():
        raise ValueError('finite nonempty aligned values/strata required')
    rng = np.random.default_rng(seed)
    totals = np.zeros(replicates)
    for s in sorted(set(strata), key=str):
        g = x[np.array([t == s for t in strata])]
        totals += rng.choice(g, size=(replicates, len(g)), replace=True).sum(axis=1)
    return tuple(np.quantile(totals / len(x), [.025, .975]).tolist())


def mde(n, discordance, family=1, alpha=.05, power=.8):
    """Planning approximation, conservative first Holm threshold (Bonferroni)."""
    from statistics import NormalDist
    if n <= 0 or not 0 <= discordance <= 1 or family < 1:
        raise ValueError('invalid MDE parameters')
    z = NormalDist().inv_cdf(1 - alpha / (2 * family)) + NormalDist().inv_cdf(power)
    return z * math.sqrt(discordance / n)


def mde_summary(n,discordant):
    """Disclose discordance uncertainty and the zero-discordance degeneracy."""
    if n<=0 or discordant<0 or discordant>n or int(discordant)!=discordant:
        raise ValueError('Valid paired sample and discordant counts required')
    rate=discordant/n;ci=wilson(discordant,n)
    unadjusted=mde(n,rate) if discordant else None
    adjusted=mde(n,rate,6) if discordant else None
    return dict(observed_discordance=rate,discordance_wilson_ci95=ci,
                mde_unadjusted=unadjusted,mde_six_pair=adjusted,
                mde_six_pair_discordance_upper_sensitivity=mde(n,ci[1],6),
                mde_exceeds_assumed_discordance=bool(adjusted is not None and adjusted>rate),
                mde_note='Planning approximation only; zero observed discordance makes the plug-in estimate degenerate, not proof of zero detectable effect. Upper sensitivity uses the Wilson upper discordance, not an effect bound.' if not discordant else 'Planning approximation conditional on observed discordance; not an equivalence bound.')


def classification_metrics(truth, pred, labels):
    from sklearn.metrics import accuracy_score, cohen_kappa_score, f1_score, recall_score
    if not len(truth) or len(truth)!=len(pred) or not len(labels) or len(set(labels))!=len(labels):
        raise ValueError('nonempty aligned classifications and unique labels required')
    if any(t not in labels for t in truth):
        raise ValueError('Every gold label must belong to the declared taxonomy')
    pred = [p if p in labels else '__invalid__' for p in pred]
    # Agreement has no chance-corrected interpretation without category variation.
    kappa=None if len(set(truth)|set(pred))==1 else float(cohen_kappa_score(truth,pred))
    if kappa is not None and not math.isfinite(kappa):
        kappa=None
    return dict(accuracy=accuracy_score(truth, pred),
                balanced_accuracy=recall_score(truth, pred, labels=labels, average='macro', zero_division=0),
                macro_f1=f1_score(truth, pred, labels=labels, average='macro', zero_division=0),
                kappa=kappa,
                top_label=max(pred.count(p) for p in labels) / len(pred),
                top_output_share=max(pred.count(p) for p in set(pred)) / len(pred))


def classification_bootstrap(truth, pred, labels, strata, seed=1234, replicates=10000):
    """Vectorized stratified multinomial bootstrap of empirical confusion cells."""
    import numpy as np
    if not (len(truth) == len(pred) == len(strata)) or not len(truth):
        raise ValueError('nonempty aligned classifications required')
    lookup = {k: i for i, k in enumerate(labels)}
    nlab = len(labels)
    codes = np.array([lookup[y] * (nlab + 1) + lookup.get(p, nlab) for y, p in zip(truth, pred)])
    rng = np.random.default_rng(seed)
    matrices = np.zeros((replicates, nlab * (nlab + 1)))
    for s in sorted(set(strata), key=str):
        group = codes[np.array([t == s for t in strata])]
        counts = np.bincount(group, minlength=nlab * (nlab + 1))
        matrices += rng.multinomial(len(group), counts / len(group), size=replicates)
    m = matrices.reshape(replicates, nlab, nlab + 1)
    actual, predicted = m.sum(axis=2), m.sum(axis=1)[:, :nlab]
    tp = np.stack([m[:, i, i] for i in range(nlab)], axis=1)
    recall = np.divide(tp, actual, out=np.zeros_like(tp), where=actual != 0)
    f1 = np.divide(2 * tp, actual + predicted, out=np.zeros_like(tp), where=actual + predicted != 0)
    return {key: tuple(np.quantile(x, [.025, .975]).tolist()) for key, x in
            [('balanced_accuracy', recall.mean(axis=1)), ('macro_f1', f1.mean(axis=1))]}


def headroom_bootstrap(model, floor, ceiling, strata, seed=1234, replicates=10000):
    """Joint item bootstrap of numerator/reference floor/ceiling, retaining covariance."""
    import numpy as np
    arrays=[np.asarray(x,dtype=float) for x in (model,floor,ceiling)]
    n=len(arrays[0])
    if not n or any(len(x)!=n or not np.isfinite(x).all() for x in arrays) or len(strata)!=n:
        raise ValueError('finite aligned headroom inputs required')
    rng=np.random.default_rng(seed);totals=np.zeros((3,replicates))
    for s in sorted(set(strata),key=str):
        indices=np.array([i for i,t in enumerate(strata) if t==s])
        sampled=rng.choice(indices,size=(replicates,len(indices)),replace=True)
        for j,a in enumerate(arrays):
            totals[j]+=a[sampled].sum(axis=1)
    numerator=totals[0]-totals[1];denominator=totals[2]-totals[1]
    valid=denominator>0
    if not valid.all():
        raise ValueError('undefined bootstrap headroom ceiling/floor ordering')
    return tuple(np.quantile(numerator/denominator,[.025,.975]).tolist())
