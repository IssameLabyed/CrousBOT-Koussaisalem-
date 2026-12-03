import math
import logging
from typing import Dict, Any, Tuple, Optional
import httpx
from .config import School, IDFM_API_KEY, PRIORITY_CERGY_KEYWORDS

logger = logging.getLogger("crous_bot.geo_transit")


def haversine_distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate the great-circle distance between two points in kilometers."""
    R = 6371.0  # Earth's radius in kilometers
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (
        math.sin(dlat / 2.0) ** 2
        + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return round(R * c, 2)


async def fetch_idfm_transit_time(
    from_lat: float, from_lon: float, to_lat: float, to_lon: float, api_key: str
) -> Optional[Tuple[int, str]]:
    """Query Île-de-France Mobilités / Navitia API for door-to-door transit time."""
    url = "https://prim.iledefrance-mobilites.fr/marketplace/v2/navitia/journeys"
    params = {
        "from": f"{from_lon};{from_lat}",
        "to": f"{to_lon};{to_lat}",
        "count": 1
    }
    headers = {
        "apiKey": api_key,
        "Accept": "application/json"
    }
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.get(url, params=params, headers=headers)
            if resp.status_code == 200:
                data = resp.json()
                journeys = data.get("journeys", [])
                if journeys:
                    duration_sec = journeys[0].get("duration", 0)
                    duration_min = round(duration_sec / 60)
                    summary_sections = []
                    for sec in journeys[0].get("sections", []):
                        mode = sec.get("type", "")
                        display_info = sec.get("display_informations", {})
                        code = display_info.get("code")
                        if code:
                            summary_sections.append(f"{display_info.get('commercial_mode', 'Ligne')} {code}")
                    summary = " > ".join(summary_sections) if summary_sections else "Transit IDFM"
                    return duration_min, summary
    except Exception as e:
        logger.debug(f"IDFM API query failed: {e}")
    return None


def estimate_transit_heuristic(
    distance_km: float,
    residence: Dict[str, Any],
    school: School
) -> Tuple[int, str]:
    """
    Estimates transit duration based on distance, address postal code,
    and public transport connections provided by CROUS.
    """
    address = (residence.get("address") or "").lower()
    public_transports = residence.get("publicTransports") or []

    # Check for direct transport lines (e.g. M14, M13, RER C for 42 Paris)
    direct_line_found = None
    transport_summaries = []

    for pt in public_transports:
        desc = (pt.get("description") or "").upper()
        pt_info = pt.get("publicTransport") or {}
        pt_name = (pt_info.get("name") or "").upper()
        summary_label = f"{pt_name} {desc}".strip()
        if summary_label:
            transport_summaries.append(summary_label)

        for line in school.direct_metro_lines:
            target = f" {line.upper()} "
            padded_desc = f" {desc} "
            if target in padded_desc or desc.startswith(f"{line.upper()} ") or desc.endswith(f" {line.upper()}"):
                direct_line_found = f"Ligne {line}"
                break

    # Determine postal code / zone
    # Paris intramuros (75001-75020)
    is_paris_intramuros = any(f"750{i:02d}" in address or f"751{i:02d}" in address for i in range(1, 21))

    # Base walking and wait time
    walk_and_wait = 8

    if direct_line_found:
        # Direct line (e.g. M14 travels at ~40 km/h)
        travel_time = round((distance_km / 35.0) * 60)
        total_time = walk_and_wait + travel_time
        summary = f"Direct via {direct_line_found} (~{total_time} min)"
        return total_time, summary

    if is_paris_intramuros:
        # Paris intramuros: Metro network density means ~15-35 min anywhere in Paris
        travel_time = round((distance_km / 20.0) * 60)
        total_time = min(40, max(12, walk_and_wait + travel_time + 5))
        trans_hint = transport_summaries[0] if transport_summaries else "Métro Parisien"
        return total_time, f"~{total_time} min ({trans_hint})"

    # Petite Couronne / Suburbs: average speed ~22 km/h with 1 connection transfer
    connection_penalty = 8
    travel_time = round((distance_km / 24.0) * 60)
    total_time = walk_and_wait + travel_time + connection_penalty
    trans_hint = transport_summaries[0] if transport_summaries else "RER / Bus"
    return total_time, f"~{total_time} min ({trans_hint})"


def is_priority_cergy_residence(residence: Dict[str, Any]) -> bool:
    """Return True when a residence is located in the Cergy-Pontoise priority zone."""
    haystack = " ".join([
        str(residence.get("label") or ""),
        str(residence.get("address") or ""),
    ]).lower()
    return any(kw in haystack for kw in PRIORITY_CERGY_KEYWORDS)


async def evaluate_residence_for_school(
    residence: Dict[str, Any],
    school: School,
    cached_transit: Optional[Tuple[int, str]] = None
) -> Tuple[bool, float, int, str]:
    """
    Evaluates whether a residence meets the distance and transit criteria for a school.
    Returns: (is_match, distance_km, transit_minutes, transit_summary)
    """
    is_cergy = is_priority_cergy_residence(residence)
    loc = residence.get("location") or {}
    r_lat = loc.get("lat")
    r_lon = loc.get("lon")

    if r_lat is None or r_lon is None:
        # Missing coordinates, default to matching distance but unverified transit
        summary = "Coordonnées inconnues • Priorité Cergy" if is_cergy else "Coordonnées inconnues"
        return True, 0.0, 0, summary

    dist = haversine_distance_km(r_lat, r_lon, school.lat, school.lon)

    if dist > school.max_distance_km and not is_cergy:
        return False, dist, 999, f"> {school.max_distance_km} km ({dist} km)"

    if cached_transit and cached_transit[0] != 999:
        transit_min, summary = cached_transit
    else:
        # Try IDFM API if key is configured
        if IDFM_API_KEY:
            api_result = await fetch_idfm_transit_time(r_lat, r_lon, school.lat, school.lon, IDFM_API_KEY)
            if api_result:
                transit_min, summary = api_result
            else:
                transit_min, summary = estimate_transit_heuristic(dist, residence, school)
        else:
            transit_min, summary = estimate_transit_heuristic(dist, residence, school)

    if is_cergy:
        if "Priorité Cergy" not in summary:
            summary = f"{summary} • Priorité Cergy"
        return True, dist, transit_min, summary

    is_match = (dist <= school.max_distance_km) and (transit_min <= school.max_transit_minutes)
    return is_match, dist, transit_min, summary
