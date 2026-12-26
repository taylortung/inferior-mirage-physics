"""Two-dimensional, dry-air geometric optics. Angles are radians."""

from dataclasses import dataclass
from math import acos, asin, atan2, cos, exp, expm1, log, log1p, sin, sqrt, tan


A = 7.872e-7  # K / Pa; van der Werf (2011), Eq. 1
P0 = 101325.0
T_INF = 303.15
EARTH_RADIUS = 6_371_000.0
G = 9.80665
R_AIR = 287.05


@dataclass(frozen=True)
class Profile:
    delta_t: float = 20.0
    scale: float = 0.02
    pressure: float = P0
    ambient: float = T_INF

    def temperature(self, z):
        return self.ambient + self.delta_t * exp(-z / self.scale)

    def refractivity(self, z):
        return A * self.pressure / self.temperature(z)

    def index(self, z):
        return 1.0 + self.refractivity(z)

    def index_difference(self, upper, lower):
        """Avoid subtracting nearly equal indices or temperatures."""
        delta_temperature = (
            self.delta_t * exp(-lower / self.scale)
            * -expm1(-(upper - lower) / self.scale)
        )
        return A * self.pressure * delta_temperature / (
            self.temperature(lower) * self.temperature(upper)
        )

    def index_gradient(self, z):
        return (
            A * self.pressure * self.delta_t * exp(-z / self.scale)
            / (self.scale * self.temperature(z) ** 2)
        )

    def critical_angle(self, eye):
        difference = self.index_difference(eye, 0.0)
        return 2 * asin(sqrt(difference / (2 * self.index(eye))))

    def turn(self, eye, angle):
        """Return altitude of an interior turn, or None for a ground ray."""
        if not 0 < angle < self.critical_angle(eye):
            return None
        ne = self.index(eye)
        loss = 2 * ne * sin(angle / 2) ** 2
        te = self.temperature(eye)
        # Invert n=1+AP/T while retaining the tiny temperature excess at eye.
        extra = loss * te / (ne - 1 - loss)
        return -self.scale * log(exp(-eye / self.scale) + extra / self.delta_t)

    def hydrostatic_pressure(self, z):
        # Integral of 1/T from 0 to z in the hydrostatic pressure equation.
        excess = self.delta_t / self.ambient
        integral = (
            z + self.scale * (log1p(excess * exp(-z / self.scale)) - log1p(excess))
        ) / self.ambient
        return self.pressure * exp(-G * integral / R_AIR)

    def normalized_spherical_index(self, z):
        return (1.0 + A * self.hydrostatic_pressure(z) / self.temperature(z)) * (1 + z / EARTH_RADIUS)

    def spherical_index_difference(self, upper, lower):
        """Compute Q(upper) - Q(lower) without catastrophic cancellation."""
        tu, tl = self.temperature(upper), self.temperature(lower)
        pl = self.hydrostatic_pressure(lower)
        nl = 1.0 + A * pl / tl
        excess = self.delta_t / self.ambient
        delta_z = upper - lower
        integral = (
            delta_z + self.scale * (
                log1p(excess * exp(-upper / self.scale))
                - log1p(excess * exp(-lower / self.scale))
            )
        ) / self.ambient
        delta_p = pl * expm1(-G * integral / R_AIR)
        delta_t_lu = (
            self.delta_t * exp(-lower / self.scale)
            * -expm1(-delta_z / self.scale)
        )
        delta_n = A * (delta_p * tl + pl * delta_t_lu) / (tu * tl)
        return delta_n * (1 + upper / EARTH_RADIUS) + nl * delta_z / EARTH_RADIUS

    def spherical_index_gradient(self, z):
        """Exact analytic dQ/dz for Q(z) = n(z) * (1 + z / R)."""
        t = self.temperature(z)
        p = self.hydrostatic_pressure(z)
        dt_dz = -(self.delta_t / self.scale) * exp(-z / self.scale)
        dp_dz = -p * G / (R_AIR * t)
        n = 1.0 + A * p / t
        dn_dz = A * (dp_dz * t - p * dt_dz) / (t * t)
        return dn_dz * (1 + z / EARTH_RADIUS) + n / EARTH_RADIUS


def bisect(function, lo, hi):
    left, right = function(lo), function(hi)
    if left == 0:
        return lo
    if right == 0:
        return hi
    if (left < 0) == (right < 0):
        raise ValueError("root is not bracketed")
    for _ in range(60):
        mid = (lo + hi) / 2
        value = function(mid)
        if value == 0 or mid == lo or mid == hi:
            return mid
        if (value < 0) == (left < 0):
            lo, left = mid, value
        else:
            hi = mid
    return (lo + hi) / 2


