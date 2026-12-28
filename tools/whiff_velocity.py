"""Extra calibration for the location-aware xWhiff on four-seam swings."""
import numpy as np


def _other_totals(group, values):
    sums = np.bincount(group, weights=values)
    return sums.sum() - sums


def four_seam_delta(pitcher, velocity, misses, expected, *, minimum=2000,
                    ceiling=100., step=.5, slope_penalty=2000., local_penalty=4000.,
                    extend=True):
    """Return a probability adjustment beyond the normal pitch-type shift.

    Input is one season of tracked non-bunt four-seam swings. Each pitcher's
    curve is estimated entirely from other arms in that window.
    """
    v, y, raw = [np.asarray(a, dtype=float) for a in (velocity, misses, expected)]
    ceiling = np.broadcast_to(np.asarray(ceiling, dtype=float), v.shape)
    out = np.zeros(len(v))
    ok = np.isfinite(v) & np.isfinite(y) & np.isfinite(raw) & np.isfinite(ceiling)
    if ok.sum() <= minimum:
        return out
    _, arm = np.unique(np.asarray(pitcher)[ok], return_inverse=True)
    speed = v[ok]
    # Past the trees' last velocity split, borrow the measured whiff gradient
    # over 92-99 mph, where we have far more swings. Shrink toward a flat line
    # early in the season. The continuation starts at zero at the split.
    typical = (speed >= 92.) & (speed < 99.)
    u = speed - 95.
    n, su, sy, suu, suy = [_other_totals(arm, a * typical) for a in (np.ones(len(u)), u, y[ok], u*u, u*y[ok])]
    slope = np.maximum(0., (suy - su * sy / n.clip(min=1)) / (suu - su**2 / n.clip(min=1) + 2000.))
    tail = np.maximum(0., speed - ceiling[ok]) if extend else np.zeros(len(speed))
    # Continuous residual calibration above 97 mph. The broad term levels off
    # at the split. Triangular weights interpolate adjacent half-mph estimates.
    excess = np.maximum(speed - 97., 0.)
    x = np.column_stack((np.ones(len(arm)), excess - tail))
    penalty = [0., slope_penalty]
    if step:
        knots = np.arange(step, 8., step)
        hats = np.maximum(0., 1. - np.abs(excess[:, None] - knots) / step)
        x = np.column_stack((x, hats))
        penalty.extend([local_penalty] * len(knots))
    # Per-pitcher sufficient statistics. Remove the pitcher's entire block
    # before fitting, including when computing the continuation on his peers.
    weighted = np.column_stack((x, y[ok] - raw[ok], tail))
    order = np.argsort(arm)
    own = np.array([x[idx].T @ weighted[idx] for idx in np.split(order, np.flatnonzero(np.diff(arm[order])) + 1)])
    peers = own.sum(axis=0) - own
    enough = peers[:, 0, 0] >= minimum
    slope[~enough] = 0.
    coef = np.zeros((len(peers), x.shape[1]))
    if not enough.any():
        return out
    a = peers[enough]
    rhs = a[:, :, -2] - a[:, :, -1] * slope[enough, None]
    coef[enough] = np.linalg.solve(a[:, :, :-2] + np.diag(penalty), rhs[:, :, None])[:, :, 0]
    # The ordinary four-seam shift is already applied downstream.
    coef[enough, 0] -= a[:, 0, -2] / a[:, 0, 0]
    delta = np.einsum("ij,ij->i", x, coef[arm]) + tail * slope[arm]
    out[ok] = np.clip(delta, -raw[ok], 1. - raw[ok])
    return out


def speed_ceiling(model, columns):
    """Last speed boundary available to the fitted trees. Use 100 for legacy fits."""
    mapper = getattr(model, "_bin_mapper", None)
    if mapper is None or "velo" not in columns:
        return 100.
    thresholds = mapper.bin_thresholds_[columns.index("velo")]
    return float(thresholds[-1]) if len(thresholds) and thresholds[-1] > 97. else 100.
