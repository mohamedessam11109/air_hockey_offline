"""AABB + circle-vs-AABB collision (the table lies in the XZ plane)."""
import math


class AABB:
    __slots__ = ("min", "max")

    def __init__(self, min_corner, max_corner):
        self.min = tuple(float(c) for c in min_corner)
        self.max = tuple(float(c) for c in max_corner)

    @property
    def center(self):
        return tuple((a + b) / 2.0 for a, b in zip(self.min, self.max))

    @property
    def size(self):
        return tuple(b - a for a, b in zip(self.min, self.max))

    def intersects(self, o: "AABB") -> bool:
        return all(self.min[i] <= o.max[i] and self.max[i] >= o.min[i] for i in range(3))

    def contains_xz(self, x: float, z: float) -> bool:
        return self.min[0] <= x <= self.max[0] and self.min[2] <= z <= self.max[2]


def circle_vs_aabb_xz(cx, cz, r, box: AABB):
    """Return (nx, nz, penetration) pushing the circle out of the box, or None."""
    minx, minz, maxx, maxz = box.min[0], box.min[2], box.max[0], box.max[2]
    qx = min(max(cx, minx), maxx)      # closest point on the box
    qz = min(max(cz, minz), maxz)
    dx, dz = cx - qx, cz - qz
    d2 = dx * dx + dz * dz
    if d2 >= r * r:
        return None
    if d2 > 1e-12:
        d = math.sqrt(d2)
        return dx / d, dz / d, r - d
    # centre is inside the box: leave through the nearest face
    left, right, back, front = cx - minx, maxx - cx, cz - minz, maxz - cz
    m = min(left, right, back, front)
    if m == left:
        return -1.0, 0.0, left + r
    if m == right:
        return 1.0, 0.0, right + r
    if m == back:
        return 0.0, -1.0, back + r
    return 0.0, 1.0, front + r