def continuous_leg(profile, low, high, q, *, turning=True, panels=512):
    """Integrate dx/dz by Simpson after z=low+u² at a smooth turn."""
    n_low = profile.index(low)
    offset = 0 if turning else n_low - q
    if high <= low:
        return 0.0
    if turning:
        limit = 2 * q / sqrt(2 * n_low * profile.index_gradient(low))
    else:
        limit = 0.0
    du = sqrt(high - low) / panels
    total = limit
    for j in range(1, panels + 1):
        u = j * du
        z = low + u * u
        loss = profile.index_difference(z, low) + offset
        value = 2 * u * q / sqrt(loss * (profile.index(z) + q))
        weight = 1 if j == panels else (4 if j % 2 else 2)
        total += weight * value
    return total * du / 3


def layered_turn(profile, eye, angle, layers, *, linear):
    """Return (turn height, distance) using midpoint n or linear n² layers."""
    if angle <= 0:
        raise ValueError("depression angle must be positive")
    thickness = eye / layers
    launch_index = profile.index(eye if linear else eye - thickness / 2)
    critical_loss = 2 * launch_index * sin(angle / 2) ** 2
    q = launch_index * cos(angle)
    launch_z = eye if linear else eye - thickness / 2

    def excess(z):
        n = profile.index(z)
        return (critical_loss - profile.index_difference(launch_z, z)) * (n + q)

    distance = 0.0
    for i in range(layers - 1, -1, -1):
        base = i * thickness
        if not linear:
            value = excess(base + thickness / 2)
            if value <= 0:
                return base + thickness, distance
            distance += thickness * q / sqrt(value)
            continue
        top = base + thickness
        v_high, v_low = excess(top), excess(base)
        if v_low <= 0:
            leg_height = thickness * v_high / (v_high - v_low)
            return top - leg_height, distance + 2 * q * leg_height / sqrt(v_high)
        distance += 2 * q * thickness / (sqrt(v_high) + sqrt(v_low))
    return None, distance


def trace(index_and_gradient, eye, angle, distance, step):
    """Reverse-trace (x,z) with RK4, stopping at the first ground crossing."""
    def slope(z, alpha):
        # Values below the absorbing boundary z = 0 are only provisional RK stages.
        n, gradient = index_and_gradient(max(z, 0.0))
        return tan(alpha), gradient / n

    x, z, alpha = 0.0, eye, -angle
    points = [(x, z, alpha)]
    while x < distance:
        h = min(step, distance - x)
        a, b = slope(z, alpha)
        c, d = slope(z + h * a / 2, alpha + h * b / 2)
        e, f = slope(z + h * c / 2, alpha + h * d / 2)
        g, j = slope(z + h * e, alpha + h * f)
        z_new = z + h * (a + 2 * c + 2 * e + g) / 6
        alpha_new = alpha + h * (b + 2 * d + 2 * f + j) / 6
        endpoint_slope = tan(alpha_new)
        c3 = 2 * z - 2 * z_new + h * (a + endpoint_slope)
        c2 = -3 * z + 3 * z_new - h * (2 * a + endpoint_slope)
        c1 = h * a
        def height_at(t):
            return ((c3 * t + c2) * t + c1) * t + z

        discriminant = c2 * c2 - 3 * c3 * c1
        minimum_t = None
        if discriminant >= 0:
            root_disc = sqrt(discriminant)
            if c2 >= 0:
                denom = c2 + root_disc
                if denom > 0:
                    minimum_t = -c1 / denom
            elif c3 != 0:
                minimum_t = (-c2 + root_disc) / (3 * c3)
        interior_hit = (minimum_t is not None and 0 < minimum_t < 1
                        and height_at(minimum_t) <= 0)
        if z_new <= 0 or interior_hit:
            end = minimum_t if interior_hit else 1.0
            fraction = bisect(height_at, 0, end)
            points.append((x + h * fraction, height_at(fraction), alpha + fraction * (alpha_new - alpha)))
            break
        x, z, alpha = x + h, z_new, alpha_new
        points.append((x, z, alpha))
    return points


def apparent_conditions(distance, eye, turn_height, scale, *, sphere):
    """Inverse of the first visible straight-line ground intersection."""
    if sphere:
        radius = EARTH_RADIUS
        horizon = radius * acos(radius / (radius + eye))
        if distance > horizon:
            return None, None, horizon
        phi = distance / radius
        angle = atan2(eye + 2 * radius * sin(phi / 2) ** 2, radius * sin(phi))
    else:
        angle = atan2(eye, distance)
        horizon = None

    def residual(delta_t):
        profile = Profile(delta_t, scale)
        if sphere:
            ne = profile.normalized_spherical_index(eye)
            return profile.spherical_index_difference(eye, turn_height) - 2 * ne * sin(angle / 2) ** 2
        return profile.index_difference(eye, turn_height) - 2 * profile.index(eye) * sin(angle / 2) ** 2

    if residual(0) > 0 or residual(70) < 0:
        return angle, None, horizon
    return angle, bisect(residual, 0, 70), horizon
