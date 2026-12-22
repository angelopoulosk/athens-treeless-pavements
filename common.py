"""Geometry shared by the steps. Metres, x east and y NORTH, around the Municipality of Athens."""
import math
LAT0, LNG0 = 37.94, 23.675
MY, MX = 110950, 111320 * math.cos(math.radians(37.99))
def xy(lat, lng): return ((lng - LNG0) * MX, (lat - LAT0) * MY)
def bearing(a, b): return math.degrees(math.atan2(b[0] - a[0], b[1] - a[1])) % 360
def length(P): return sum(math.dist(a, b) for a, b in zip(P, P[1:]))
def nearest(p, P):
    """(distance, share of the way along P) of the point of the line P nearest to p"""
    total, done, best = length(P) or 1, 0, (1e9, 0)
    for a, b in zip(P, P[1:]):
        ex, ey = b[0] - a[0], b[1] - a[1]; l = math.hypot(ex, ey)
        t = max(0, min(1, ((p[0] - a[0]) * ex + (p[1] - a[1]) * ey) / (l * l or 1e-9)))
        d = math.hypot(p[0] - a[0] - t * ex, p[1] - a[1] - t * ey)
        if d < best[0]: best = (d, (done + t * l) / total)
        done += l
    return best
def at(P, share, side=0):
    """the point a share of the way along P, moved `side` metres to the left (negative: right)"""
    left = share * length(P)
    for a, b in zip(P, P[1:]):
        l = math.dist(a, b)
        if left <= l and l > 0:
            ux, uy = (b[0] - a[0]) / l, (b[1] - a[1]) / l
            return a[0] + ux * left - uy * side, a[1] + uy * left + ux * side
        left -= l
    return P[-1]
