"""Coordinates: validate and format a point, read it from a Maps URL, frame a tolerance area, find its XYZ tile, split out of pysaiyanweboo.py (#710).

``parse_coordinate``, ``try_parse_maps_url``, ``to_dms``, ``tolerance_area``, ``zoom_for_radius``, ``xyz_tile``, ``maps_urls`` and ``area_texts`` are the
coordinate tool's rules (flutter_navigation_basic's Dart tests and golden vectors are the oracle; ``coordinates.js`` must agree). ``coordinates_validate``
checks a ``coordinates_html`` spec, and ``coordinate_route_html`` / ``coordinate_route_css`` draw the local reference line of ``pswlib.coordinate_route``.
``pysaiyanweboo`` does not re-export these names: callers import them from ``pswlib.coordinates``. The shared helpers stay in ``pysaiyanweboo``;
``coordinates.css`` and ``coordinates.js`` stay in ``pysaiyanweboo``'s stylesheets and browser modules, so ``component_parts("coordinates")`` still serves them.
"""
from __future__ import annotations

import math
import re
from html import escape
from typing import Any
from urllib.parse import urlencode

from pswlib.shared import _attr_json, _shelf_strip
from pswlib.chrome import _CHROME_TOKEN, _chrome_href, _chrome_text

# --- Coordinates: validate and format a point, read it from a Maps URL, frame a tolerance area, find its XYZ tile --------------------
# Absorbs flutter_navigation_basic's coordinate tool (lib/features/coordinate_tool/domain/coordinate_formatter.dart). Its Dart tests and the shared golden
# vectors (tests/fixtures/coordinate_area_cases.json, python/fixtures/ at 39d659e) are the oracle. Python is the reference; ``coordinates.js`` must agree.
# Short-link expansion (maps.app.goo.gl) needs a network and stays out: paste the expanded URL. Hexadecimal numbers are refused (Dart's parser takes them).

EARTH_RADIUS_M = 6371008.8
_COORD_NUMBER = re.compile(r"[+-]?(?:[0-9]+\.?[0-9]*|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")
_COORD_FULLWIDTH = {code: code - 0xFEE0 for code in range(0xFF01, 0xFF5F)} | {0x3000: 0x20, 0x2212: 0x2D}
_MAPS_PATTERNS = tuple(re.compile(pattern, flags) for pattern, flags in (
    (r"[?&#]ll=(-?[0-9]+(?:\.[0-9]+)?)[ \t\r\n\f\v]*,[ \t\r\n\f\v]*(-?[0-9]+(?:\.[0-9]+)?)", re.I | re.A),
    (r"[?&#](?:query|q)=(-?[0-9]+(?:\.[0-9]+)?)[ \t\r\n\f\v]*,[ \t\r\n\f\v]*(-?[0-9]+(?:\.[0-9]+)?)", re.I | re.A),
    (r"!3d(-?[0-9]+(?:\.[0-9]+)?)!4d(-?[0-9]+(?:\.[0-9]+)?)", 0),
    (r"@(-?[0-9]+(?:\.[0-9]+)?)[ \t\r\n\f\v]*,[ \t\r\n\f\v]*(-?[0-9]+(?:\.[0-9]+)?)(?:,|/|z|\?|#|\Z)", 0)))


def fixed(value: float, digits: int) -> str:
    """Like JavaScript's ``toFixed`` and Dart's ``toStringAsFixed``: the exact value rounded half away from zero (Python's ``%.2f`` rounds ties to even)."""
    import decimal
    if value == 0:
        value = 0.0                                              # no "-0.00" for negative zero
    return format(decimal.Decimal(value).quantize(decimal.Decimal(1).scaleb(-digits), rounding=decimal.ROUND_HALF_UP), "f")


