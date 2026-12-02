"""Monotone Hermite interpolation of regular scalar fields."""

from functools import lru_cache
import math


def _slope(a, b, estimate=None):
    if (a > 0 and b > 0) or (a < 0 and b < 0):
        # A centered slope resolves smooth curvature. The monotonicity limiter
        # keeps the Hermite segment within the original Cube samples.
        slope = .5*a + .5*b if estimate is None else estimate
        if (slope > 0) == (a > 0):
            return math.copysign(min(abs(slope), 2*min(abs(a), abs(b))), a)
    return 0.


def _hermite_crossing(target, a, b):
    """Invert a monotone cubic on a grid edge with bracketed Newton iterations."""
    x, lo, hi = target, 0., 1.
    c, d = a+b-2, 3-2*a-b
    for _ in range(6):
        error = ((c*x+d)*x+a)*x-target
        if abs(error) < 1e-9:
            break
        if error > 0:
            hi = x
        else:
            lo = x
        derivative = (3*c*x+2*d)*x+a
        next_x = x-error/derivative if derivative > 1e-10 else lo
        x = next_x if lo < next_x < hi else (lo+hi)*.5
    return x


def _interpolator(values, shape, factor):
    """Separable monotone Hermite interpolation of a Cube, evaluated only near the surface."""
    nx, ny, nz = shape
    weights = []
    for k in range(factor):
        t = k/factor
        weights.append((t*t*(3-2*t), t*(1-t)**2, t*t*(t-1)))

    def axis_sampler(count, previous):
        @lru_cache(maxsize=8192)
        def derivative(i, j, k):
            v = previous(i, j, k)
            if k == 0:
                return previous(i, j, 1)-v
            if k == count-1:
                return v-previous(i, j, k-1)
            a, b = v-previous(i, j, k-1), previous(i, j, k+1)-v
            estimate = None
            if 2 <= k < count-2:
                estimate = (8*(a+b) - (previous(i, j, k+2)-previous(i, j, k-2)))/12
            return _slope(a, b, estimate)

        @lru_cache(maxsize=32768)
        def sample(i, j, refined):
            a, part = divmod(refined, factor)
            left = previous(i, j, a)
            if part == 0:
                return left
            right = previous(i, j, a+1)
            delta = right-left
            blend, wa, wb = weights[part]
            return left + blend*delta + wa*derivative(i, j, a) + wb*derivative(i, j, a+1)
        return sample

    z_value = axis_sampler(nz, lambda x, y, z: values[(x*ny+y)*nz+z])
    y_value = axis_sampler(ny, lambda x, rz, y: z_value(x, y, rz))
    x_value = axis_sampler(nx, lambda ry, rz, x: y_value(x, rz, ry))
    return lambda rx, ry, rz: x_value(ry, rz, rx)
