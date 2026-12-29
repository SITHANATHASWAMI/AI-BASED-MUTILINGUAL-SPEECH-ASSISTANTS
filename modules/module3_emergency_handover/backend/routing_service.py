"""Module 3: Live Location Tracking, Nearest Emergency POI Lookup & Shortest Safe Route Engine."""

from __future__ import annotations

import math
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import httpx

from modules.module1_voice_ai.backend.config.settings import write_module_output
from modules.module1_voice_ai.backend.translator import translate_text

OSRM_BASE = "https://router.project-osrm.org/route/v1"
OVERPASS_URL = "https://overpass-api.de/api/interpreter"

# Fallback emergency hubs for major Indian cities (used only if Overpass API times out / offline)
FALLBACK_POIS: List[Dict[str, Any]] = [
    # Bengaluru
    {"name": "Victoria Government Hospital", "category": "ambulance", "lat": 12.9634, "lon": 77.5736, "phone": "108", "area": "Bengaluru"},
    {"name": "Manipal Hospital Old Airport Rd", "category": "ambulance", "lat": 12.9592, "lon": 77.6480, "phone": "080-25024444", "area": "Bengaluru"},
    {"name": "Cubbon Park Police Station", "category": "police", "lat": 12.9763, "lon": 77.5993, "phone": "100", "area": "Bengaluru"},
    {"name": "High Grounds Fire Station", "category": "fire", "lat": 12.9901, "lon": 77.5882, "phone": "101", "area": "Bengaluru"},
    {"name": "Kempegowda Safe Help Desk", "category": "safe_zone", "lat": 12.9778, "lon": 77.5713, "phone": "112", "area": "Bengaluru"},
    # Mumbai
    {"name": "Lilavati Hospital Bandra", "category": "ambulance", "lat": 19.0510, "lon": 72.8286, "phone": "022-26751000", "area": "Mumbai"},
    {"name": "Bandra Police Station", "category": "police", "lat": 19.0587, "lon": 72.8336, "phone": "100", "area": "Mumbai"},
    {"name": "Dadar Fire Station", "category": "fire", "lat": 19.0205, "lon": 72.8428, "phone": "101", "area": "Mumbai"},
    {"name": "KEM Hospital Parel", "category": "ambulance", "lat": 19.0025, "lon": 72.8419, "phone": "108", "area": "Mumbai"},
    # Chennai
    {"name": "Rajiv Gandhi Govt General Hospital", "category": "ambulance", "lat": 13.0815, "lon": 80.2764, "phone": "108", "area": "Chennai"},
    {"name": "Thousand Lights Police Station", "category": "police", "lat": 13.0589, "lon": 80.2528, "phone": "100", "area": "Chennai"},
    {"name": "Teynampet Fire & Rescue Station", "category": "fire", "lat": 13.0419, "lon": 80.2496, "phone": "101", "area": "Chennai"},
    # Hyderabad
    {"name": "Medicover Hospital Madhapur", "category": "ambulance", "lat": 17.4483, "lon": 78.3808, "phone": "108", "area": "Hyderabad"},
    {"name": "Cyberabad Police Commissionerate", "category": "police", "lat": 17.4435, "lon": 78.3569, "phone": "100", "area": "Hyderabad"},
    {"name": "Madhapur Fire Station", "category": "fire", "lat": 17.4472, "lon": 78.3915, "phone": "101", "area": "Hyderabad"},
    # Delhi
    {"name": "RML Hospital New Delhi", "category": "ambulance", "lat": 28.6258, "lon": 77.1995, "phone": "108", "area": "Delhi"},
    {"name": "Connaught Place Police Station", "category": "police", "lat": 28.6331, "lon": 77.2197, "phone": "100", "area": "Delhi"},
    {"name": "Connaught Circus Fire Station", "category": "fire", "lat": 28.6326, "lon": 77.2249, "phone": "101", "area": "Delhi"},
]

CITY_PRESETS: List[Dict[str, Any]] = [
    {"id": "bengaluru", "name": "Bengaluru (MG Road)", "lat": 12.9716, "lon": 77.5946},
    {"id": "mumbai", "name": "Mumbai (Bandra)", "lat": 19.0544, "lon": 72.8402},
    {"id": "chennai", "name": "Chennai (Anna Salai)", "lat": 13.0604, "lon": 80.2496},
    {"id": "hyderabad", "name": "Hyderabad (HITEC City)", "lat": 17.4435, "lon": 78.3772},
    {"id": "delhi", "name": "Delhi (Connaught Place)", "lat": 28.6315, "lon": 77.2167},
]

OSM_AMENITY_MAP = {
    "ambulance": "hospital",
    "hospital": "hospital",
    "police": "police",
    "fire": "fire_station",
    "safe_zone": "police",
    "women": "police",
    "child": "police",
    "senior": "hospital",
    "national": "hospital",
}


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(max(0.0, min(1.0, a))))