def parse_coordinate(latitude: str, longitude: str) -> tuple[float, float]:
    """A checked ``(latitude, longitude)`` from two texts (full-width digits are fine); ``ValueError`` says what is wrong."""
    values = []
    for text in (latitude, longitude):
        text = _shelf_strip(str(text).translate(_COORD_FULLWIDTH))
        if text in ("NaN", "Infinity", "-Infinity", "+Infinity"):
            raise ValueError("Latitude and longitude must be finite numbers.")
        if not _COORD_NUMBER.fullmatch(text):
            raise ValueError("Latitude and longitude must be numbers.")
        values.append(float(text))
    lat, lon = values
    if not math.isfinite(lat) or not math.isfinite(lon):
        raise ValueError("Latitude and longitude must be finite numbers.")
    if not -90 <= lat <= 90:
        raise ValueError("Latitude must be between -90 and 90.")
    if not -180 <= lon <= 180:
        raise ValueError("Longitude must be between -180 and 180.")
    return lat, lon


def _percent_decode(text: str) -> str:
    """Strict percent-decoding like Dart's ``Uri.decodeComponent`` and JavaScript's ``decodeURIComponent``: a bad escape or bad UTF-8 is a ``ValueError``."""
    out, i = bytearray(), 0
    while i < len(text):
        if text[i] == "%":
            if not re.fullmatch(r"[0-9a-fA-F]{2}", text[i + 1:i + 3]):
                raise ValueError("malformed percent escape")
            out.append(int(text[i + 1:i + 3], 16))
            i += 3
        else:
            out += text[i].encode("utf-8", "surrogatepass")
            i += 1
    try:
        return out.decode("utf-8")
    except UnicodeDecodeError as error:
        raise ValueError("invalid UTF-8 in a percent escape") from error


def try_parse_maps_url(text: str) -> tuple[float, float] | None:
    """A point from a Google or Apple Maps URL or share text: ``ll=``, ``query=``/``q=``, a ``!3d..!4d..`` place pin (preferred over ``@``, often only the
    viewport centre), then ``@lat,lng``. Text is tried as written, decoded once, and decoded repeatedly (up to 8 times). ``None`` if nothing usable."""
    raw = _shelf_strip(text.translate(_COORD_FULLWIDTH))
    if not raw:
        return None
    plus = raw.replace("+", " ")
    candidates = [plus]
    try:
        candidates.append(_percent_decode(plus))
    except ValueError:
        pass
    again = plus
    for _ in range(8):
        try:
            following = _percent_decode(again)
        except ValueError:
            break
        if following == again:
            break
        again = following
    candidates.append(again)
    for candidate in candidates:
        for pattern in _MAPS_PATTERNS:
            match = pattern.search(candidate)
            if match:
                try:
                    return parse_coordinate(match.group(1), match.group(2))
                except ValueError:
                    continue
    return None


def to_dms(value: float, *, is_latitude: bool) -> str:
    """``35° 40′ 52.45″ N``: seconds rounded to two places with the carry into minutes and degrees (``179.999999999996`` is ``180° 00′ 00.00″ E``)."""
    absolute = abs(value)
    degrees = math.floor(absolute)
    minute_value = (absolute - degrees) * 60
    minutes = math.floor(minute_value)
    seconds = float(fixed((minute_value - minutes) * 60, 2))
    if seconds >= 60:
        seconds, minutes = 0.0, minutes + 1
        if minutes >= 60:
            minutes, degrees = 0, degrees + 1
    hemisphere = ("S" if value < 0 else "N") if is_latitude else ("W" if value < 0 else "E")
    return f"{degrees}° {minutes:02d}′ {fixed(seconds, 2).rjust(5, '0')}″ {hemisphere}"


def coordinate_text(lat: float, lon: float) -> str:
    return f"{fixed(lat, 6)}, {fixed(lon, 6)}"


def dms_text(lat: float, lon: float) -> str:
    return f"{to_dms(lat, is_latitude=True)}, {to_dms(lon, is_latitude=False)}"


def _normalize_longitude(value: float) -> float:
    while value < -180:
        value += 360
    while value > 180:
        value -= 360
    return value


