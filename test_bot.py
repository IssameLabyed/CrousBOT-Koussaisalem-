import asyncio
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from crous_bot.config import load_schools, CROUS_BOUNDS
from crous_bot.database import init_db, is_listing_seen, save_listing, get_cached_transit, cache_transit, get_stats
from crous_bot.geo_transit import haversine_distance_km, evaluate_residence_for_school
from crous_bot.crous_client import CrousClient, extract_listing_price


async def run_tests():
    print("=" * 60)
    print("RUNNING CROUS BOT VALIDATION SUITE")
    print("=" * 60)

    # 1. Test Schools Loading
    print("\n[1] Testing Schools Config...")
    schools = load_schools()
    assert len(schools) >= 1, "At least 1 school must be loaded"
    s0 = schools[0]
    print(f"  Loaded school: {s0.name} ({s0.address})")
    print(f"  Coordinates: ({s0.lat}, {s0.lon})")
    print(f"  Thresholds: max {s0.max_distance_km} km, max {s0.max_transit_minutes} min")
    assert s0.id == "42_paris"
    print("  --> PASS: Schools configuration OK")

    # 2. Test Database
    print("\n[2] Testing SQLite Database...")
    test_db = str(Path(__file__).resolve().parent / "test_crous.db")
    import uuid
    unique_id = f"test_{uuid.uuid4().hex[:8]}"
    init_db(test_db)
    
    assert not is_listing_seen(unique_id, test_db)
    save_listing(unique_id, "res_100", "Studio T1 Test", 350.0, "https://example.com/test", test_db)
    assert is_listing_seen(unique_id, test_db)

    cache_transit("res_100", "42_paris", 3.5, 18, "Direct via Ligne 14", test_db)
    cached = get_cached_transit("res_100", "42_paris", test_db)
    assert cached == (18, "Direct via Ligne 14")
    
    stats = get_stats(test_db)
    print(f"  Database Stats: {stats}")
    print("  --> PASS: SQLite Database operations OK")

    # Clean up test DB safely
    import gc
    gc.collect()
    try:
        if os.path.exists(test_db):
            os.remove(test_db)
    except Exception:
        pass

    # 3. Test Geo & Transit Filtering
    print("\n[3] Testing Geo & Transit Logic with 42 Paris...")
    # Test A: Close residence in Saint-Ouen (Metro 14)
    res_st_ouen = {
        "label": "Résidence Saint-Ouen",
        "address": "Rue Dora Maar, 93400 Saint-Ouen",
        "location": {"lat": 48.9100, "lon": 2.3300},
        "publicTransports": [{"description": "M14 Mairie de Saint-Ouen", "publicTransport": {"name": "Métro"}}]
    }
    match_a, dist_a, time_a, summ_a = await evaluate_residence_for_school(res_st_ouen, s0)
    print(f"  Saint-Ouen -> Distance: {dist_a} km, Transit: ~{time_a} min ({summ_a}), Match: {match_a}")
    assert match_a is True, "Saint-Ouen should match 42 Paris"

    # Test B: Far away residence in Fontainebleau (> 60 km away)
    res_fontainebleau = {
        "label": "Résidence Fontainebleau",
        "address": "Route de Paris, 77300 Fontainebleau",
        "location": {"lat": 48.4047, "lon": 2.7016},
        "publicTransports": []
    }
    match_b, dist_b, time_b, summ_b = await evaluate_residence_for_school(res_fontainebleau, s0)
    print(f"  Fontainebleau -> Distance: {dist_b} km, Match: {match_b}")
    assert match_b is False, "Fontainebleau should be rejected (> 60km)"

    # Test C: Cergy priority residence (always matches)
    res_cergy = {
        "label": "Résidence Les Chênes d'Or",
        "address": "12 Avenue du Parc, 95000 Cergy",
        "location": {"lat": 49.0365, "lon": 2.0630},
        "publicTransports": [{"description": "RER A Cergy-Préfecture", "publicTransport": {"name": "RER"}}]
    }
    match_c, dist_c, time_c, summ_c = await evaluate_residence_for_school(res_cergy, s0)
    print(f"  Cergy -> Distance: {dist_c} km, Transit: ~{time_c} min ({summ_c}), Match: {match_c}")
    assert match_c is True, "Cergy should always match"
    assert "Priorité Cergy" in summ_c

    # Test D: Orsay (~24 km, within 60 km)
    res_orsay = {
        "label": "Orsay-Georges Charpak",
        "address": "91400 Orsay",
        "location": {"lat": 48.702, "lon": 2.167},
        "publicTransports": [{"description": "RER B Orsay", "publicTransport": {"name": "RER"}}]
    }
    match_d, dist_d, time_d, summ_d = await evaluate_residence_for_school(res_orsay, s0)
    print(f"  Orsay -> Distance: {dist_d} km, Transit: ~{time_d} min ({summ_d}), Match: {match_d}")
    assert match_d is True, "Orsay (~24 km) should match within 60 km"

    # Test E: Rent extraction from occupationModes
    assert extract_listing_price({"occupationModes": [{"rent": {"min": 36662}}]}) == 366.62
    assert extract_listing_price({"price": 415.0}) == 415.0
    print("  --> PASS: Geo, Cergy priority, 60km & Price evaluation OK")

    # 4. Test Live CROUS Client & Tool ID Resolution
    print("\n[4] Testing Live CROUS Client Connection...")
    client = CrousClient()
    tool_id = await client.resolve_active_tool_id()
    print(f"  Active CROUS Tool ID resolved: {tool_id}")
    assert tool_id.isdigit(), "Tool ID should be numeric"

    print("  Fetching listings with Île-de-France bounds...")
    listings = await client.fetch_available_listings(bounds=CROUS_BOUNDS)
    print(f"  Successfully fetched from CROUS. Items in response: {len(listings)}")
    await client.close()
    print("  --> PASS: Live CROUS Client OK")

    print("\n" + "=" * 60)
    print("ALL TESTS PASSED SUCCESSFULLY! BOT IS READY FOR DEPLOYMENT.")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(run_tests())