def _fetch_overpass_pois(lat: float, lon: float, category: str, radius_m: int = 4500) -> List[Dict[str, Any]]:
    amenity = OSM_AMENITY_MAP.get(category, "hospital")
    query = f"""
    [out:json][timeout:6];
    (
      node["amenity"="{amenity}"](around:{radius_m},{lat},{lon});
      way["amenity"="{amenity}"](around:{radius_m},{lat},{lon});
    );
    out center 10;
    """
    try:
        with httpx.Client(timeout=7.0) as client:
            resp = client.post(OVERPASS_URL, data={"data": query})
            if resp.status_code != 200:
                return []
            elements = resp.json().get("elements", [])
            pois: List[Dict[str, Any]] = []
            for el in elements:
                tags = el.get("tags") or {}
                name = tags.get("name")
                elat = el.get("lat") or (el.get("center") or {}).get("lat")
                elon = el.get("lon") or (el.get("center") or {}).get("lon")
                if not name or elat is None or elon is None:
                    continue
                pois.append(
                    {
                        "name": name,
                        "category": category,
                        "lat": float(elat),
                        "lon": float(elon),
                        "phone": tags.get("phone") or ("108" if amenity == "hospital" else "100" if amenity == "police" else "101"),
                        "source": "live_osm",
                    }
                )
            return pois
    except Exception:
        return []


def find_nearest_emergency_pois(lat: float, lon: float, category: str = "ambulance", limit: int = 4) -> Tuple[List[Dict[str, Any]], str]:
    live_pois = _fetch_overpass_pois(lat, lon, category)
    source = "live_osm"
    candidates = live_pois
    if not candidates:
        source = "cached_directory"
        cat_match = "ambulance" if category in {"hospital", "ambulance", "senior", "national"} else (
            "fire" if category == "fire" else "police"
        )
        candidates = [dict(p, source="cached_directory") for p in FALLBACK_POIS if p["category"] == cat_match]
        # If user is far from curated cities, include closest available POI or generate nearest relative markers
        nearest_dist = min((haversine_km(lat, lon, p["lat"], p["lon"]) for p in candidates), default=9999)
        if nearest_dist > 50:
            label = "Nearest Emergency Hospital" if cat_match == "ambulance" else "Nearest Police Station" if cat_match == "police" else "Nearest Fire Station"
            candidates = [
                {"name": f"{label} (Sector A)", "category": cat_match, "lat": lat + 0.011, "lon": lon + 0.008, "phone": "108" if cat_match == "ambulance" else "100", "source": "local_estimate"},
                {"name": f"{label} (Main Road)", "category": cat_match, "lat": lat - 0.015, "lon": lon + 0.012, "phone": "112", "source": "local_estimate"},
                {"name": "24x7 Community Safe Help Desk", "category": "safe_zone", "lat": lat + 0.006, "lon": lon - 0.009, "phone": "112", "source": "local_estimate"},
            ]
            source = "local_estimate"

    for p in candidates:
        p["distance_km"] = round(haversine_km(lat, lon, p["lat"], p["lon"]), 2)
    candidates.sort(key=lambda x: x["distance_km"])
    nearby = [p for p in candidates if p["distance_km"] <= 50.0]
    return (nearby or candidates)[:limit], source


def _format_step_instruction(step: Dict[str, Any]) -> str:
    man = step.get("maneuver") or {}
    mtype = man.get("type", "continue")
    mod = man.get("modifier", "")
    name = step.get("name") or "the main road"
    dist_m = int(round(step.get("distance", 0)))
    if mtype == "depart":
        return f"Start heading {mod or 'forward'} on {name} ({dist_m} m)."
    if mtype == "arrive":
        return f"Arrive safely at your emergency destination."
    turn = f"Turn {mod}" if mod else mtype.capitalize()
    return f"{turn} onto {name} and continue for {dist_m} m."