def tolerance_area(lat: float, lon: float, radius_m: float) -> dict[str, Any]:
    """The box around a point that holds a circle of ``radius_m`` metres: ``south``, ``west``, ``north``, ``east`` and flags for a box that wraps the date line
    (``wraps``) or covers every longitude (``full_longitude``, near a pole). Apple Maps can only take a span (``apple_span``) when neither flag is set."""
    if not math.isfinite(radius_m) or radius_m <= 0:
        raise ValueError("Tolerance radius must be greater than zero.")
    angular = radius_m / EARTH_RADIUS_M
    lat_delta = angular * 180 / math.pi
    south, north = max(-90.0, lat - lat_delta), min(90.0, lat + lat_delta)
    cosine = abs(math.cos(lat * math.pi / 180))
    lon_delta = 180.0 if south <= -90 or north >= 90 or cosine < 1e-12 else min(180, angular / cosine * 180 / math.pi)
    raw_west, raw_east = lon - lon_delta, lon + lon_delta
    full = lon_delta >= 180
    west, east = (-180.0, 180.0) if full else (_normalize_longitude(raw_west), _normalize_longitude(raw_east))
    wraps = not full and (raw_west < -180 or raw_east > 180)
    span = 360.0 if full else (180 - west) + (east + 180) if wraps else abs(east - west)
    return {"lat": lat, "lon": lon, "radius_m": radius_m, "south": south, "west": west, "north": north, "east": east, "wraps": wraps,
            "full_longitude": full, "apple_span": not wraps and not full, "lat_span": abs(north - south), "lon_span": span}


def zoom_for_radius(radius_m: float, latitude: float = 0.0) -> int:
    """A Google Maps zoom (3..20) that roughly frames the radius, about four radii across the viewport at this latitude."""
    if not math.isfinite(radius_m) or radius_m <= 0:
        return 16
    cosine = min(max(abs(math.cos(latitude * math.pi / 180)), 1e-6), 1.0)
    return min(max(math.floor(math.log(40075016.686 * cosine / (radius_m * 4)) / math.log(2)), 3), 20)


def xyz_tile(lat: float, lon: float, zoom: int) -> dict[str, Any]:
    """The Web Mercator (slippy map) tile holding a point at ``zoom`` 0..22; latitudes are held to ±85.05112878°."""
    if type(zoom) is not int or not 0 <= zoom <= 22:
        raise ValueError("XYZ tile zoom must be between 0 and 22.")
    lat = min(max(lat, -85.05112878), 85.05112878)
    n = 2.0 ** zoom
    x = min(max(math.floor((lon + 180) / 360 * n), 0), int(n) - 1)
    mercator = math.log(math.tan(math.pi / 4 + lat * math.pi / 180 / 2))
    y = min(max(math.floor((1 - mercator / math.pi) / 2 * n), 0), int(n) - 1)
    return {"zoom": zoom, "x": x, "y": y, "path": f"{zoom}/{x}/{y}"}


def _query(params: dict[str, str]) -> str:
    return urlencode(params)


def maps_urls(lat: float, lon: float) -> dict[str, str]:
    """Google, Apple and OpenStreetMap static-preview links for a point (Dart's ``Uri.https`` encoding: ``,`` is ``%2C``, a space is ``+``)."""
    point = coordinate_text(lat, lon).replace(" ", "")
    return {"google": "https://www.google.com/maps/search/?" + _query({"api": "1", "query": point}),
            "apple": "https://maps.apple.com/?" + _query({"ll": point, "q": "Coordinates"}),
            "osm_preview": "https://staticmap.openstreetmap.de/staticmap.php?" + _query(
                {"center": point, "zoom": "16", "size": "600x400", "maptype": "mapnik", "markers": point + ",lightblue1"})}


def _radius_text(value: float) -> str:
    return str(int(value)) if value == int(value) else fixed(value, 2)


