"""Office radius check. The distance is computed here on the server; the phone only shows it."""

import math

from frappe.utils import flt

INSIDE = "Di area kantor"
PENDING = "Menunggu persetujuan"
APPROVED = "Disetujui"
REJECTED = "Ditolak"
REASONS = ("Perjalanan dinas", "Kerja lapangan")
EARTH_RADIUS_M = 6371000


def distance_m(lat1, lon1, lat2, lon2):
	"""Great-circle distance in metres (haversine)."""
	p1, p2 = math.radians(lat1), math.radians(lat2)
	dp, dl = p2 - p1, math.radians(lon2 - lon1)
	a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
	return 2 * EARTH_RADIUS_M * math.asin(math.sqrt(a))


def office_active(s):
	return bool(s.require_office_radius) and not (s.office_lat == 0 and s.office_lon == 0)


def classify(s, lat, lon):
	"""Return (status, distance in metres or None). No GPS fix counts as outside."""
	if not office_active(s):
		return INSIDE, None
	lat, lon = flt(lat), flt(lon)
	if lat == 0 and lon == 0:
		return PENDING, None
	d = distance_m(s.office_lat, s.office_lon, lat, lon)
	return (INSIDE if d <= s.office_radius_m else PENDING), d


def label(d):
	"""'120 m' or '3,2 km' (Indonesian decimal comma). None -> 'lokasi tidak terbaca'."""
	if d is None:
		return "lokasi tidak terbaca"
	if d < 1000:
		return f"{round(d)} m"
	return f"{d / 1000:.1f}".replace(".", ",") + " km"
