"""Route-geometrie: GPX inlezen, herbemonsteren, afstand, richting en helling."""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import gpxpy
import numpy as np

R_EARTH = 6371000.0


def haversine(lat1, lon1, lat2, lon2):
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dp = p2 - p1
    dl = np.radians(np.asarray(lon2) - np.asarray(lon1))
    a = np.sin(dp / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2) ** 2
    return 2 * R_EARTH * np.arcsin(np.sqrt(a))


def bearing(lat1, lon1, lat2, lon2):
    """Kompasrichting in graden (0 = noord, 90 = oost)."""
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dl = np.radians(np.asarray(lon2) - np.asarray(lon1))
    x = np.sin(dl) * np.cos(p2)
    y = np.cos(p1) * np.sin(p2) - np.sin(p1) * np.cos(p2) * np.cos(dl)
    return (np.degrees(np.arctan2(x, y)) + 360) % 360


def angle_diff(a, b):
    """Kleinste absolute hoekverschil in graden."""
    d = (np.asarray(a) - np.asarray(b) + 180) % 360 - 180
    return np.abs(d)


def to_local_xy(lat, lon, lat0, lon0):
    """Equirectangulaire projectie naar meters rond (lat0, lon0)."""
    x = np.radians(np.asarray(lon) - lon0) * R_EARTH * math.cos(math.radians(lat0))
    y = np.radians(np.asarray(lat) - lat0) * R_EARTH
    return x, y


@dataclass
class Route:
    """Een route als rij punten met hoogte, afstand, richting en helling. Lengtes in meters, helling als fractie (0,05
    is 5%). De trainer, de wind en het hoogteprofiel gebruiken allemaal dit ene object."""

    name: str
    lat: np.ndarray
    lon: np.ndarray
    ele: np.ndarray
    dist: np.ndarray = field(init=False)  # cumulatieve afstand (m)
    heading: np.ndarray = field(init=False)  # rijrichting per punt (graden)
    grade: np.ndarray = field(init=False)  # helling per punt (fractie, 0.05 = 5%)

    def __post_init__(self):
        self.lat = np.asarray(self.lat, float)
        self.lon = np.asarray(self.lon, float)
        self.ele = np.asarray(self.ele, float)
        seg = haversine(self.lat[:-1], self.lon[:-1], self.lat[1:], self.lon[1:])
        self.dist = np.concatenate([[0.0], np.cumsum(seg)])
        self._compute_heading_grade()

    @property
    def length(self) -> float:
        return float(self.dist[-1])

    def _compute_heading_grade(self):
        """Berekent richting en helling per punt, gladgestreken en begrensd op ±25%. Ruwe GPS-hoogtes geven anders
        sprongen waar de trainer van schokt."""
        n = len(self.lat)
        if n < 2:
            self.heading = np.zeros(n)
            self.grade = np.zeros(n)
            return
        # Richting over een venster van ~20 m, zodat GPS-ruis het beeld niet laat schudden
        self.heading = np.zeros(n)
        for i in range(n):
            j0 = np.searchsorted(self.dist, self.dist[i] - 10)
            j1 = min(n - 1, np.searchsorted(self.dist, self.dist[i] + 10))
            j0 = min(j0, n - 2)
            if j1 <= j0:
                j1 = j0 + 1
            self.heading[i] = bearing(self.lat[j0], self.lon[j0], self.lat[j1], self.lon[j1])
        # Helling: hoogte gladstrijken over ~60 m en dan differentiëren
        ele = self.ele.copy()
        if np.all(np.isnan(ele)):
            ele = np.zeros(n)
        ele = np.interp(self.dist, self.dist[~np.isnan(ele)], ele[~np.isnan(ele)])
        # gelijkmatig raster van 5 m, symmetrisch gemiddelde over 60 m (geen trapjes door ongelijke puntafstand)
        if self.length > 0:
            g5 = np.arange(0, self.length + 5, 5.0)
            e5 = np.pad(np.interp(g5, self.dist, ele), 6, mode="edge")
            sm = np.interp(self.dist, g5, np.convolve(e5, np.ones(13) / 13, mode="valid"))
        else:
            sm = ele
        g = np.gradient(sm, self.dist, edge_order=1) if self.length > 0 else np.zeros(n)
        self.ele = sm
        self.grade = np.clip(np.nan_to_num(g), -0.25, 0.25)

    def resample(self, step: float) -> "Route":
        """Route opnieuw bemonsteren op vaste afstand (m)."""
        d = np.arange(0, self.length + 1e-6, step)
        if d[-1] < self.length:
            d = np.append(d, self.length)
        return Route(
            self.name,
            np.interp(d, self.dist, self.lat),
            np.interp(d, self.dist, self.lon),
            np.interp(d, self.dist, self.ele),
        )

    def at(self, d: float):
        """(lat, lon, ele, heading, grade) op afstand d."""
        d = float(np.clip(d, 0, self.length))
        i = int(np.clip(np.searchsorted(self.dist, d), 0, len(self.dist) - 1))
        return (
            float(np.interp(d, self.dist, self.lat)),
            float(np.interp(d, self.dist, self.lon)),
            float(np.interp(d, self.dist, self.ele)),
            float(self.heading[i]),
            float(np.interp(d, self.dist, self.grade)),
        )

    def to_dict(self, step: float = 10.0) -> dict:
        """De route voor de browser, om de `step` meter. Bij een gebouwde wereld komen hoogte en helling uit die wereld,
        zodat beeld en trainer gelijk zijn."""
        if getattr(self, "is_world", False):
            d = np.arange(0, self.length, step)
            if not len(d) or self.length - d[-1] > 0.01:
                d = np.append(d, self.length)
            else:
                d[-1] = self.length
            return dict(
                name=self.name,
                length=self.length,
                dist=d.round(3).tolist(),
                **{
                    k: np.interp(d, self.dist, getattr(self, k)).round(prec).tolist()
                    for k, prec in [('lat', 7), ('lon', 7), ('ele', 3), ('grade', 5)]
                },
            )
        r = self.resample(step)
        return {
            "name": self.name,
            "length": self.length,
            "dist": r.dist.round(1).tolist(),
            "lat": r.lat.round(7).tolist(),
            "lon": r.lon.round(7).tolist(),
            "ele": r.ele.round(1).tolist(),
            "grade": r.grade.round(4).tolist(),
        }

    def to_gpx(self) -> str:
        """De route als GPX-tekst."""
        g = gpxpy.gpx.GPX()
        trk = gpxpy.gpx.GPXTrack(name=self.name)
        seg = gpxpy.gpx.GPXTrackSegment()
        for la, lo, el in zip(self.lat, self.lon, self.ele):
            seg.points.append(gpxpy.gpx.GPXTrackPoint(float(la), float(lo), elevation=float(el)))
        trk.segments.append(seg)
        g.tracks.append(trk)
        return g.to_xml()


