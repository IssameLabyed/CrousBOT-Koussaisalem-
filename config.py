import os
import json
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

# Load .env file if present
BASE_DIR = Path(__file__).resolve().parent
ENV_PATH = BASE_DIR / ".env"
if ENV_PATH.exists():
    with open(ENV_PATH, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("crous_bot.config")


@dataclass
class School:
    id: str
    name: str
    address: str
    lat: float
    lon: float
    max_distance_km: float = 30.0
    max_transit_minutes: int = 45
    direct_metro_lines: List[str] = field(default_factory=list)


# Telegram Config
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "").strip()

# Polling Config (10-15 seconds with jitter)
POLL_INTERVAL_MIN = float(os.getenv("POLL_INTERVAL_MIN", "10.0"))
POLL_INTERVAL_MAX = float(os.getenv("POLL_INTERVAL_MAX", "15.0"))

# Geographic Bounding Box for Search (Covers all Île-de-France up to ~60km from 42 Paris)
# Format: top_left_lon_top_left_lat_bottom_right_lon_bottom_right_lat
CROUS_BOUNDS = os.getenv("CROUS_BOUNDS", "1.40_49.30_3.60_48.10")

CITY_PRESETS = {
    "paris": {
        "name": "Paris & Île-de-France",
        "bounds": "1.40_49.30_3.60_48.10",
        "school": {
            "id": "42_paris",
            "name": "42 Paris",
            "address": "96 Boulevard Bessières, 75017 Paris",
            "lat": 48.8967,
            "lon": 2.3184,
            "max_distance_km": 60.0,
            "max_transit_minutes": 180,
            "direct_metro_lines": ["14", "13", "C", "T3b"]
        }
    },
    "lyon": {
        "name": "Lyon & Métropole",
        "bounds": "4.50_45.95_5.15_45.55",
        "school": {
            "id": "42_lyon",
            "name": "42 Lyon / Univ Lyon",
            "address": "Lyon",
            "lat": 45.7485,
            "lon": 4.8272,
            "max_distance_km": 25.0,
            "max_transit_minutes": 45,
            "direct_metro_lines": ["A", "B", "D", "T1", "T2"]
        }
    },
    "lille": {
        "name": "Lille & Métropole",
        "bounds": "2.85_50.75_3.30_50.50",
        "school": {
            "id": "lille_center",
            "name": "Lille Centre / Universités",
            "address": "Lille",
            "lat": 50.6292,
            "lon": 3.0573,
            "max_distance_km": 25.0,
            "max_transit_minutes": 45,
            "direct_metro_lines": ["1", "2"]
        }
    },
    "marseille": {
        "name": "Marseille & Aix",
        "bounds": "5.10_43.60_5.65_43.15",
        "school": {
            "id": "marseille_center",
            "name": "Aix-Marseille Université",
            "address": "Marseille",
            "lat": 43.2965,
            "lon": 5.3698,
            "max_distance_km": 30.0,
            "max_transit_minutes": 45,
            "direct_metro_lines": ["M1", "M2"]
        }
    },
    "toulouse": {
        "name": "Toulouse",
        "bounds": "1.20_43.75_1.65_43.45",
        "school": {
            "id": "toulouse_center",
            "name": "Toulouse Centre / Université",
            "address": "Toulouse",
            "lat": 43.6047,
            "lon": 1.4442,
            "max_distance_km": 25.0,
            "max_transit_minutes": 45,
            "direct_metro_lines": ["A", "B"]
        }
    },
    "bordeaux": {
        "name": "Bordeaux",
        "bounds": "-0.80_44.95_-0.40_44.70",
        "school": {
            "id": "bordeaux_center",
            "name": "Bordeaux / Talence Campus",
            "address": "Bordeaux",
            "lat": 44.8378,
            "lon": -0.5792,
            "max_distance_km": 25.0,
            "max_transit_minutes": 45,
            "direct_metro_lines": ["B"]
        }
    },
    "montpellier": {
        "name": "Montpellier",
        "bounds": "3.70_43.70_4.05_43.50",
        "school": {
            "id": "montpellier_center",
            "name": "Montpellier Centre / Universités",
            "address": "Montpellier",
            "lat": 43.6108,
            "lon": 3.8767,
            "max_distance_km": 25.0,
            "max_transit_minutes": 45,
            "direct_metro_lines": ["1", "2"]
        }
    },
    "strasbourg": {
        "name": "Strasbourg",
        "bounds": "7.55_48.68_7.95_48.48",
        "school": {
            "id": "strasbourg_center",
            "name": "Strasbourg Campus",
            "address": "Strasbourg",
            "lat": 48.5734,
            "lon": 7.7521,
            "max_distance_km": 25.0,
            "max_transit_minutes": 45,
            "direct_metro_lines": ["C", "E"]
        }
    },
    "nantes": {
        "name": "Nantes",
        "bounds": "-1.75_47.32_-1.35_47.10",
        "school": {
            "id": "nantes_center",
            "name": "Nantes Centre / Universités",
            "address": "Nantes",
            "lat": 47.2184,
            "lon": -1.5536,
            "max_distance_km": 25.0,
            "max_transit_minutes": 45,
            "direct_metro_lines": ["1", "2"]
        }
    },
    "rennes": {
        "name": "Rennes",
        "bounds": "-1.85_48.20_-1.50_48.05",
        "school": {
            "id": "rennes_center",
            "name": "Rennes Centre / Beaulieu",
            "address": "Rennes",
            "lat": 48.1173,
            "lon": -1.6778,
            "max_distance_km": 25.0,
            "max_transit_minutes": 45,
            "direct_metro_lines": ["a", "b"]
        }
    },
    "grenoble": {
        "name": "Grenoble",
        "bounds": "5.55_45.28_5.88_45.10",
        "school": {
            "id": "grenoble_center",
            "name": "Grenoble Campus",
            "address": "Grenoble",
            "lat": 45.1885,
            "lon": 5.7245,
            "max_distance_km": 25.0,
            "max_transit_minutes": 45,
            "direct_metro_lines": ["B", "C"]
        }
    },
    "nice": {
        "name": "Nice & Sophia Antipolis",
        "bounds": "7.00_43.80_7.45_43.60",
        "school": {
            "id": "42_nice",
            "name": "42 Nice / Univ Côte d'Azur",
            "address": "Nice",
            "lat": 43.6708,
            "lon": 7.2185,
            "max_distance_km": 25.0,
            "max_transit_minutes": 45,
            "direct_metro_lines": ["L2"]
        }
    },
    "all": {
        "name": "Toute la France (Nationwide)",
        "bounds": "",
        "school": None
    }
}