def area_texts(area: dict[str, Any]) -> dict[str, str]:
    """What the tool offers to copy for a tolerance area: plain text, bounds, bbox, JSON, Google Maps and MapKit snippets, and the two viewport links."""
    lat, lon, f = area["lat"], area["lon"], lambda v: fixed(v, 6)
    radius = _radius_text(area["radius_m"])
    wraps = "true" if area["wraps"] else "false"
    zoom = zoom_for_radius(area["radius_m"], lat)
    apple = {"ll": f"{f(lat)},{f(lon)}", "q": "Tolerance area"}
    if area["apple_span"] and area["lat_span"] > 0 and area["lon_span"] > 0:
        apple["spn"] = f"{f(area['lat_span'])},{f(area['lon_span'])}"
    return {
        "center_radius": f"center: {f(lat)}, {f(lon)}\nradius_m: {radius}",
        "bounds": f"south: {f(area['south'])}\nwest: {f(area['west'])}\nnorth: {f(area['north'])}\neast: {f(area['east'])}\nwraps_antimeridian: {wraps}",
        "bbox": f"[{f(area['west'])}, {f(area['south'])}, {f(area['east'])}, {f(area['north'])}]",
        "json": ('{\n  "center": {\n    "latitude": ' + f(lat) + ',\n    "longitude": ' + f(lon) + '\n  },\n  "radius_m": ' + radius + ',\n  "bounds": {\n    "south": '
                 + f(area["south"]) + ',\n    "west": ' + f(area["west"]) + ',\n    "north": ' + f(area["north"]) + ',\n    "east": ' + f(area["east"])
                 + ',\n    "wraps_antimeridian": ' + wraps + '\n  }\n}'),
        "google_circle": "new google.maps.Circle({\n  center: {\n    lat: " + f(lat) + ",\n    lng: " + f(lon) + "\n  },\n  radius: " + radius + "\n});",
        "mapkit_circle": ("MKCircle(\n  center: CLLocationCoordinate2D(\n    latitude: " + f(lat) + ",\n    longitude: " + f(lon) + "\n  ),\n  radius: " + radius + "\n)"),
        "google_rectangle": ("new google.maps.Rectangle({\n  bounds: {\n    south: " + f(area["south"]) + ",\n    west: " + f(area["west"]) + ",\n    north: "
                             + f(area["north"]) + ",\n    east: " + f(area["east"]) + "\n  }\n});"),
        "mapkit_region": ("MKCoordinateRegion(\n  center: CLLocationCoordinate2D(\n    latitude: " + f(lat) + ",\n    longitude: " + f(lon) + "\n  ),\n  span: MKCoordinateSpan(\n"
                          "    latitudeDelta: " + f(area["lat_span"]) + ",\n    longitudeDelta: " + f(area["lon_span"]) + "\n  )\n)"),
        "google_area_url": f"https://www.google.com/maps/@{f(lat)},{f(lon)},{zoom}z",
        "apple_area_url": "https://maps.apple.com/?" + _query(apple),
    }


