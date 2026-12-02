"""Sample separable Cartesian Gaussian expansions on regular grids."""

from bisect import bisect_left, bisect_right
import math

from ._numeric import _check_cancel, np


def sample_grid(expansion, axes, cancel=None):
    """Exploit the separability of each Cartesian Gaussian along x, y and z."""
    if np is not None:
        return _GaussianSampler(expansion, cancel).sample(axes, cancel).ravel()
    nx, ny, nz = map(len, axes)
    grid = [0.] * (nx*ny*nz)
    for center, primitives, terms in expansion:
        relative = [tuple(v-c for v in axis) for axis, c in zip(axes, center)]
        powers = [sorted({p[axis] for p, _ in terms}) for axis in range(3)]
        for exponent, weight in primitives:
            _check_cancel(cancel)
            # Outside this box the Gaussian factor is below exp(-50).
            radius = math.sqrt(50 / exponent)
            tables, starts = [], []
            for coords, degrees in zip(relative, powers):
                start = bisect_left(coords, -radius)
                points = coords[start:bisect_right(coords, radius)]
                ev = [math.exp(-exponent*v*v) for v in points]
                tables.append({p: [e * v**p for e, v in zip(ev, points)] for p in degrees})
                starts.append(start)
            sx, sy, sz = starts
            for (px, py, pz), coefficient in terms:
                xs, ys, zs = tables[0][px], tables[1][py], tables[2][pz]
                factor = weight * coefficient
                for ix, x in enumerate(xs, sx):
                    if not ix % 16:
                        _check_cancel(cancel)
                    base = (ix*ny + sy)*nz + sz
                    fx = factor*x
                    for y in ys:
                        fxy = fx*y
                        j = base
                        for z in zs:
                            grid[j] += fxy*z
                            j += 1
                        base += nz
    return grid


class _GaussianSampler:
    """Evaluate separable Gaussian products on both molecular and nuclear grids."""

    def __init__(self, expansion, cancel):
        nuclei = {}
        centers, exponents, weights, powers = [], [], [], []
        for center, primitives, terms in expansion:
            _check_cancel(cancel)
            nuclei[tuple(center)] = None
            for exponent, weight in primitives:
                for power, coefficient in terms:
                    centers.append(center)
                    exponents.append(exponent)
                    weights.append(weight*coefficient)
                    powers.append(power)
        self.nuclei = tuple(nuclei)
        self.centers = np.asarray(centers, dtype=float).reshape(-1, 3)
        self.exponents = np.asarray(exponents, dtype=float)
        self.weights = np.asarray(weights, dtype=float)
        self.powers = np.asarray(powers, dtype=int).reshape(-1, 3)
        self.radii = np.sqrt(50/self.exponents)
        # |x|^p exp(-a*x²) takes its maximum at |x| = sqrt(p/(2a)).
        self.peaks = np.sqrt(self.powers/(2*self.exponents[:, None]))

    def sample(self, axes, cancel, level=None):
        _check_cancel(cancel)
        axes = tuple(np.asarray(axis) for axis in axes)
        shape = tuple(map(len, axes))
        if 0 in shape:
            return np.zeros(shape)
        lower, upper = (np.array([axis[i] for axis in axes]) for i in (0, -1))
        nearest = np.maximum(0., np.maximum(lower-self.centers, self.centers-upper))
        if level is None:
            # Match the per-axis cutoff of the scalar sampler.
            active = np.flatnonzero((nearest <= self.radii[:, None]).all(axis=1))
        else:
            active = np.flatnonzero(self.exponents*(nearest**2).sum(axis=1) <= 50)
            centers = self.centers[active]
            farthest = np.maximum(abs(lower-centers), abs(upper-centers))
            peak = np.clip(self.peaks[active], nearest[active], farthest)
            envelope = (peak**self.powers[active]).prod(axis=1)*np.exp(
                -self.exponents[active]*(peak**2).sum(axis=1))
            if np.dot(abs(self.weights[active]), envelope) < level:
                return None
        field = np.zeros(shape)
        for first in range(0, len(active), 64):
            _check_cancel(cancel)
            ids = active[first:first+64]
            centers = self.centers[ids]
            radii = self.radii[ids, None]
            lo, hi = (centers-radii).min(axis=0), (centers+radii).max(axis=0)
            bounds = tuple(slice(axis.searchsorted(l), axis.searchsorted(h, side="right"))
                           for axis, l, h in zip(axes, lo, hi))
            block = field[bounds]
            if not block.size:
                continue
            factors = []
            for k, (axis, sl) in enumerate(zip(axes, bounds)):
                delta = axis[sl]-centers[:, k, None]
                inside = abs(delta) <= radii
                delta = np.where(inside, delta, 0.)
                values = np.exp(-self.exponents[ids, None]*delta**2)*delta**self.powers[ids, k, None]
                factors.append(np.where(inside, values, 0.))
            x, y, z = factors
            x *= self.weights[ids, None]
            nx, ny, nz = block.shape
            # Bound both the xy products and the matrix result for wide input grids.
            rows = max(1, 524288//(ny*max(len(ids), nz)))
            for start in range(0, nx, rows):
                _check_cancel(cancel)
                slab = block[start:start+rows]
                xy = x[:, start:start+rows, None]*y[:, None, :]
                slab += (xy.reshape(len(ids), -1).T @ z).reshape(slab.shape)
        return field