def remove_backtracks(route: "Route", tol: float = 2.5, max_path: float = 40.0, min_extra: float = 6.0) -> "Route":
    """Haal GPS-foutjes van een paar meter heen en weer (en kleine rondjes) uit de route.

    Komt de route binnen `max_path` meter rijden weer binnen `tol` meter van een eerder punt terug, terwijl hij
    daar minstens `min_extra` meter omheen heeft gereden, dan is dat een spoortje heen en weer: dat stuk vervalt.
    Haarspeldbochten blijven: hun benen liggen meer dan een wegbreedte uit elkaar."""
    if route.length < 30 or len(route.lat) < 4:
        return route
    r = route.resample(2.0)
    x, y = to_local_xy(r.lat, r.lon, float(r.lat[0]), float(r.lon[0]))
    P = np.stack([x, y], 1)
    n = len(P)
    look = int(max_path / 2.0)
    keep = []
    i = 0
    while i < n:
        keep.append(i)
        hi = min(n, i + look + 1)
        if hi - i > 3:
            d = np.hypot(*(P[i + 3 : hi] - P[i]).T)
            path = (np.arange(i + 3, hi) - i) * 2.0
            cand = np.nonzero((d < tol) & (path > d + min_extra))[0]
            if len(cand):
                i = i + 3 + int(cand[-1])  # verste terugkeer: hele spoortje in één keer weg
                continue
        i += 1
    if len(keep) == n:
        return route
    k = np.array(keep)
    out = Route(route.name, r.lat[k], r.lon[k], r.ele[k])
    out.backtracks_removed = round(route.length - out.length, 1)
    return out


def route_from_gpx(text: str, name: str = "route") -> Route:
    """Leest een GPX: een opgenomen track of anders een geplande route. Dubbele punten en ontbrekende hoogtes worden
    opgelost."""
    g = gpxpy.parse(text)
    pts = [p for t in g.tracks for s in t.segments for p in s.points]
    if not pts:
        pts = [p for r in g.routes for p in r.points]
    if len(pts) < 2:
        raise ValueError("GPX bevat te weinig punten")
    lat = [p.latitude for p in pts]
    lon = [p.longitude for p in pts]
    ele = [p.elevation if p.elevation is not None else np.nan for p in pts]
    # dubbele punten eruit
    keep = [0]
    for i in range(1, len(lat)):
        if haversine(lat[keep[-1]], lon[keep[-1]], lat[i], lon[i]) > 0.5:
            keep.append(i)
    # naam uit de GPX zelf (bijv. 'Rondje Haren') gaat voor de bestandsnaam
    own = next((t.name for t in [*g.tracks, *g.routes] if (t.name or "").strip()), None) or g.name
    return remove_backtracks(
        Route(
            (own or name).strip()[:80] or name, [lat[i] for i in keep], [lon[i] for i in keep], [ele[i] for i in keep]
        )
    )


def route_from_coords(coords, name: str = "route") -> Route:
    """coords: lijst van [lon, lat, (ele)] zoals in GeoJSON van BRouter."""
    lon = [c[0] for c in coords]
    lat = [c[1] for c in coords]
    ele = [c[2] if len(c) > 2 and c[2] is not None else np.nan for c in coords]
    return Route(name, lat, lon, ele)