def coordinates_validate(spec: Any = None) -> dict[str, Any]:
    """``{"id", "words", "point", "radius", "places", "pins", "share"}``, all optional; ``None`` is the plain tool.

    ``id``      prefixes the fields' ids (default ``coord``)
    ``words``   says the tool in another language: any of the keys ``coordinates_html`` and ``coordinates.js`` use, up to 120 characters each (``bad_point``, ``bad_radius`` and
                ``bad_zoom`` say what a field refuses)
    ``point``   ``{"lat", "lon", "label"?}``: where the tool starts
    ``radius``  the tolerance it starts with: 0 (the point only), 25, 100, 350, 1000 or 3000 metres
    ``places``  1..200 named points ``{"id", "label", "lat", "lon", "href"?}``: a list to pick from, and the places inside the radius (listed when one is).
                ``href`` (a path of this site, an https address, or a ``#fragment`` of this page that keeps the point in its address) opens the place
    ``pins``    a key (``site-map-pins/1``): 📌 keeps up to 100 points with their names and radii in this browser under it
    ``share``   ``True``: open and copy the Maps addresses, a link back to this point (``?lat=&lon=&name=&radius_m=``, read on load), a text to share
    """
    spec = {} if spec is None else spec
    if not isinstance(spec, dict) or set(spec) - {"id", "words", "point", "radius", "places", "pins", "share"}:
        raise ValueError("coordinates: id, words, point, radius, places, pins, share")

    def point(value: Any, what: str) -> tuple[float, float]:
        if not isinstance(value, dict) or any(isinstance(value.get(k), bool) or not isinstance(value.get(k), (int, float)) for k in ("lat", "lon")):
            raise ValueError(f"{what} needs lat and lon as numbers")
        return parse_coordinate(repr(float(value["lat"])), repr(float(value["lon"])))

    out: dict[str, Any] = {"id": spec.get("id", "coord"), "words": spec.get("words", {}), "radius": spec.get("radius", 100), "share": spec.get("share", False), "places": []}
    if not isinstance(out["id"], str) or not _CHROME_TOKEN.fullmatch(out["id"]):
        raise ValueError("coordinates id is a short lower-case token")
    if not isinstance(out["words"], dict) or len(out["words"]) > 80 or any(not isinstance(k, str) or not isinstance(v, str) or not 1 <= len(v) <= 120 for k, v in out["words"].items()):
        raise ValueError("coordinates words are up to 80 texts of 1..120 characters")
    if isinstance(out["radius"], bool) or out["radius"] not in (0, 25, 100, 350, 1000, 3000):
        raise ValueError("coordinates radius is 0, 25, 100, 350, 1000 or 3000 metres")
    if not isinstance(out["share"], bool):
        raise ValueError("coordinates share is true or false")
    start = spec.get("point", {"lat": 35.681236, "lon": 139.767125})
    out["point"] = {**dict(zip(("lat", "lon"), point(start, "coordinates point"))), "label": _chrome_text(start["label"], "the point's label", 80) if "label" in start else ""}
    if set(start) - {"lat", "lon", "label"}:
        raise ValueError("coordinates point: lat, lon, label")
    places = spec.get("places", [])
    if not isinstance(places, list) or len(places) > 200:
        raise ValueError("coordinates places are up to 200")
    for place in places:
        if not isinstance(place, dict) or set(place) - {"id", "label", "lat", "lon", "href"} or not isinstance(place.get("id"), str) or not _CHROME_TOKEN.fullmatch(place["id"]):
            raise ValueError("a place: id (a short lower-case token), label, lat, lon, href")
        lat, lon = point(place, "a place")
        out["places"].append({"id": place["id"], "label": _chrome_text(place.get("label"), "a place's label", 80), "lat": lat, "lon": lon,
                              **({"href": _chrome_href(place["href"])} if "href" in place else {})})
    if len({place["id"] for place in out["places"]}) != len(out["places"]):
        raise ValueError("coordinates places need distinct ids")
    if "pins" in spec:
        if not isinstance(spec["pins"], str) or not re.fullmatch(r"[a-z0-9][a-z0-9./_-]{0,63}", spec["pins"]):
            raise ValueError("coordinates pins is the key they are kept under: lower-case letters, digits, . / _ -")
        out["pins"] = spec["pins"]
    return out



def coordinate_route_html(spec: Any) -> str:
    """Local direct-line reference, reusing checked named points and coordinate validation."""
    from pswlib import coordinate_route

    if not isinstance(spec, dict) or set(spec) - {"id", "words", "point", "end", "places", "landmarks", "radius"} or "end" not in spec:
        raise ValueError("coordinate route: id, words, point, end, places, landmarks, radius")
    source = {k: v for k, v in spec.items() if k not in {"end", "landmarks"}}
    normalized = coordinates_validate(source)
    normalized["end"] = coordinates_validate({"point": spec["end"]})["point"]
    normalized.pop("share")
    ids = {p["id"] for p in normalized["places"]}
    landmarks = spec.get("landmarks", [])
    if not isinstance(landmarks, list) or any(not isinstance(k, str) or k not in ids for k in landmarks) or len(set(landmarks)) != len(landmarks):
        raise ValueError("landmarks: unique IDs from places")
    normalized["landmarks"] = landmarks
    words = {**coordinate_route.WORDS, **normalized["words"]}
    if len(words["directions"].split(",")) != 8 or any(not part.strip() for part in words["directions"].split(",")):
        raise ValueError("directions: eight comma-separated compass labels")
    normalized["words"] = words
    return coordinate_route.route_html(normalized)


