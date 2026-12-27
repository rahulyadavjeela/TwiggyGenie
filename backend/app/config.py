import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent.parent
BACKEND_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")
load_dotenv(BACKEND_DIR / ".env")

_default_db = "/tmp/twiggy_genie.db" if os.getenv("VERCEL") else str(BASE_DIR / "data" / "twiggy_genie.db")
DB_PATH = os.getenv("TWIGGY_DB_PATH", _default_db)

_bundled_data = BACKEND_DIR / "data" / "twiggy_genie_v1"
_repo_data = BASE_DIR / "data" / "raw" / "twiggy_genie_v1"
_default_data_dir = str(_repo_data if _repo_data.exists() else _bundled_data)
DATA_DIR = Path(os.getenv("TWIGGY_DATA_DIR", _default_data_dir))
CONFIRMATION_TTL_SECONDS = int(os.getenv("CONFIRMATION_TTL_SECONDS", "300"))
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()
ALLOWED_ORIGINS = os.getenv("ALLOWED_ORIGINS", "*").split(",")

CITY_COORDS = {
    "Bengaluru": (12.9716, 77.5946),
    "Mumbai": (19.0760, 72.8777),
    "Delhi": (28.6139, 77.2090),
    "Hyderabad": (17.3850, 78.4867),
    "Chennai": (13.0827, 80.2707),
    "Pune": (18.5204, 73.8567),
}

CITY_ALIASES = {
    "bangalore": "Bengaluru",
    "bengaluru": "Bengaluru",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "delhi": "Delhi",
    "new delhi": "Delhi",
    "hyderabad": "Hyderabad",
    "chennai": "Chennai",
    "madras": "Chennai",
    "pune": "Pune",
}

ALLERGEN_ALIASES = {
    "peanuts": "peanut",
    "peanut": "peanut",
    "tree_nuts": "tree_nut",
    "tree_nut": "tree_nut",
    "nuts": "tree_nut",
    "shellfish": "shellfish",
    "prawns": "shellfish",
    "shrimp": "shellfish",
    "gluten": "gluten",
    "wheat": "gluten",
    "dairy": "dairy",
    "milk": "dairy",
    "soy": "soy",
    "soya": "soy",
    "egg": "egg",
    "eggs": "egg",
    "sesame": "sesame",
    "fish": "fish",
}


def normalize_city(city: str | None) -> str:
    if not city:
        return "Bengaluru"
    c = city.strip().lower()
    return CITY_ALIASES.get(c, city.strip().title())


def normalize_allergens(allergens: list[str] | None) -> list[str]:
    if not allergens:
        return []
    out = []
    for a in allergens:
        key = a.strip().lower()
        norm = ALLERGEN_ALIASES.get(key, key)
        if norm and norm not in out:
            out.append(norm)
    return out


DIET_ALIASES = {
    "veg": "veg",
    "vegetarian": "veg",
    "jain": "jain",
    "egg": "eggetarian",
    "eggetarian": "eggetarian",
    "eggitarian": "eggetarian",
    "nonveg": "nonveg",
    "non-veg": "nonveg",
    "non_veg": "nonveg",
    "any": "nonveg",
}


def normalize_diet(diet: str | None) -> str:
    if not diet:
        return "veg"
    return DIET_ALIASES.get(diet.strip().lower(), diet.strip().lower())