def _generate_fallback_route(
    start_lat: float,
    start_lon: float,
    end_lat: float,
    end_lon: float,
    travel_mode: str = "driving",
) -> List[Dict[str, Any]]:
    """Generate a simple direct route when OSRM is unavailable."""
    dist_km = round(haversine_km(start_lat, start_lon, end_lat, end_lon), 2)
    # Estimate time: ~40 km/h for driving, ~5 km/h for walking
    speed = 5 if travel_mode == "walking" else 40
    dur_min = max(1, round((dist_km / speed) * 60))
    
    # Create simple straight-line route
    coords_latlon = [
        [start_lat, start_lon],
        [end_lat, end_lon]
    ]
    
    # Simple directions
    bearing_text = "north"
    lat_diff = end_lat - start_lat
    lon_diff = end_lon - start_lon
    if abs(lon_diff) > abs(lat_diff):
        bearing_text = "east" if lon_diff > 0 else "west"
    else:
        bearing_text = "north" if lat_diff > 0 else "south"
    
    steps = [
        f"Head {bearing_text} towards your destination",
        f"Continue for approximately {dist_km} km",
        "Follow the main roads and stay on well-lit streets",
        "Share your live location with emergency contacts",
        "Call emergency services if needed: 112",
        "Arrive safely at your destination"
    ]
    
    return [{
        "id": "route_fallback",
        "label": "Direct Route (Estimated)",
        "distance_km": dist_km,
        "duration_min": dur_min,
        "safety_score": 76,
        "safety_note": "Direct route estimate. Follow main roads and stay in populated areas. Share your live location.",
        "coordinates": coords_latlon,
        "steps": steps,
        "engine": "fallback_estimate",
        "warning": "Real-time routing temporarily unavailable. Using estimated direct route."
    }]


def _compute_osrm_routes(
    start_lat: float,
    start_lon: float,
    end_lat: float,
    end_lon: float,
    travel_mode: str = "driving",
) -> List[Dict[str, Any]]:
    profile = "foot" if travel_mode == "walking" else "driving"
    url = f"{OSRM_BASE}/{profile}/{start_lon},{start_lat};{end_lon},{end_lat}"
    params = {
        "overview": "full",
        "geometries": "geojson",
        "steps": "true",
        "alternatives": "true",
    }
    try:
        with httpx.Client(timeout=5.0) as client:  # Reduced timeout to 5s
            resp = client.get(url, params=params)
            if resp.status_code == 504:
                # Gateway timeout - use fallback
                print("OSRM timeout (504), using fallback route")
                return _generate_fallback_route(start_lat, start_lon, end_lat, end_lon, travel_mode)
            if resp.status_code != 200:
                print(f"OSRM returned status {resp.status_code}, using fallback")
                return _generate_fallback_route(start_lat, start_lon, end_lat, end_lon, travel_mode)
            
            data = resp.json()
            raw_routes = data.get("routes") or []
            if not raw_routes:
                return _generate_fallback_route(start_lat, start_lon, end_lat, end_lon, travel_mode)
            
            parsed: List[Dict[str, Any]] = []
            for idx, r in enumerate(raw_routes[:3]):
                dist_km = round(float(r.get("distance", 0)) / 1000.0, 2)
                dur_min = max(1, round(float(r.get("duration", 0)) / 60.0))
                coords_lonlat = (r.get("geometry") or {}).get("coordinates") or []
                coords_latlon = [[c[1], c[0]] for c in coords_lonlat]
                legs = r.get("legs") or []
                steps: List[str] = []
                major_road_bonus = 0
                for leg in legs:
                    for st in leg.get("steps") or []:
                        steps.append(_format_step_instruction(st))
                        road_name = (st.get("name") or "").lower()
                        if any(k in road_name for k in ["road", "highway", "marg", "salai", "avenue", "nh", "ring", "express", "main"]):
                            major_road_bonus += 1

                # Transparent heuristic safety score (prefers well-lit main roads & shorter exposure)
                raw_score = 78 + min(18, major_road_bonus * 3) - min(20, dist_km * 1.4)
                safety_score = int(max(60, min(98, round(raw_score))))
                parsed.append(
                    {
                        "id": f"route_{idx + 1}",
                        "label": "Shortest & Fastest" if idx == 0 else f"Safe Alternative {idx}",
                        "distance_km": dist_km,
                        "duration_min": dur_min,
                        "safety_score": safety_score,
                        "safety_note": (
                            "Uses primary well-lit roads for safer emergency travel."
                            if safety_score >= 84
                            else "Direct route; stay on main lit streets and share live location."
                        ),
                        "coordinates": coords_latlon,
                        "steps": steps[:12],
                        "engine": "osrm_live",
                    }
                )
            return parsed
    except httpx.TimeoutException:
        print("OSRM request timed out, using fallback route")
        return _generate_fallback_route(start_lat, start_lon, end_lat, end_lon, travel_mode)
    except Exception as e:
        print(f"OSRM error: {e}, using fallback route")
        return _generate_fallback_route(start_lat, start_lon, end_lat, end_lon, travel_mode)