# Priority zone keywords (alert even if outside distance/transit thresholds)
PRIORITY_CERGY_KEYWORDS = (
    "cergy",
    "pontoise",
    "neuville-sur-oise",
    "neuville sur oise",
    "95000",
    "95031",
    "95300",
    "95800",
)

# Île-de-France CROUS academies accessible to 42 Paris students (phase complémentaire / hors DSE)
IDF_CROUS_ACADEMIES = {
    "paris": "CROUS de Paris (75)",
    "créteil": "CROUS de Créteil (93/94/77)",
    "creteil": "CROUS de Créteil (93/94/77)",
    "versailles": "CROUS de Versailles (92/78/91/95 — incl. Cergy)",
}

# Optional Filters
MAX_PRICE = float(os.getenv("MAX_PRICE")) if os.getenv("MAX_PRICE") else None
PROXY_URL = os.getenv("PROXY_URL", "").strip() or None
IDFM_API_KEY = os.getenv("IDFM_API_KEY", "").strip() or None

# Database path
DEFAULT_DATA_DIR = BASE_DIR / "data"
DEFAULT_DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = os.getenv("DB_PATH", str(DEFAULT_DATA_DIR / "crous_bot.db"))
Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
SCHOOLS_FILE = os.getenv("SCHOOLS_FILE", str(BASE_DIR / "schools.json"))


def load_schools() -> List[School]:
    """Loads configured schools from JSON file or returns 42 Paris as default."""
    schools_path = Path(SCHOOLS_FILE)
    if not schools_path.exists():
        logger.warning(f"{schools_path} not found. Creating default 42 Paris config.")
        default_schools = [
            School(
                id="42_paris",
                name="42 Paris",
                address="96 Boulevard Bessières, 75017 Paris",
                lat=48.8967,
                lon=2.3184,
                max_distance_km=60.0,
                max_transit_minutes=180,
                direct_metro_lines=["14", "13", "C", "T3b"]
            )
        ]
        with open(schools_path, "w", encoding="utf-8") as f:
            json.dump([s.__dict__ for s in default_schools], f, indent=2)
        return default_schools

    try:
        with open(schools_path, "r", encoding="utf-8") as f:
            data = json.load(f)
            return [
                School(
                    id=item["id"],
                    name=item["name"],
                    address=item.get("address", ""),
                    lat=float(item["lat"]),
                    lon=float(item["lon"]),
                    max_distance_km=float(item.get("max_distance_km", 30.0)),
                    max_transit_minutes=int(item.get("max_transit_minutes", 45)),
                    direct_metro_lines=item.get("direct_metro_lines", [])
                )
                for item in data
            ]
    except Exception as e:
        logger.error(f"Failed to load schools from {schools_path}: {e}")
        # Fallback to 42 Paris
        return [
            School(
                id="42_paris",
                name="42 Paris",
                address="96 Boulevard Bessières, 75017 Paris",
                lat=48.8967,
                lon=2.3184,
                max_distance_km=60.0,
                max_transit_minutes=180,
                direct_metro_lines=["14", "13", "C", "T3b"]
            )
        ]


def save_schools(schools: List[School]):
    """Persists updated schools list to JSON file."""
    schools_path = Path(SCHOOLS_FILE)
    try:
        with open(schools_path, "w", encoding="utf-8") as f:
            json.dump([s.__dict__ for s in schools], f, indent=2, ensure_ascii=False)
        logger.info(f"Successfully saved {len(schools)} school(s) to {schools_path}")
    except Exception as e:
        logger.error(f"Failed to save schools to {schools_path}: {e}")