def coordinate_route_css() -> str:
    from pswlib import coordinate_route

    return coordinate_route.CSS


def coordinates_html(spec: Any = None) -> str:
    """The coordinate tool as semantic HTML: a point (typed or read from a Maps URL), a tolerance radius, a tile zoom, and the results the page fills in.

    With a spec (``coordinates_validate``) it also offers named places, 📌 pins kept in this browser, and open / copy / share; ``words`` says it all in
    another language (and the tool is ``translate="no"``: a chrome's 🌐 leaves it alone). ``bindCoordinates()`` binds whichever of these the markup holds."""
    plain = spec is None
    spec = coordinates_validate(spec)
    say = {"title": "Coordinates", "lead": "Enter coordinates or paste a full Google or Apple Maps URL. Short links are not expanded.",
           "lat": "Latitude", "lon": "Longitude", "url": "Or paste a Maps URL", "use": "Use this URL", "tolerance": "Tolerance", "custom_radius": "Custom radius (metres)",
           "zoom": "Tile zoom (0 to 22)", "r0": "Point only", "r25": "Exact / GPS", "r100": "Building / facility", "r350": "Station / campus", "r1000": "Park / large facility",
           "r3000": "District / loose area", "custom": "Custom", "place": "Place", "free": "Free input", "name": "Name (optional)", "open_google": "Open Google Maps",
           "open_apple": "Open Apple Maps", "open_place": "Open this place", "pin": "📌 Pin", "copy_google": "Copy the Google address", "copy_apple": "Copy the Apple address",
           "copy_link": "Copy the link to this point", "share": "Share", "share_text": "Text to share", "nearby": "Places inside the radius", "pins": "Pinned points",
           "pin_note": "Kept in this browser. Hand someone the link to this point and they open the same coordinates.", "details": "All formats", **spec["words"]}
    w, key, at = (lambda name: escape(say[name])), escape(spec["id"], quote=True), spec["point"]
    presets = (*((0,) if not plain else ()), 25, 100, 350, 1000, 3000, "custom")
    radios = "".join(f'<label><input type="radio" name="{key}-preset" value="{v}"{" checked" if v == spec["radius"] else ""}> '
                     f'{w("custom") if v == "custom" else w(f"r{v}")}{"" if v in (0, "custom") else f" ({v} m)"}</label>' for v in presets)
    extras = spec["share"] or "pins" in spec
    # its own words are its language: translate=no keeps a chrome's 🌐 from reading one as a catalogue word (地点 is "places" in Chinese)
    data = (f" data-words='{_attr_json(spec['words'])}' translate=\"no\"" if spec["words"] else "") + \
           (f" data-places='{_attr_json(spec['places'])}'" if spec["places"] else "") + \
           (f' data-pins="{escape(spec["pins"], quote=True)}"' if "pins" in spec else "") + (" data-link" if extras else "")
    lat_text, lon_text = fixed(at["lat"], 6), fixed(at["lon"], 6)
    # Match bindCoordinates' first place against the values actually read from the rendered inputs.
    # Re-reading a rounded negative zero produces zero (as in JavaScript toFixed).
    start = (fixed(float(lat_text), 6), fixed(float(lon_text), 6))
    selected = next((p["id"] for p in spec["places"] if (fixed(p["lat"], 6), fixed(p["lon"], 6)) == start), "")
    place = (f'<label for="{key}-place">{w("place")}</label><select class="ui-input" id="{key}-place" data-place><option value="">{w("free")}</option>'
             + "".join(f'<option value="{escape(p["id"], quote=True)}"{" selected" if p["id"] == selected else ""}>{escape(p["label"])}</option>' for p in spec["places"]) + "</select>") if spec["places"] else ""
    name = (f'<label for="{key}-name">{w("name")}</label><input class="ui-input" id="{key}-name" data-name maxlength="80" autocomplete="off" '
            f'value="{escape(at["label"], quote=True)}">') if extras else ""
    # 📤 a chrome's share takes the open links (🔗 with 📋 their address), the point link and the share text; the address buttons are its twins
    link = lambda kind, hidden="": (f'<a class="ui-button" data-open="{kind}" target="_blank" rel="noopener noreferrer" data-chrome-copy="{w("open_" + kind)}" data-chrome-share{hidden}>'
                                    f'{w("open_" + kind)}</a>')
    opens = f'<p class="ui-coord-bar">{link("google")}{link("apple")}{link("place", " hidden") if spec["places"] else ""}</p>' if spec["share"] else ""
    button = lambda attr, word, clip="": f'<button class="ui-button" type="button" {attr}{clip}>{w(word)}</button>'
    acts = (f'<p class="ui-coord-bar">{button("data-pin", "pin") if "pins" in spec else ""}'
            + (button('data-copy="google"', "copy_google", " data-chrome-twin") + button('data-copy="apple"', "copy_apple", " data-chrome-twin")
               + button('data-copy="link"', "copy_link", f' data-chrome-copy="{w("link") if "link" in say else w("copy_link")}" data-chrome-share') + button("data-share", "share", f' data-chrome-share="{w("share")}"')
               if spec["share"] else "") + "</p>") if extras else ""
    text = (f'<label for="{key}-share">{w("share_text")}</label><textarea class="ui-input" id="{key}-share" data-share-text rows="6" readonly data-chrome-copy="{w("share_text")}" data-chrome-share></textarea>') if spec["share"] else ""
    note = '<p class="ui-muted" role="status" aria-live="polite" data-note></p>' if extras else ""
    near = f'<div data-nearby hidden><h3>{w("nearby")}</h3><p class="ui-muted" data-nearby-count></p><ul data-nearby-list></ul></div>' if spec["places"] else ""
    pins = f'<h3>{w("pins")}</h3><p class="ui-muted" data-pin-storage>{w("pin_note")}</p><ul class="ui-coord-pins" data-pins-list></ul>' if "pins" in spec else ""
    # The current point and stored points share one output surface. Inputs are grouped, not a panel per field.
    field = lambda label, control: f'<div><label for="{key}-{label}">{w(label)}</label>{control}</div>'
    point = '<div class="ui-coord-fields">' + field("lat", f'<input class="ui-input" id="{key}-lat" data-lat value="{lat_text}" inputmode="decimal" autocomplete="off">') + field("lon", f'<input class="ui-input" id="{key}-lon" data-lon value="{lon_text}" inputmode="decimal" autocomplete="off">') + "</div>"
    names = (f'<div class="ui-coord-fields">{"<div>" + place + "</div>" if place else ""}{"<div>" + name + "</div>" if name else ""}</div>') if place or name else ""
    status = '<p class="ui-muted" role="status" aria-live="polite" data-status></p>'
    url = (f'<label for="{key}-url">{w("url")}</label><input class="ui-input" id="{key}-url" data-url autocomplete="off">'
           f'<p class="ui-coord-bar"><button class="ui-button" type="button" data-use-url>{w("use")}</button></p>')
    radius = f'<label for="{key}-radius">{w("custom_radius")}</label><input class="ui-input" id="{key}-radius" data-radius type="number" min="1" step="any" value="500">'
    zoom = f'<label for="{key}-zoom">{w("zoom")}</label><input class="ui-input" id="{key}-zoom" data-zoom type="number" min="0" max="22" step="1" value="16">'
    inputs = (f'{names}{point}{url}{status}<fieldset class="ui-coord-bar"><legend>{w("tolerance")}</legend>{radios}</fieldset>'
              f'<div class="ui-coord-fields"><div>{radius}</div><div>{zoom}</div></div>')
    out = "<dl data-out></dl>" if plain else f'<details><summary>{w("details")}</summary>{text}<dl data-out></dl></details>'
    result = f'<output data-point-preview aria-live="polite"></output>{acts}{opens}{note}{near}{pins}{out}'
    return (f'<section class="ui-panel ui-coord" id="{key}" data-ui-coord{data}><h2>{w("title")}</h2><p class="ui-muted">{w("lead")}</p>'
            f'<div class="ui-coord-workspace"><div>{inputs}</div><div class="ui-coord-result">{result}</div></div></section>')