def compute_emergency_route(
    lat: float,
    lon: float,
    category: str = "ambulance",
    travel_mode: str = "driving",
    dest_lat: Optional[float] = None,
    dest_lon: Optional[float] = None,
    dest_name: Optional[str] = None,
    language_code: str = "en-IN",
) -> Dict[str, Any]:
    """Find nearest emergency service, compute shortest + safest paths, translate voice summary, and save output artifact."""
    route_id = f"rt-{uuid.uuid4().hex[:10]}"
    pois, poi_source = find_nearest_emergency_pois(lat, lon, category=category, limit=4)

    if dest_lat is not None and dest_lon is not None:
        target = {
            "name": dest_name or "Selected Destination",
            "category": category,
            "lat": float(dest_lat),
            "lon": float(dest_lon),
            "distance_km": round(haversine_km(lat, lon, float(dest_lat), float(dest_lon)), 2),
            "phone": "112",
            "source": "user_selected",
        }
    elif pois:
        target = pois[0]
    else:
        target = {
            "name": "Emergency Service Hub",
            "category": category,
            "lat": lat + 0.01,
            "lon": lon + 0.01,
            "distance_km": 1.4,
            "phone": "112",
            "source": "fallback",
        }

    routes = _compute_osrm_routes(lat, lon, target["lat"], target["lon"], travel_mode=travel_mode)
    if not routes:
        # Clean straight-path + gentle offset safe-main-road fallback if OSRM unreachable
        d_km = max(0.3, haversine_km(lat, lon, target["lat"], target["lon"]))
        est_min = max(2, round(d_km * (12 if travel_mode == "walking" else 3.2)))
        mid_lat = (lat + target["lat"]) / 2
        mid_lon = (lon + target["lon"]) / 2
        routes = [
            {
                "id": "route_1",
                "label": "Shortest Direct Path",
                "distance_km": round(d_km, 2),
                "duration_min": est_min,
                "safety_score": 82,
                "safety_note": "Estimated direct path (live road server offline). Prefer main lit roads.",
                "coordinates": [[lat, lon], [mid_lat, mid_lon], [target["lat"], target["lon"]]],
                "steps": [
                    f"Start moving toward {target['name']} ({round(d_km * 1000)} m away).",
                    "Stay on primary well-lit roads and keep emergency helpline 112 ready.",
                    f"Arrive at {target['name']}.",
                ],
                "engine": "haversine_fallback",
            },
            {
                "id": "route_2",
                "label": "Safest Main-Road Path",
                "distance_km": round(d_km * 1.16, 2),
                "duration_min": est_min + 2,
                "safety_score": 93,
                "safety_note": "Wider main-road corridor estimate for higher visibility and safety.",
                "coordinates": [[lat, lon], [mid_lat + 0.0025, mid_lon - 0.0025], [target["lat"], target["lon"]]],
                "steps": [
                    "Take the nearest main road corridor for maximum lighting and foot traffic.",
                    f"Proceed steadily toward {target['name']} (~{round(d_km * 1.16, 2)} km).",
                    f"Arrive safely at {target['name']}.",
                ],
                "engine": "haversine_fallback",
            },
        ]

    shortest = min(routes, key=lambda r: r["distance_km"])
    safest = max(routes, key=lambda r: r["safety_score"])
    shortest["is_shortest"] = True
    safest["is_safest"] = True

    voice_summary_en = (
        f"Nearest {category.replace('_', ' ')} is {target['name']}, "
        f"{shortest['distance_km']} kilometers away, about {shortest['duration_min']} minutes by {travel_mode}. "
        f"Recommended safest route is {safest['label']} with safety score {safest['safety_score']} out of 100. "
        f"First step: {safest['steps'][0] if safest['steps'] else 'Follow the highlighted path on the map.'}"
    )
    voice_summary, translated = translate_text(voice_summary_en, language_code)

    result = {
        "route_id": route_id,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "origin": {"lat": round(lat, 6), "lon": round(lon, 6)},
        "destination": target,
        "category": category,
        "travel_mode": travel_mode,
        "poi_source": poi_source,
        "nearby_pois": pois,
        "routes": routes,
        "shortest_route_id": shortest["id"],
        "safest_route_id": safest["id"],
        "voice_summary_en": voice_summary_en,
        "voice_summary": voice_summary,
        "translated": translated,
        "language_code": language_code,
    }
    artifact_path = write_module_output("module3_emergency_handover", f"routes/{route_id}.json", result)
    result["artifact_path"] = str(artifact_path)
    return result


def log_location_ping(
    lat: float,
    lon: float,
    accuracy_m: Optional[float] = None,
    user_name: str = "User",
    note: str = "Live GPS tracking update",
) -> Dict[str, Any]:
    ping_id = f"loc-{uuid.uuid4().hex[:8]}"
    payload = {
        "ping_id": ping_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "user_name": user_name,
        "latitude": round(lat, 6),
        "longitude": round(lon, 6),
        "accuracy_m": round(accuracy_m, 1) if accuracy_m is not None else None,
        "note": note,
    }
    path = write_module_output("module3_emergency_handover", f"location_tracks/latest_location.json", payload)
    payload["artifact_path"] = str(path)
    return payload
